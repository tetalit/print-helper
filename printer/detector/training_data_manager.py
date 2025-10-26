import os
import json
from datetime import datetime
import shutil

DATA_DIR = os.path.join(os.getcwd(), "training_data")
CONFIRMED_DIR = os.path.join(DATA_DIR, "confirmed_defects")
FALSE_POS_DIR = os.path.join(DATA_DIR, "false_positives")
META_PATH = os.path.join(DATA_DIR, "metadata.json")

os.makedirs(CONFIRMED_DIR, exist_ok=True)
os.makedirs(FALSE_POS_DIR, exist_ok=True)

class TrainingDataManager:
    def __init__(self):
        self.data = self._load_metadata()

    def _load_metadata(self):
        if os.path.exists(META_PATH):
            try:
                with open(META_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        return []

    def _save_metadata(self):
        with open(META_PATH, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def add_entry(self, img_path, conf, confirmed=True):
        timestamp = datetime.utcnow().isoformat()
        entry = {
            "timestamp": timestamp,
            "confidence": conf,
            "file": os.path.basename(img_path),
            "status": "confirmed" if confirmed else "false_positive"
        }
        self.data.append(entry)
        self._save_metadata()

        target_dir = CONFIRMED_DIR if confirmed else FALSE_POS_DIR
        shutil.copy2(img_path, os.path.join(target_dir, os.path.basename(img_path)))

    def get_stats(self, last_n=50):
        recent = self.data[-last_n:]
        total = len(recent)
        if total == 0:
            return 0, 0, 0
        confirmed = sum(1 for x in recent if x["status"] == "confirmed")
        false_pos = sum(1 for x in recent if x["status"] == "false_positive")
        return confirmed, false_pos, total
