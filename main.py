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
from utils.logger import setup_logging, get_logger
from printer.dataset_collector import DatasetCollector
import sys

# Set up logging
logger = setup_logging()
logger = get_logger('main')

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
            logger.error(f"Console monitor error: {e}")
            clear_console()
            print(f"Ошибка консоли: {e}")

        if stop_event.wait(timeout=2):
            break

def run_telegram_thread():
    try:
        run_telegram_bot()
    except Exception as e:
        logger.error(f"Telegram bot thread error: {e}")

def run_watcher_thread(watcher: PrintWatcher):
    try:
        watcher.run()
    except Exception as e:
        logger.error(f"Print watcher thread error: {e}")

def run_spaghetti_thread():
    try:
        # запускаем run_spaghetti_detector в отдельном потоке
        spaghetti_detector.run_spaghetti_detector()
    except Exception as e:
        logger.error(f"Spaghetti detector thread error: {e}")

def run_dataset_collector_thread(collector: DatasetCollector):
    try:
        collector.run()
    except Exception as e:
        logger.error(f"Dataset collector thread error: {e}")

def _graceful_shutdown(watcher_instance=None):
    logger.info("Shutting down...")
    stop_event.set()

    # Попытка корректно остановить watcher, если есть метод stop()
    try:
        if watcher_instance and hasattr(watcher_instance, "stop"):
            watcher_instance.stop()
    except Exception as e:
        logger.error(f"Error stopping watcher: {e}")

    # Попытка остановить детектор
    try:
        detector = spaghetti_detector.get_detector_instance()
        if detector and hasattr(detector, "stop"):
            detector.stop()
    except Exception as e:
        logger.error(f"Error stopping spaghetti detector: {e}")

    logger.info("Shutdown complete")

if __name__ == "__main__":
    try:
        removed = cleanup_old_images(TEMP_DIR, max_age_hours=72)
        logger.info(f"Cleaned up old snapshots: removed {removed} photos")
        print(f"Очистка старых снимков: удалено {removed} фото")
        
        # Telegram bot
        telegram_thread = threading.Thread(target=run_telegram_thread, daemon=True, name="TelegramBot")
        telegram_thread.start()

        # Создаём watcher и запускаем его в потоке, чтобы иметь ссылку для .stop()
        watcher = PrintWatcher()
        watcher_thread = threading.Thread(target=run_watcher_thread, args=(watcher,), daemon=True, name="PrintWatcher")
        watcher_thread.start()

        # Spaghetti detector — запускаем в отдельном потоке (safety: если функция блокирует)
        spaghetti_thread = threading.Thread(target=run_spaghetti_thread, daemon=True, name="SpaghettiDetector")
        spaghetti_thread.start()

        # Dataset collector — запускаем в отдельном потоке
        dataset_collector = DatasetCollector(csv_path="print_dataset.csv", interval=2.0)
        dataset_thread = threading.Thread(target=run_dataset_collector_thread, args=(dataset_collector,), daemon=True, name="DatasetCollector")
        dataset_thread.start()

        # Обработчик сигнала SIGINT для корректного завершения
        def _on_sigint(signum, frame):
            _graceful_shutdown(watcher_instance=watcher)

        signal.signal(signal.SIGINT, _on_sigint)
        signal.signal(signal.SIGTERM, _on_sigint)

        # Запускаем монитор в основном потоке
        console_monitor()
        
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Main application error: {e}")
        print(f"Critical error: {e}", file=sys.stderr)
    finally:
        _graceful_shutdown(watcher_instance=watcher)
