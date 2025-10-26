# config.py
import os
from dotenv import load_dotenv

load_dotenv()

PRINTER_IP = os.getenv("PRINTER_IP")
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
AUTO_STOP_ENABLED = True # False — только уведомлять | True - авто остановка при средней уверенности > 0.85

CONF_THRESH = 0.6  # порог точности определения модели
IOU_THRESH = 0.5   # определяем тот же объект мы задетектили
CONSENSUS_K = 3  # порог количества кадров подряд кадров
WINDOW_S = 6.0            # окно в секундах для подтверждения
SAMPLE_INTERVAL = 2.0     # каждые N секунд брать кадр
COOLDOWN_AFTER_ALERT = 300.0  # секунд, чтобы не спамить
MODEL_PATH = os.getenv("YOLO_MODEL_PATH", r"D:\python\3d_printer_parser\yolo_spaghetti_93%.pt")

if not PRINTER_IP:
    raise ValueError("PRINTER_IP не задан в .env")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан в .env")
if not ALLOWED_CHAT_ID:
    raise ValueError("CHAT_ID не задан")