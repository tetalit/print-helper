import asyncio
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from config import BOT_TOKEN, ALLOWED_CHAT_ID
from printer.status import get_print_stats, get_display_status, get_idle_timeout, get_extruder, get_heater_bed, format_time
from printer.control import toggle_led
from printer.api import send_gcode_script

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

        text = "🖨️ Printer Monitor\n" + "="*40 + "\n"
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
    await update.message.reply_text("Бот запущен", reply_markup=reply_markup)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if ALLOWED_CHAT_ID and user_id != ALLOWED_CHAT_ID:
        await update.message.reply_text("У вас нет доступа к этому боту.")
        return

    text = update.message.text.strip()

    if text == "Статус принтера":
        status_text = get_printer_status_text()
        await update.message.reply_text(f"<pre>{status_text}</pre>", parse_mode="HTML")

    elif text == "Пауза":
        send_gcode_script("PAUSE")
        await update.message.reply_text("Печать приостановлена.")

    elif text == "Продолжить":
        send_gcode_script("RESUME")
        await update.message.reply_text("Печать возобновлена.")

    elif text == "Прекратить печать":
        send_gcode_script("CANCEL_PRINT")
        await update.message.reply_text("Печать отменена.")

    elif text == "Вкл/Выкл подсветку стола":
        state = toggle_led()
        if state is not None:
            msg = "Подсветка включена." if state == 1 else "Подсветка выключена."
            await update.message.reply_text(msg)
        else:
            await update.message.reply_text("Ошибка управления подсветкой.")

    else:
        await update.message.reply_text("Неизвестная команда. Нажми кнопку меню.")

def run_telegram_bot():
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Telegram-бот запущен (опрос сообщений...)")
    application.run_polling()