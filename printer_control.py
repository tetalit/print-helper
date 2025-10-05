import os
import requests
from dotenv import load_dotenv

load_dotenv()

PRINTER_IP = os.getenv("PRINTER_IP")

def send_gcode(command: str):
    if not PRINTER_IP:
        raise ValueError("PRINTER_IP не задан в .env")

    url = f"http://{PRINTER_IP}/printer/gcode/script"
    payload = {"script": command}

    try:
        r = requests.post(url, json=payload, timeout=5)
        if r.status_code == 200:
            print(f"Команда выполнена: {command}")
        else:
            print(f"Ошибка {r.status_code}: {r.text}")

    except Exception as e:
        print(f"Ошибка отправки команды: {e}")

def toggle_led():
    try:
        url = f"http://{PRINTER_IP}/printer/objects/query?output_pin LED"
        r = requests.get(url, timeout=5).json()
        current_value = r["result"]["status"]["output_pin LED"]["value"]
        new_value = 0 if current_value == 1 else 1
        send_gcode(f"SET_PIN PIN=LED VALUE={new_value}")
        state = "ВКЛ" if new_value == 1 else "ВЫКЛ"
        print(f"Подсветка: {state}")
        return new_value
    except Exception as e:
        print(f"Ошибка переключения LED: {e}")
        return None

