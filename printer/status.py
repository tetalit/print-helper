from .api import get_printer_data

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

def format_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"