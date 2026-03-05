import io
import os
import cv2
import re
from pathlib import Path
from telegram import (
    Update,
    KeyboardButton,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from config.config import BOT_TOKEN, ALLOWED_CHAT_ID
from printer.detector.camera import fetch_snapshot
from printer.status import (
    get_print_stats,
    get_display_status,
    get_idle_timeout,
    get_extruder,
    get_heater_bed,
    format_time,
)
from printer.control import toggle_led
from printer.api import send_gcode_script
from printer.detector.core import TrainingDataManager
from utils.paths import spaghetti_alerts_dir, confirmed_defects_dir, false_positives_dir
from utils.health_check import get_health_report
import asyncio


# --- Основные функции ---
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

        text = f"Файл:          {filename}\n"
        text += f"Статус:        {state}\n"
        text += f"Прогресс:      {progress:.1f}%\n"
        text += f"Время печати:  {format_time(printing_time)}\n"
        text += f"Экструдер:     {extruder_temp:.1f}/{extruder_target:.1f} °C\n"
        text += f"Стол:          {bed_temp:.1f}/{bed_target:.1f} °C\n"
        if message:
            text += f"Сообщение:     {message}\n"
        return text
    except Exception as e:
        return f"Ошибка получения данных: {e}"


# --- Обработчики Telegram ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [KeyboardButton("Статус принтера")],
        [KeyboardButton("Пауза"), KeyboardButton("Продолжить")],
        [KeyboardButton("Прекратить печать")],
        [KeyboardButton("Вкл/Выкл подсветку стола")],
        [KeyboardButton("Оценить дефекты")],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("Бот запущен", reply_markup=reply_markup)


async def health_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /health command - show system health status."""
    report = get_health_report()
    
    status_text = "<b>Состояние системы:</b>\n\n"
    
    for service_name, service_status in report["services"].items():
        icon = "✅" if service_status["healthy"] else "❌"
        status_text += f"{icon} <b>{service_name.title()}:</b> {service_status['message']}\n"
        if service_status.get("latency_ms"):
            status_text += f"   ⏱ {service_status['latency_ms']:.0f} ms\n"
    
    if not report["overall_healthy"]:
        status_text += "\n⚠️ Некоторые сервисы работают с ошибками!"
    
    await update.message.reply_text(status_text, parse_mode="HTML")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if ALLOWED_CHAT_ID and user_id != ALLOWED_CHAT_ID:
        await update.message.reply_text("У вас нет доступа к этому боту.")
        return

    text = update.message.text.strip()

    if text == "Статус принтера":
        status_text = get_printer_status_text()
        try:
            frame_bgr = fetch_snapshot()
            success, encoded = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            if success:
                bio = io.BytesIO(encoded.tobytes())
                bio.name = "status.jpg"
                await update.message.reply_photo(
                    photo=bio, caption=f"<pre>{status_text}</pre>", parse_mode="HTML"
                )
            else:
                await update.message.reply_text(f"<pre>{status_text}</pre>", parse_mode="HTML")
        except Exception as e:
            await update.message.reply_text(
                f"<pre>{status_text}</pre>\n\n(Фото недоступно: {e})", parse_mode="HTML"
            )

    elif text == "Пауза":
        # безопасная отправка PAUSE — только если печать идёт
        state = get_print_stats().get("state", "").lower()
        if state != "printing":
            await update.message.reply_text(f"Невозможно поставить на паузу (текущий статус: {state}).")
            return
        try:
            send_gcode_script("PAUSE")
            await update.message.reply_text("Печать приостановлена.")
        except RuntimeError as e:
            await update.message.reply_text(f"Ошибка при отправке PAUSE: {e}")

    elif text == "Продолжить":
        state = get_print_stats().get("state", "").lower()
        if state not in ["paused"]:
            await update.message.reply_text("Принтер не находится в состоянии 'paused'. Невозможно продолжить.")
            return
        try:
            send_gcode_script("RESUME")
            await update.message.reply_text("Печать возобновлена.")
        except RuntimeError as e:
            msg = str(e)
            if "Must home axis first" in msg:
                await update.message.reply_text("Невозможно продолжить: требуется калибровка осей (Home).")
            else:
                await update.message.reply_text(f"Ошибка отправки RESUME: {e}")

    elif text == "Прекратить печать":
        state = get_print_stats().get("state", "").lower()
        if state not in ["printing", "paused"]:
            await update.message.reply_text("Принтер не печатает — отмена не требуется.")
            return
        try:
            send_gcode_script("CANCEL_PRINT")
            await update.message.reply_text("Печать отменена.")
        except RuntimeError as e:
            await update.message.reply_text(f"Ошибка при отправке CANCEL_PRINT: {e}")

    elif text == "Вкл/Выкл подсветку стола":
        state_led = toggle_led()
        if state_led is not None:
            msg = "Подсветка включена." if state_led == 1 else "Подсветка выключена."
            await update.message.reply_text(msg)
        else:
            await update.message.reply_text("Ошибка управления подсветкой.")

    elif text == "Оценить дефекты":
        await show_defect_review_menu(update, context)

    else:
        await update.message.reply_text("Неизвестная команда. Нажми кнопку меню.")


# --- Меню оценки дефектов ---
async def show_defect_review_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    manager = TrainingDataManager()
    files = manager.list_pending_alerts(limit=5)

    if not files:
        await update.message.reply_text("Нет необработанных дефектов.")
        return

    for path in files:
        # пытаемся вытащить уверенность из имени файла или метаданных (если есть)
        conf = 0.0
        filename = os.path.basename(path)
        # Look for various confidence patterns in the filename
        # Pattern 1: _conf_0.84 or conf_0.84
        conf_match = re.search(r'(?:_|^)conf_(\d+(?:\.\d+)?)', filename)
        if conf_match:
            try:
                conf = float(conf_match.group(1))
            except ValueError:
                conf = 0.0
        else:
            # Pattern 2: _0.84 (from spaghetti_alert_1234567890_0.84.jpg format)
            # Split by underscore and look for decimal numbers at the end
            parts = filename.replace('.jpg', '').replace('.jpeg', '').replace('.png', '').split('_')
            # Check the last few parts for confidence-like values
            for i in range(len(parts)-1, max(-1, len(parts)-3), -1):  # Check last 2-3 parts
                part = parts[i]
                if '.' in part and part.count('.') == 1:
                    try:
                        possible_conf = float(part)
                        # Check if it looks like a confidence value (between 0 and 1)
                        if 0 <= possible_conf <= 1:
                            conf = possible_conf
                            break
                    except ValueError:
                        continue

        # If no confidence was extracted from filename, try to get it from the training data
        if conf == 0.0:
            for entry in manager.data.get("entries", []):
                if entry["photo_path"] == path:
                    conf = entry.get("confidence", 0.0)
                    break

        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("Подтвердить дефект", callback_data=f"defect_true|{filename}|{conf:.2f}"),
                InlineKeyboardButton("Ложное срабатывание", callback_data=f"defect_false|{filename}|{conf:.2f}")
            ]
        ])
        try:
            with open(path, "rb") as f:
                await update.message.reply_photo(photo=f, caption=f"Проверка дефекта: {filename}\nconf={conf:.2f}", reply_markup=kb)
        except Exception as e:
            await update.message.reply_text(f"Не удалось отправить {filename}: {e}")


# --- Обработка нажатий обратной связи ---
async def handle_defect_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split("|")
    if len(data) != 3:
        return

    action, filename, conf_str = data
    try:
        conf = float(conf_str)
    except Exception:
        conf = None

    # First, check if the file exists in the alerts directory
    original_path = str(spaghetti_alerts_dir() / filename)
    # If not in alerts dir, it might already be moved to training data directories
    if not os.path.exists(original_path):
        # Look in confirmed_defects and false_positives directories
        confirmed_path = str(confirmed_defects_dir() / filename)
        false_positive_path = str(false_positives_dir() / filename)
        if os.path.exists(confirmed_path):
            photo_path = confirmed_path
        elif os.path.exists(false_positive_path):
            photo_path = false_positive_path
        else:
            # File might not exist anymore, but we can still record the feedback
            # We'll use the original path as a reference, even if file doesn't exist
            photo_path = original_path
    else:
            photo_path = original_path
    manager = TrainingDataManager()

    if action == "defect_true":
        manager.add_entry(photo_path, conf, confirmed=True)
        await query.edit_message_caption(caption=f"Дефект подтверждён (уверенность {conf:.2f})" if conf is not None else "✅ Дефект подтверждён")

    elif action == "defect_false":
        manager.add_entry(photo_path, conf, confirmed=False)
        await query.edit_message_caption(caption=f"Ложное срабатывание (уверенность {conf:.2f})" if conf is not None else "❌ Ложное срабатывание")


def run_telegram_bot():
    # Create a new event loop for this thread
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        application = Application.builder().token(BOT_TOKEN).build()
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("health", health_command))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        application.add_handler(CallbackQueryHandler(handle_defect_feedback))

        print("Telegram-бот запущен (опрос сообщений...)")
        application.run_polling()
    finally:
        loop.close()
