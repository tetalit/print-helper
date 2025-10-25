import os
import time

def cleanup_old_images(folder, max_age_hours=72):
    now = time.time()
    removed = 0
    if not os.path.exists(folder):
        return 0

    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            age_hours = (now - os.path.getmtime(path)) / 3600
            if age_hours > max_age_hours:
                try:
                    os.remove(path)
                    removed += 1
                except Exception:
                    pass
    return removed