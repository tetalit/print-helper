# config.py - Legacy compatibility module
# This module now uses the new ConfigManager for backward compatibility
import os
from dotenv import load_dotenv
from .config_manager import get_config

load_dotenv()

# Load configuration through the new manager
_config = get_config()

# Expose configuration values for backward compatibility
PRINTER_IP = _config.printer_ip
BOT_TOKEN = _config.bot_token
ALLOWED_CHAT_ID = _config.allowed_chat_id
AUTO_STOP_ENABLED = _config.auto_stop_enabled

CONF_THRESH = _config.conf_thresh  # порог точности определения модели
IOU_THRESH = _config.iou_thresh    # определяем тот же объект мы задетектили
CONSENSUS_K = _config.consensus_k  # порог количества кадров подряд кадров
WINDOW_S = _config.window_s        # окно в секундах для подтверждения
SAMPLE_INTERVAL = _config.sample_interval  # каждые N секунд брать кадр
COOLDOWN_AFTER_ALERT = _config.cooldown_after_alert  # секунд, чтобы не спамить
MODEL_PATH = _config.model_path

if not PRINTER_IP:
    raise ValueError("PRINTER_IP не задан в .env")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан в .env")
if not ALLOWED_CHAT_ID:
    raise ValueError("CHAT_ID не задан")