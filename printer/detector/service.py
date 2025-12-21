import time
from threading import Thread, Event
from config.config import SAMPLE_INTERVAL, CONSENSUS_K, WINDOW_S, IOU_THRESH, BOT_TOKEN, ALLOWED_CHAT_ID, COOLDOWN_AFTER_ALERT, MODEL_PATH, AUTO_STOP_ENABLED
from .core import (
    SpaghettiModel, 
    draw_boxes_and_save, 
    Aggregator, 
    Notifier, 
    emergency_stop, 
    TrainingDataManager
)
from utils.camera import fetch_snapshot
import os
from datetime import datetime
import pathlib
import json
import cv2

# Папка для временных снимков дефектов
TEMP_DIR = os.path.join(os.getcwd(), "spaghetti_alerts")
os.makedirs(TEMP_DIR, exist_ok=True)

CONFIG_DIR = pathlib.Path(__file__).resolve().parent.parent / "config"
RUNTIME_CONFIG_PATH = CONFIG_DIR / "runtime_config.json"

def load_runtime_config():
    if RUNTIME_CONFIG_PATH.exists():
        with open(RUNTIME_CONFIG_PATH, "r") as f:
            return json.load(f)
    return {"conf_thresh": 0.6}

def save_runtime_config(data: dict):
    with open(RUNTIME_CONFIG_PATH, "w") as f:
        json.dump(data, f, indent=2)

class SpaghettiDetectorService:
    def __init__(self):
        self.model = SpaghettiModel(MODEL_PATH)
        self.aggregator = Aggregator(window_s=WINDOW_S, consensus_k=CONSENSUS_K, iou_thresh=IOU_THRESH)
        self.notifier = Notifier(token=BOT_TOKEN, chat_id=ALLOWED_CHAT_ID)
        self.training_data = TrainingDataManager()
        self.last_alert_time = datetime.min
        self._stop = Event()
        self._thread = None
        # Загружаем адаптивный порог из runtime_config
        runtime_conf = load_runtime_config()
        self.conf_thresh = runtime_conf.get("conf_thresh", 0.6)

    def _process_frame(self, frame):

        h0, w0 = frame.shape[:2]
        resized = cv2.resize(frame, (640, 640))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        raw_preds = self.model.predict(rgb, imgsz=640, conf=self.conf_thresh)

        detections = []
        for p in raw_preds:
            x1, y1, x2, y2 = p['xyxy']
            scale_x = w0 / 640.0
            scale_y = h0 / 640.0
            detections.append({
                'box': [int(x1*scale_x), int(y1*scale_y), int(x2*scale_x), int(y2*scale_y)],
                'conf': p['conf']
            })
        return detections

    def adjust_conf_threshold(self):
        confirmed, false_pos, total = self.training_data.get_stats()
        if total < 5:
            return

        ratio = false_pos / total
        new_conf_thresh = self.conf_thresh

        if ratio > 0.3:
            new_conf_thresh = min(0.95, self.conf_thresh + 0.05)
        elif ratio < 0.05:
            new_conf_thresh = max(0.4, self.conf_thresh - 0.05)

        # если коэффициент изменился, записываем новый в файл
        if new_conf_thresh != self.conf_thresh:
            self.conf_thresh = new_conf_thresh
            save_runtime_config({"conf_thresh": self.conf_thresh})
            print(f"[DetectorService] адаптивный порог обновлён и сохранён: {self.conf_thresh:.2f}")

    def run_loop(self):
        from ..status import get_print_stats  # Import here to avoid circular imports
        
        self.model.load()
        print("[DetectorService] started")
        while not self._stop.is_set():
            start = time.time()
            
            # Check printer status to determine if we should analyze frames
            try:
                ps = get_print_stats()
                state = ps.get("state", "standby")
                
                # Only analyze frames when printer is actively printing
                if state.lower() != "printing":
                    time.sleep(1.0)  # Wait longer when not printing
                    continue
            except Exception as e:
                print(f"[DetectorService] printer status check failed: {e}")
                time.sleep(1.0)
                continue
            
            try:
                frame = fetch_snapshot()
            except Exception as e:
                print("[DetectorService] camera error:", e)
                time.sleep(1.0)
                continue

            detections = self._process_frame(frame)
            ts = time.time()
            self.aggregator.add_frame(ts, detections, frame)

            if self.aggregator.has_consensus():
                if (datetime.utcnow() - self.last_alert_time).total_seconds() >= COOLDOWN_AFTER_ALERT:
                    confirmed = self.aggregator.get_confirmed()
                    min_conf = min([d['conf'] for d in confirmed])
                    out_path_base = os.path.join(TEMP_DIR, f"spaghetti_alert_{int(time.time())}.jpg")
                    out_path = draw_boxes_and_save(frame, confirmed, out_path_base)

                    caption = f"Обнаружен возможный дефект! min_conf={min_conf:.2f}"
                    print(f"[DetectorService] ALERT (conf={min_conf:.2f}) -> {out_path}")

                    stopped = False
                    if AUTO_STOP_ENABLED:
                        stopped = emergency_stop(min_conf)

                    # сохраняем результат в training_data
                    self.training_data.add_entry(out_path, min_conf, confirmed=True)

                    if stopped:
                        caption = (
                            f"Критический дефект\n"
                            f"Печать остановлена\n"
                            f"Дефект подтверждён (уверенность {min_conf * 100:.1f}%)"
                        )
                    else:
                        caption += "\nПорог не превышен, печать продолжается."

                    # отправка уведомления
                    import asyncio
                    try:
                        loop = asyncio.get_running_loop()
                        # If we're in an event loop, run in executor
                        loop.run_in_executor(None, lambda: asyncio.run(self._send_photo_async(out_path, caption=caption)))
                    except RuntimeError:
                        # No event loop running, safe to call directly
                        asyncio.run(self._send_photo_async(out_path, caption=caption))
                    
                    self.last_alert_time = datetime.utcnow()
                    self.aggregator.history.clear()

                    # адаптивная подстройка порога
                    self.adjust_conf_threshold()

            elapsed = time.time() - start
            time.sleep(max(0.0, SAMPLE_INTERVAL - elapsed))

        print("[DetectorService] stopped")

    async def _send_photo_async(self, photo_path: str, caption: str = ""):
        """Async helper to send photo."""
        await self.notifier.send_photo(photo_path, caption=caption)

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self.run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
