import time
from threading import Thread, Event

import cv2

from config import CONF_THRESH, SAMPLE_INTERVAL, CONSENSUS_K, WINDOW_S, IOU_THRESH, BOT_TOKEN, ALLOWED_CHAT_ID, COOLDOWN_AFTER_ALERT, MODEL_PATH, AUTO_STOP_ENABLED
from .camera import fetch_snapshot
from .model import SpaghettiModel
from .processing import draw_boxes_and_save
from .aggregator import Aggregator
from .notifier import Notifier
import os
from datetime import datetime, timedelta
from safety import emergency_stop,RISK_THRESHOLD

TEMP_DIR = os.path.join(os.getcwd(), "spaghetti_alerts")
os.makedirs(TEMP_DIR, exist_ok=True)

min_conf = RISK_THRESHOLD



class SpaghettiDetectorService:
    def __init__(self):
        self.model = SpaghettiModel(MODEL_PATH)
        self.aggregator = Aggregator(window_s=WINDOW_S, consensus_k=CONSENSUS_K, iou_thresh=IOU_THRESH)
        self.notifier = Notifier(token=BOT_TOKEN, chat_id=ALLOWED_CHAT_ID)
        self.last_alert_time = datetime.min
        self._stop = Event()
        self._thread = None

    def _process_frame(self, frame):
        h0,w0 = frame.shape[:2]
        resized = cv2.resize(frame, (640,640))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        raw_preds = self.model.predict(rgb, imgsz=640, conf=CONF_THRESH)
        detections = []
        for p in raw_preds:
            x1,y1,x2,y2 = p['xyxy']

            scale_x = w0 / 640.0; scale_y = h0 / 640.0
            detections.append({'box': [int(x1*scale_x), int(y1*scale_y), int(x2*scale_x), int(y2*scale_y)], 'conf': p['conf']})
        return detections

    def run_loop(self):
        self.model.load()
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
                    out_path = os.path.join(TEMP_DIR, f"spaghetti_alert_{int(time.time())}.jpg")
                    draw_boxes_and_save(frame, confirmed, out_path)

                    caption = f"Обнаружен возможный дефект! min_conf={min_conf:.2f}"

                    print(f"[DetectorService] ALERT (conf={min_conf:.2f}) -> {out_path}")

                    # Проверка на превышение порога
                    if AUTO_STOP_ENABLED:
                        stopped = emergency_stop(min_conf)
                    else:
                        stopped = False

                    if stopped:
                        caption = (
                            f"Печать остановлена!\n"
                            f"Обнаружен дефект (уверенность {min_conf * 100:.1f}%)"
                        )
                    else:
                        caption += "\nПорог не превышен, печать продолжается."

                    # Отправляем фото-уведомление
                    self.notifier.send_photo(out_path, caption=caption)

                    self.last_alert_time = datetime.utcnow()
                    self.aggregator.history.clear()

            elapsed = time.time() - start
            time.sleep(max(0.0, SAMPLE_INTERVAL - elapsed))

        print("[DetectorService] stopped")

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
