"""
Core detection components consolidated from separate modules.
This includes aggregator, model, notifier, processing, safety, and training data manager functionality.
"""
import time
import os
import json
import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from collections import deque, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
import shutil
import requests
from telegram import Bot
from config.config import (
    CONF_THRESH, IOU_THRESH, CONSENSUS_K, WINDOW_S, COOLDOWN_AFTER_ALERT,
    BOT_TOKEN, ALLOWED_CHAT_ID, AUTO_STOP_ENABLED, MODEL_PATH, PRINTER_IP
)
from utils.logger import get_logger
from utils.paths import (
    spaghetti_alerts_dir, training_data_json_path,
    confirmed_defects_dir, false_positives_dir
)

logger = get_logger('detector.core')


class Aggregator:
    """Aggregates detection results over time to find consensus."""

    def __init__(self, window_s: float = WINDOW_S, consensus_k: int = CONSENSUS_K, iou_thresh: float = IOU_THRESH):
        self.window_s = window_s
        self.consensus_k = consensus_k
        self.iou_thresh = iou_thresh
        self.max_history_size = max(100, int(window_s / 0.1) * 2)  # At least 100, or 2x expected frames
        self.history = deque(maxlen=self.max_history_size)  # List of (timestamp, detections_list)
        self.lock = Lock()
    
    def add_frame(self, timestamp: float, detections: List[Dict], frame: np.ndarray = None):
        """Add a frame with detections to the history."""
        with self.lock:
            self.history.append((timestamp, detections))
            # Remove old entries outside the time window
            cutoff = timestamp - self.window_s
            while self.history and self.history[0][0] < cutoff:
                self.history.popleft()
    
    def has_consensus(self) -> bool:
        """Check if there's consensus on spaghetti detection."""
        from config.config import AUTO_STOP_ENABLED  # Use configuration to determine threshold
        
        with self.lock:
            if len(self.history) < self.consensus_k:
                return False
            
            recent_frames = list(self.history)[-self.consensus_k:]
            recent_detections = [dets for _, dets in recent_frames if dets]
            
            if len(recent_detections) < self.consensus_k:
                return False
            
            # Calculate average confidence
            all_confs = []
            for dets in recent_detections:
                all_confs.extend([det['conf'] for det in dets])
            
            if not all_confs:
                return False
                
            avg_conf = sum(all_confs) / len(all_confs)
            
            # Use different thresholds based on auto-stop setting
            threshold = 0.6 if AUTO_STOP_ENABLED else 0.7  # More conservative if auto-stop is disabled
            return avg_conf > threshold  # Adjust threshold as needed
    
    def get_confirmed(self) -> List[Dict]:
        """Get confirmed detections."""
        with self.lock:
            if not self.history:
                return []
            # Return detections from the most recent frame
            return self.history[-1][1]


class SpaghettiModel:
    """Wrapper for YOLO model for spaghetti detection."""
    
    def __init__(self, model_path: str = MODEL_PATH):
        self.model_path = model_path
        self.model = None
        self.loaded = False
        self.lock = Lock()
    
    def load(self):
        """Load the YOLO model."""
        with self.lock:
            if self.loaded:
                return

            try:
                if not Path(self.model_path).exists():
                    raise FileNotFoundError(f"Model file not found: {self.model_path}")

                from ultralytics import YOLO
                self.model = YOLO(self.model_path)
                self.loaded = True
                logger.info(f"Model loaded from {self.model_path}")
            except Exception as e:
                logger.error(f"Failed to load model: {e}")
                raise
    
    def predict(self, image: np.ndarray, imgsz: int = 640, conf: float = CONF_THRESH, device="cpu"):
        """Run prediction on an image."""
        if not self.loaded:
            self.load()
        
        try:
            results = self.model(image, imgsz=imgsz, conf=conf)
            detections = []
            for r in results:
                boxes = r.boxes
                if boxes is not None:
                    for box in boxes:
                        xyxy = box.xyxy[0].tolist()  # [x1, y1, x2, y2]
                        conf = float(box.conf[0])
                        cls = int(box.cls[0])
                        
                        detections.append({
                            'xyxy': xyxy,
                            'conf': conf,
                            'cls': cls
                        })
            return detections
        except Exception as e:
            logger.error(f"Prediction error: {e}")
            return []


class Notifier:
    """Handles sending notifications via Telegram."""
    
    def __init__(self, token: str = BOT_TOKEN, chat_id: str = ALLOWED_CHAT_ID):
        self.token = token
        self.chat_id = chat_id
        self.bot = Bot(token=token) if token else None
        self.lock = Lock()
    
    async def send_message(self, text: str):
        """Send a text message."""
        if not self.bot or not self.chat_id:
            logger.warning("Notifier not properly configured")
            return
        
        try:
            await self.bot.send_message(chat_id=self.chat_id, text=text)
            logger.info(f"Message sent: {text[:50]}...")
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
    
    async def send_photo(self, photo_path: str, caption: str = ""):
        """Send a photo with optional caption."""
        if not self.bot or not self.chat_id:
            logger.warning("Notifier not properly configured")
            return
        
        try:
            with open(photo_path, 'rb') as photo:
                await self.bot.send_photo(chat_id=self.chat_id, photo=photo, caption=caption)
            logger.info(f"Photo sent: {photo_path}")
        except Exception as e:
            logger.error(f"Failed to send photo: {e}")


def draw_boxes_and_save(frame: np.ndarray, detections: List[Dict], output_path: str) -> str:
    """Draw bounding boxes on frame and save to file."""
    frame_copy = frame.copy()
    
    for det in detections:
        box = det['box']
        conf = det['conf']
        
        # Draw rectangle
        cv2.rectangle(frame_copy, (box[0], box[1]), (box[2], box[3]), (0, 0, 255), 2)
        
        # Draw confidence text
        label = f"{conf:.2f}"
        cv2.putText(frame_copy, label, (box[0], box[1] - 10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
    
    # Save the image
    success = cv2.imwrite(output_path, frame_copy)
    if not success:
        raise IOError(f"Could not save image to {output_path}")
    
    return output_path


def calculate_iou(box1: List[int], box2: List[int]) -> float:
    """Calculate Intersection over Union between two boxes."""
    x1_1, y1_1, x2_1, y2_1 = box1
    x1_2, y1_2, x2_2, y2_2 = box2
    
    # Calculate intersection area
    xi1 = max(x1_1, x1_2)
    yi1 = max(y1_1, y1_2)
    xi2 = min(x2_1, x2_2)
    yi2 = min(y2_1, y2_2)
    
    inter_width = max(0, xi2 - xi1)
    inter_height = max(0, yi2 - yi1)
    inter_area = inter_width * inter_height
    
    # Calculate union area
    area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
    area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
    union_area = area1 + area2 - inter_area
    
    return inter_area / union_area if union_area > 0 else 0


def non_max_suppression(detections: List[Dict], iou_thresh: float = IOU_THRESH) -> List[Dict]:
    """Apply non-maximum suppression to remove duplicate detections."""
    if not detections:
        return []
    
    # Sort by confidence (descending)
    sorted_dets = sorted(detections, key=lambda x: x['conf'], reverse=True)
    keep = []
    
    for det in sorted_dets:
        is_duplicate = False
        for kept_det in keep:
            iou = calculate_iou(det['box'], kept_det['box'])
            if iou > iou_thresh:
                is_duplicate = True
                break
        
        if not is_duplicate:
            keep.append(det)
    
    return keep


def emergency_stop(current_confidence: float, risk_threshold: float = None) -> bool:
    """Send emergency stop command to printer if confidence is high enough."""
    from config.config import AUTO_STOP_ENABLED, PRINTER_IP
    
    if risk_threshold is None:
        risk_threshold = 0.85  # Use config value or default
        
    if not AUTO_STOP_ENABLED or current_confidence < risk_threshold:
        return False
    
    try:
        # Send M112 emergency stop command to printer
        url = f"http://{PRINTER_IP}/api/printer/command"
        headers = {"Content-Type": "application/json"}
        payload = {"commands": ["M112"]}
        
        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        logger.info(f"Emergency stop sent due to high confidence ({current_confidence:.2f})")
        return True
    except Exception as e:
        logger.error(f"Failed to send emergency stop: {e}")
        return False


class TrainingDataManager:
    """Manages training data for adaptive threshold adjustment."""

    def __init__(self, data_file: str = None):
        self.data_file = data_file or str(training_data_json_path())
        self.data = self._load_data()
        self.lock = Lock()

    def _load_data(self) -> Dict[str, Any]:
        """Load training data from file."""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load training data: {e}")

        return {
            "entries": [],
            "stats": {"confirmed": 0, "false_positives": 0, "total": 0}
        }

    def _save_data(self):
        """Save training data to file."""
        try:
            # Ensure directory exists
            Path(self.data_file).parent.mkdir(parents=True, exist_ok=True)
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            logger.debug(f"Training data saved to {self.data_file}")
        except Exception as e:
            logger.error(f"Failed to save training data: {e}")

    def add_entry(self, photo_path: str, confidence: float, confirmed: bool):
        """Add a new entry to training data."""
        with self.lock:
            # Move the file to the appropriate directory based on feedback
            base_filename = os.path.basename(photo_path)
            if confirmed:
                target_dir = str(confirmed_defects_dir())
            else:
                target_dir = str(false_positives_dir())

            # Ensure target directory exists
            os.makedirs(target_dir, exist_ok=True)

            # Create new filename with confidence value
            name, ext = os.path.splitext(base_filename)
            new_filename = f"{name}_conf_{confidence:.2f}{ext}" if confidence is not None else base_filename
            target_path = os.path.join(target_dir, new_filename)

            # Move the file to the new location
            try:
                if os.path.exists(photo_path):
                    shutil.move(photo_path, target_path)
                    # Update the photo_path to the new location
                    actual_photo_path = target_path
                else:
                    logger.warning(f"Photo file not found: {photo_path}")
                    actual_photo_path = photo_path  # fallback to original path if file doesn't exist
            except Exception as e:
                logger.error(f"Failed to move file {photo_path} to {target_path}: {e}")
                actual_photo_path = photo_path  # fallback to original path if move fails

            entry = {
                "photo_path": actual_photo_path,
                "confidence": confidence,
                "confirmed": confirmed,
                "timestamp": datetime.now().isoformat()
            }

            self.data["entries"].append(entry)

            # Update stats
            if confirmed:
                self.data["stats"]["confirmed"] += 1
            else:
                self.data["stats"]["false_positives"] += 1
            self.data["stats"]["total"] += 1

            self._save_data()

    def get_stats(self) -> Tuple[int, int, int]:
        """Get training statistics (confirmed, false_positives, total)."""
        with self.lock:
            stats = self.data.get("stats", {})
            return (
                stats.get("confirmed", 0),
                stats.get("false_positives", 0),
                stats.get("total", 0)
            )

    def list_pending_alerts(self, limit: int = 10) -> List[str]:
        """List unprocessed alert photos."""
        with self.lock:
            pending = []
            alerts_dir = str(spaghetti_alerts_dir())

            if os.path.exists(alerts_dir):
                # Get all jpg files from the alerts directory
                for filename in sorted(os.listdir(alerts_dir)):
                    if filename.lower().endswith(('.jpg', '.jpeg', '.png')) and len(pending) < limit:
                        filepath = os.path.join(alerts_dir, filename)
                        if os.path.exists(filepath):
                            pending.append(filepath)

            return pending
