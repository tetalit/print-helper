import time
import threading
from utils import clear_console
from tg_bot.bot import run_telegram_bot
from printer.status import get_print_stats, get_display_status, get_idle_timeout, get_extruder, get_heater_bed, format_time
from printer.watcher import PrintWatcher
from printer.spaghetti_detector import run_spaghetti_detector

def console_monitor():
    while True:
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
            print("Printer Monitor")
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

        time.sleep(2)

def run_watcher():
    watcher = PrintWatcher()
    watcher.run()

def run_spaghetti_detector_thread():
        run_spaghetti_detector()


if __name__ == "__main__":
    threading.Thread(target=run_telegram_bot, daemon=True, name="TelegramBot").start()

    threading.Thread(target=run_watcher, daemon=True, name="PrintWatcher").start()

    threading.Thread(target=run_spaghetti_detector_thread, daemon=True, name="SpaghettiDetector").start()
    console_monitor()