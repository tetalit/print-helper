import requests
import numpy as np
import cv2
from typing import Optional
from config.config import PRINTER_IP

def fetch_snapshot(timeout: float = 5.0) -> Optional[np.ndarray]:
    url = f"http://{PRINTER_IP}/webcam/?action=snapshot"
    try:
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        arr = np.asarray(bytearray(r.content), dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img  # BGR
    except Exception as e:
        raise ConnectionError(f"Ошибка получения snapshot: {e}")