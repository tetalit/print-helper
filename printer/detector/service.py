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
import asyncio
from utils.paths import spaghetti_alerts_dir, runtime_config_path

# Папка для временных снимков дефектов
TEMP_DIR = str(spaghetti_alerts_dir())
os.makedirs(TEMP_DIR, exist_ok=True)

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNTIME_CONFIG_PATH = runtime_config_path()

def load_runtime_config():
    if RUNTIME_CONFIG_PATH.exists():
        with open(RUNTIME_CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"conf_thresh": 0.6}

def save_runtime_config(data: dict):
    RUNTIME_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RUNTIME_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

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
        # Event loop для асинхронных операций
        self._loop = None
        self._loop_thread = None

    def _init_async_loop(self):
        """Initialize async event loop in a separate thread."""
        def run_loop():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._loop.run_forever()

        self._loop_thread = Thread(target=run_loop, daemon=True, name="DetectorAsyncLoop")
        self._loop_thread.start()

    def _run_async_coroutine(self, coro):
        """Run an async coroutine in the detector's event loop."""
        if self._loop is None:
            self._init_async_loop()
            # Wait a moment for loop to initialize
            time.sleep(0.1)
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def _process_frame(self, frame):

        h0, w0 = frame.shape[:2]
        resized = cv2.resize(frame, (640, 640))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        raw_preds = self.model.predict(rgb, imgsz=640, conf=self.conf_thresh, device="cpu")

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
        try:
            self.model.load()
        except Exception as e:
            warn_text = "Ошибка загрузки нейросетевой модели"
            detail = f"{e}"
            print(f"[DetectorService] {warn_text}: {detail}")
            # Try to notify via Telegram; ignore failures to avoid crash loop
            try:
                self._run_async_coroutine(self.notifier.send_message(f"{warn_text}\n{detail}"))
            except Exception as te:
                print(f"[DetectorService] failed to send warning to Telegram: {te}")
            return

        print("[DetectorService] started")
        while not self._stop.is_set():
            start = time.time()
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
                    out_path_base = os.path.join(TEMP_DIR, f"spaghetti_alert_{int(time.time())}_{min_conf:.2f}.jpg")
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

                    # отправка уведомления через наш event loop
                    try:
                        self._run_async_coroutine(self._send_photo_async(out_path, caption=caption))
                    except Exception as e:
                        logger.error(f"Failed to send notification: {e}")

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
        # Stop async loop if running
        if self._loop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._loop_thread and self._loop_thread.is_alive():
            self._loop_thread.join(timeout=1.0)
