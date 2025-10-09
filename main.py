from http.client import responses

import requests
import os
import time
from dotenv import load_dotenv
from telegram import (
    Update,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Bot
)
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from printer_control import send_gcode, toggle_led
import threading

load_dotenv()

PRINTER_IP = os.getenv("PRINTER_IP")
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not PRINTER_IP:
    raise ValueError("Printer_IP не задан")
if not BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не задан в .env")
if not ALLOWED_CHAT_ID:
    raise ValueError("CHAT_ID не задан")

def get_printer_data(endpoint):
    url = f"http://{PRINTER_IP}/printer/objects/query?{endpoint}"
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"Ошибка подключения к принтеру ({url}): {e}")
    except ValueError as e:
        raise ValueError(f"Некорректный JSON от принтера ({url}): {e}")

def clear_console():
    os.system("cls" if os.name == "nt" else "clear")

def get_print_stats():
    data = get_printer_data("print_stats")
    return data["result"]["status"]["print_stats"]

def get_display_status():
    data = get_printer_data("display_status")
    return data["result"]["status"]["display_status"]

def get_idle_timeout():
    data = get_printer_data("idle_timeout")
    return data["result"]["status"]["idle_timeout"]

def get_extruder():
    data = get_printer_data("extruder")
    return data["result"]["status"]["extruder"]

def get_heater_bed():
    data = get_printer_data("heater_bed")
    return data["result"]["status"]["heater_bed"]

def format_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def printer_watcher():
    bot = Bot(token=BOT_TOKEN)
    last_state = None
    last_filename = None

    while True:
        try:
            ps = get_print_stats()
            state = ps.get("state", "unknown")
            filename = ps.get("filename", "")

            # Начало печати
            if state == "printing" and (last_state != "printing" or last_filename != filename):
                msg = f"🖨️ Началась печать: <b>{filename}</b>"
                print(f"[Telegram] {msg}")
                if ALLOWED_CHAT_ID:
                    bot.send_message(chat_id=ALLOWED_CHAT_ID, text=msg, parse_mode="HTML")

            # Завершение печати
            elif state == "complete" and last_state == "printing":
                msg = "✅ Печать успешно завершена!"
                print(f"[Telegram] {msg}")
                if ALLOWED_CHAT_ID:
                    bot.send_message(chat_id=ALLOWED_CHAT_ID, text=msg)

            # Ошибка
            elif state == "error" and last_state == "printing":
                msg = "⚠️ Ошибка во время печати!"
                print(f"[Telegram] {msg}")
                if ALLOWED_CHAT_ID:
                    bot.send_message(chat_id=ALLOWED_CHAT_ID, text=msg)

            last_state = state
            last_filename = filename

        except Exception as e:
            print(f"[Watcher] Ошибка: {e}")

        time.sleep(2)


def get_printer_status_text():
    try:
        ps = get_print_stats()
        ds = get_display_status()
        idle = get_idle_timeout()
        ex = get_extruder()
        hb = get_heater_bed()

        state = ps.get("state", "unknown")
        filename = ps.get("filename", "-")
        printing_time = idle.get("printing_time", 0)
        progress = ds.get("progress", 0) * 100
        message = ds.get("message", "")

        extruder_temp = ex.get("temperature", 0)
        extruder_target = ex.get("target", 0)
        bed_temp = hb.get("temperature", 0)
        bed_target = hb.get("target", 0)

        text = "Printer Monitor\n" + "="*40 + "\n"
        text += f"Файл:          {filename}\n"
        text += f"Статус:        {state}\n"
        text += f"Прогресс:      {progress:.1f}%\n"
        text += f"Время печати:  {format_time(printing_time)}\n"
        text += f"Экструдер:     {extruder_temp:.1f}/{extruder_target:.1f} °C\n"
        text += f"Стол:          {bed_temp:.1f}/{bed_target:.1f} °C\n"
        if message:
            text += f"Сообщение:     {message}\n"
        text += "="*40
        return text
    except Exception as e:
        return f"Ошибка получения данных: {e}"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [KeyboardButton("Статус принтера")],
        [KeyboardButton("Пауза"), KeyboardButton("Продолжить")],
        [KeyboardButton("Прекратить печать")],
        [KeyboardButton("Вкл/Выкл подсветку стола")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text(
        "Бот запущен",
        reply_markup=reply_markup
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    allowed_id = ALLOWED_CHAT_ID

    if allowed_id and user_id != allowed_id:
        await update.message.reply_text("У вас нет доступа к этому боту.")
        return

    text = update.message.text.strip()

    if text == "Статус принтера":
        status_text = get_printer_status_text()
        await update.message.reply_text(f"<pre>{status_text}</pre>", parse_mode="HTML")

    elif text == "Пауза":
        send_gcode("PAUSE")
        await update.message.reply_text("Печать приостановлена.")

    elif text == "Продолжить":
        send_gcode("RESUME")
        await update.message.reply_text("Печать возобновлена.")

    elif text == "Прекратить печать":
        send_gcode("CANCEL_PRINT")
        await update.message.reply_text("Печать отменена.")

    elif text == "Вкл/Выкл подсветку стола":
        state = toggle_led()
        if state is not None:
            text = "Подсветка включена." if state == 1 else "Подсветка выключена."
            await update.message.reply_text(text)
        else:
            await update.message.reply_text("Ошибка управления подсветкой.")

    else:
        await update.message.reply_text("Неизвестная команда. Нажми кнопку меню.")


def run_telegram_bot():
    if not BOT_TOKEN:
        print("TELEGRAM_BOT_TOKEN не задан — бот не запущен.")
        return

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("✅ Telegram-бот успешно запущен (опрос сообщений...)")
    application.run_polling()


def clear_console():
    os.system("cls" if os.name == "nt" else "clear")

def console_monitor():
    while True:
        try:
            status_text = get_printer_status_text()
            clear_console()
            print(status_text)
        except Exception as e:
            clear_console()
            print(f"Ошибка: {e}")
        time.sleep(2)

if __name__ == "__main__":
    bot_thread = threading.Thread(target=run_telegram_bot, daemon=True)
    bot_thread.start()

    watcher_thread = threading.Thread(target=printer_watcher, daemon=True)
    watcher_thread.start()

    console_monitor()
