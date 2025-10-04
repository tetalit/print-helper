from http.client import responses

import requests
import os
import time
from dotenv import load_dotenv

load_dotenv()

PRINTER_IP = os.getenv("PRINTER_IP")
if not PRINTER_IP:
    raise ValueError("Printer_IP не задан")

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

if __name__ == "__main__":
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
            print("K1 Printer Monitor")
            print("="*40)
            print(f"Файл:          {filename}")
            print(f"Статус:        {state}")
            print(f"Прогресс:      {progress:.1f}%")
            print(f"Время печати:   {format_time(printing_time)}")
            print(f"Экструдер:     {extruder_temp:.1f}/{extruder_target:.1f} °C")
            print(f"Стол:          {bed_temp:.1f}/{bed_target:.1f} °C")
            if message:
                print(f"Сообщение:     {message}")
            print("="*40)

        except Exception as e:
            print(f"Ошибка: {e}")

        time.sleep(2)
