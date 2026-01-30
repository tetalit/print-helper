import requests
from config.config import PRINTER_IP

def get_printer_data(endpoint: str):
    url = f"http://{PRINTER_IP}/printer/objects/query?{endpoint}"
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"Ошибка подключения к принтеру ({url}): {e}")
    except ValueError as e:
        raise ValueError(f"Некорректный JSON от принтера ({url}): {e}")


def send_gcode_script(script: str):
    url = f"http://{PRINTER_IP}/printer/gcode/script"
    payload = {"script": script}
    try:
        r = requests.post(url, json=payload, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"Ошибка {r.status_code}: {r.text}")
    except Exception as e:
        raise RuntimeError(f"Ошибка отправки G-code: {e}")