# config.py
import os
from dotenv import load_dotenv

load_dotenv()

PRINTER_IP = os.getenv("PRINTER_IP")
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not PRINTER_IP:
    raise ValueError("PRINTER_IP не задан в .env")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан в .env")
if not ALLOWED_CHAT_ID:
    raise ValueError("CHAT_ID не задан")