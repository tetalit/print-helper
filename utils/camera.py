import requests
import numpy as np
import cv2
from typing import Optional
from config.config import PRINTER_IP
from utils.logger import get_logger

logger = get_logger('camera')


class CameraService:
    
    def __init__(self, printer_ip: str = None, timeout: float = 5.0):
        self.printer_ip = printer_ip or PRINTER_IP
        self.timeout = timeout
        self.base_url = f"http://{self.printer_ip}/webcam/?action=snapshot"
        logger.info(f"Camera service initialized for {self.printer_ip}")
    
    def fetch_snapshot(self) -> Optional[np.ndarray]:
        try:
            response = requests.get(self.base_url, timeout=self.timeout)
            response.raise_for_status()
            arr = np.asarray(bytearray(response.content), dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            logger.debug(f"Successfully fetched snapshot from {self.base_url}")
            return img
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error fetching snapshot: {e}")
            raise ConnectionError(f"Ошибка получения snapshot: {e}")
        except Exception as e:
            logger.error(f"Error decoding image: {e}")
            raise ConnectionError(f"Ошибка декодирования изображения: {e}")
    
    def fetch_snapshot_safe(self) -> Optional[np.ndarray]:
        try:
            return self.fetch_snapshot()
        except Exception as e:
            logger.warning(f"Failed to fetch snapshot safely: {e}")
            return None


# Global camera service instance for backward compatibility
_camera_service = CameraService()


def fetch_snapshot() -> Optional[np.ndarray]:
    return _camera_service.fetch_snapshot()


def fetch_snapshot_safe() -> Optional[np.ndarray]:
    return _camera_service.fetch_snapshot_safe()