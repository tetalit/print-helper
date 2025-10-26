import os
import json
from datetime import datetime
import shutil

# Директория, куда сохраняются подтверждённые/ложные снимки
DATA_DIR = os.path.join(os.getcwd(), "training_data")
CONFIRMED_DIR = os.path.join(DATA_DIR, "confirmed_defects")
FALSE_POS_DIR = os.path.join(DATA_DIR, "false_positives")
META_PATH = os.path.join(DATA_DIR, "metadata.json")

# Папка с временными алертами — детектор кладёт туда снимки
ALERTS_DIR = os.path.join(os.getcwd(), "spaghetti_alerts")

os.makedirs(CONFIRMED_DIR, exist_ok=True)
os.makedirs(FALSE_POS_DIR, exist_ok=True)
os.makedirs(ALERTS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)


class TrainingDataManager:
    def __init__(self):
        self.data = self._load_metadata()

    def _load_metadata(self):
        if os.path.exists(META_PATH):
            try:
                with open(META_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print("[TrainingDataManager] Ошибка чтения metadata.json — пересоздаю.")
        return []

    def _save_metadata(self):
        try:
            with open(META_PATH, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("[TrainingDataManager] Ошибка сохранения metadata:", e)

    def list_pending_alerts(self, alerts_dir: str | None = None, limit: int = 5):
        """
        Возвращает список последних файлов-алертов (полные пути),
        которые лежат в папке alerts_dir (по умолчанию spaghetti_alerts).
        Сортировка — по времени модификации, newest first.
        """
        alerts_dir = alerts_dir or ALERTS_DIR
        if not os.path.exists(alerts_dir):
            return []

        files = [
            os.path.join(alerts_dir, f)
            for f in os.listdir(alerts_dir)
            if f.lower().endswith(".jpg")
        ]
        files = sorted(files, key=os.path.getmtime, reverse=True)
        return files[:limit]

    def add_entry(self, img_path, conf, confirmed=True):
        """
        Добавляет запись в metadata и перемещает файл из папки алертов в training_data.
        Если файл не найден — просто добавляет метаданные (без перемещения).
        """
        timestamp = datetime.utcnow().isoformat()
        entry = {
            "timestamp": timestamp,
            "confidence": round(float(conf), 3) if conf is not None else None,
            "file": os.path.basename(img_path),
            "status": "confirmed" if confirmed else "false_positive"
        }
        self.data.append(entry)
        self._save_metadata()

        target_dir = CONFIRMED_DIR if confirmed else FALSE_POS_DIR
        os.makedirs(target_dir, exist_ok=True)

        if os.path.exists(img_path):
            target_path = os.path.join(target_dir, os.path.basename(img_path))
            try:
                # перемещаем файл, чтобы не дублировать
                shutil.move(img_path, target_path)
                print(f"[TrainingDataManager] Файл перемещён -> {target_path}")
            except Exception as e:
                print(f"[TrainingDataManager] Ошибка перемещения файла: {e}")
        else:
            print(f"[TrainingDataManager] Файл для перемещения не найден: {img_path}")

    def get_stats(self, last_n=50):
        recent = self.data[-last_n:]
        total = len(recent)
        if total == 0:
            return 0, 0, 0
        confirmed = sum(1 for x in recent if x["status"] == "confirmed")
        false_pos = sum(1 for x in recent if x["status"] == "false_positive")
        return confirmed, false_pos, total
