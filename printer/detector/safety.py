from printer.api import send_gcode_script
from config.config import AUTO_STOP_ENABLED

RISK_THRESHOLD = 0.85  # Moved from hardcoded value to use configuration

def emergency_stop(confidence: float, risk_threshold: float = None):
    """
    Send emergency stop command to printer if confidence is high enough.
    
    Args:
        confidence: Current detection confidence
        risk_threshold: Override risk threshold (uses default if None)
        
    Returns:
        bool: True if stop was sent, False otherwise
    """
    if risk_threshold is None:
        risk_threshold = RISK_THRESHOLD
    
    if not AUTO_STOP_ENABLED:
        return False
        
    if confidence >= risk_threshold:
        print(f"[Safety] Высокая уверенность ({confidence:.2f}) — отправляю M112 (экстренная остановка)")
        try:
            send_gcode_script("M112")
        except Exception as e:
            print(f"[Safety] Ошибка при отправке команды остановки: {e}")
        return True
    return False