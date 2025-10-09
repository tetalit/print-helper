# printer/control.py
from .api import get_printer_data, send_gcode_script

def toggle_led():
    try:
        url = "output_pin LED"
        data = get_printer_data(url)
        current_value = data["result"]["status"]["output_pin LED"]["value"]
        new_value = 0 if current_value == 1 else 1
        send_gcode_script(f"SET_PIN PIN=LED VALUE={new_value}")
        return new_value
    except Exception as e:
        print(f"Ошибка переключения LED: {e}")
        return None