import io
import cv2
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
from printer.detector.training_data_manager import TrainingDataManager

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
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("Бот запущен", reply_markup=reply_markup)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if ALLOWED_CHAT_ID and user_id != ALLOWED_CHAT_ID:
        await update.message.reply_text("У вас нет доступа к этому боту.")
        return

    text = update.message.text.strip()
    ps = get_print_stats()
    state = ps.get("state", "unknown")

    if text == "Статус принтера":
        status_text = get_printer_status_text()
        try:
            from printer.detector.camera import fetch_snapshot
            frame_bgr = fetch_snapshot()
            success, encoded = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            if success:
                bio = io.BytesIO(encoded.tobytes())
                bio.name = "status.jpg"
                await update.message.reply_photo(photo=bio, caption=f"<pre>{status_text}</pre>", parse_mode="HTML")
            else:
                await update.message.reply_text(f"<pre>{status_text}</pre>", parse_mode="HTML")
        except Exception as e:
            await update.message.reply_text(f"<pre>{status_text}</pre>\n\n(Фото недоступно: {e})", parse_mode="HTML")

    elif text == "Пауза":
        if state not in ["printing"]:
            await update.message.reply_text(f"Невозможно приостановить печать, текущий статус: {state}")
            return
        try:
            send_gcode_script("PAUSE")
            await update.message.reply_text("Печать приостановлена.")
        except RuntimeError as e:
            await update.message.reply_text(f"Ошибка при отправке PAUSE: {e}")

    elif text == "Продолжить":
        if state not in ["paused"]:
            await update.message.reply_text(f"Невозможно продолжить печать, текущий статус: {state}")
            return
        try:
            send_gcode_script("RESUME")
            await update.message.reply_text("Печать возобновлена.")
        except RuntimeError as e:
            msg = str(e)
            if "Must home axis first" in msg:
                await update.message.reply_text("Невозможно продолжить печать: необходимо откалибровать оси (home).")
            else:
                await update.message.reply_text(f"Ошибка отправки RESUME: {e}")

    elif text == "Прекратить печать":
        if state not in ["printing", "paused"]:
            await update.message.reply_text(f"Невозможно прекратить печать, текущий статус: {state}")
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

    else:
        await update.message.reply_text("Неизвестная команда. Нажми кнопку меню.")

# --- Интерактивные кнопки обратной связи по дефектам ---
async def send_defect_feedback(bot, chat_id, photo_path, conf):

   # Вызывается из detector.notifier после отправки уведомления. Создаёт сообщение с кнопками "Подтвердить" / "Ложный"
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Подтвердить дефект", callback_data=f"defect_true|{photo_path}|{conf}"),
                InlineKeyboardButton("Ложное срабатывание", callback_data=f"defect_false|{photo_path}|{conf}"),
            ]
        ]
    )
    with open(photo_path, "rb") as f:
        await bot.send_photo(
            chat_id=chat_id,
            photo=f,
            caption=f"Подтвердите результат обнаружения (уверенность {conf:.2f})",
            reply_markup=keyboard,
        )


async def handle_defect_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data.split("|")
    if len(data) != 3:
        return

    action, photo_path, conf_str = data
    conf = float(conf_str)
    manager = TrainingDataManager()

    if action == "defect_true":
        manager.add_entry(photo_path, conf, confirmed=True)
        await query.edit_message_caption(
            caption=f"Дефект подтверждён (уверенность {conf:.2f})"
        )

    elif action == "defect_false":
        manager.add_entry(photo_path, conf, confirmed=False)
        await query.edit_message_caption(
            caption=f"Ложное срабатывание (уверенность {conf:.2f})"
        )

# --- Запуск бота ---
def run_telegram_bot():
    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(handle_defect_feedback))

    print("Telegram-бот запущен (опрос сообщений...)")
    application.run_polling()
