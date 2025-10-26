from ultralytics import YOLO
from typing import List, Dict
import numpy as np
from config.config import MODEL_PATH
from config.config import CONF_THRESH

class SpaghettiModel:
    def __init__(self, model_path: str = MODEL_PATH):
        self.model_path = model_path
        self.model = None

    def load(self):
        if self.model is None:
            print("[model] loading", self.model_path)
            self.model = YOLO(self.model_path)

    def predict(self, img_rgb: np.ndarray, imgsz: int = 640, conf: float = CONF_THRESH) -> List[Dict]:

        self.load()
        results = self.model.predict(source=img_rgb, imgsz=imgsz, conf=conf, verbose=False)
        out = []
        if len(results) > 0:
            r = results[0]
            boxes = getattr(r, "boxes", None)
            if boxes is not None:
                for box in boxes:
                    xyxy = box.xyxy[0].cpu().numpy().tolist()
                    conf_v = float(box.conf[0].cpu().numpy()) if hasattr(box, 'conf') else float(box.conf)
                    out.append({'xyxy': xyxy, 'conf': conf_v})
        return out
