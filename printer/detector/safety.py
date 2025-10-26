from printer.api import send_gcode_script

RISK_THRESHOLD = 0.83

def emergency_stop(confidence: float):
    if confidence >= RISK_THRESHOLD:
        print(f"[Safety] Высокая уверенность ({confidence:.2f}) — отправляю M112 (экстренная остановка)")
        try:
            send_gcode_script("M112")
        except Exception as e:
            print(f"[Safety] Ошибка при отправке команды остановки: {e}")
        return True
    return False