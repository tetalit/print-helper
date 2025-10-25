import time
import threading
import signal
import importlib
from utils import clear_console
from tg_bot.bot import run_telegram_bot
from printer.status import (
    get_print_stats, get_display_status, get_idle_timeout,
    get_extruder, get_heater_bed, format_time
)
from printer.watcher import PrintWatcher
from printer import spaghetti_detector
from printer.cleanup import cleanup_old_images
from printer.detector.service import TEMP_DIR

stop_event = threading.Event()

def console_monitor():
    while not stop_event.is_set():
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

            clear_console()
            print("="*40)
            print(f"Файл:          {filename}")
            print(f"Статус:        {state}")
            print(f"Прогресс:      {progress:.1f}%")
            print(f"Время печати:  {format_time(printing_time)}")
            print(f"Экструдер:     {extruder_temp:.1f}/{extruder_target:.1f} °C")
            print(f"Стол:          {bed_temp:.1f}/{bed_target:.1f} °C")
            if message:
                print(f"Сообщение:     {message}")
            print("="*40)

        except Exception as e:
            clear_console()
            print(f"Ошибка консоли: {e}")

        stop_event.wait(timeout=2)

def run_telegram_thread():
    run_telegram_bot()  # run_polling() внутри блокирует, поэтому в отдельном потоке

def run_watcher_thread(watcher: PrintWatcher):
    watcher.run()  # blocking

def run_spaghetti_thread():
    # запускаем run_spaghetti_detector в отдельном потоке на всякий случай
    spaghetti_detector.run_spaghetti_detector()

def _graceful_shutdown(watcher_instance=None):
    print("Shutting down...")
    stop_event.set()

    # Попытка корректно остановить watcher, если есть метод stop()
    try:
        if watcher_instance and hasattr(watcher_instance, "stop"):
            watcher_instance.stop()
    except Exception as e:
        print("Error stopping watcher:", e)

    # Попытка остановить детектор — если модуль хранит экземпляр detector в sp._detector
    try:
        sp = importlib.import_module("printer.spaghetti_detector")
        det = getattr(sp, "_detector", None)
        if det and hasattr(det, "stop"):
            det.stop()
    except Exception as e:
        print("Error stopping spaghetti detector:", e)

if __name__ == "__main__":
    removed = cleanup_old_images(TEMP_DIR, max_age_hours=12)
    print(f"Очистка старых снимков: удалено {removed} фото")
    # Telegram bot
    threading.Thread(target=run_telegram_thread, daemon=True, name="TelegramBot").start()

    # Создаём watcher и запускаем его в потоке, чтобы иметь ссылку для .stop()
    watcher = PrintWatcher()
    threading.Thread(target=run_watcher_thread, args=(watcher,), daemon=True, name="PrintWatcher").start()

    # Spaghetti detector — запускаем в отдельном потоке (safety: если функция блокирует)
    threading.Thread(target=run_spaghetti_thread, daemon=True, name="SpaghettiDetector").start()

    # Обработчик сигнала SIGINT для корректного завершения
    def _on_sigint(signum, frame):
        _graceful_shutdown(watcher_instance=watcher)

    signal.signal(signal.SIGINT, _on_sigint)
    signal.signal(signal.SIGTERM, _on_sigint)

    # Запускаем монитор в основном потоке
    try:
        console_monitor()
    finally:
        _graceful_shutdown(watcher_instance=watcher)
