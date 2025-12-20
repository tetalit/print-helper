MATERIAL_LIMITS = {
    "PLA":  (190, 220),
    "PETG": (220, 265),
    "ABS":  (230, 270),
}

def auto_label(material, nozzle_delta, nozzle_std):
    if material not in MATERIAL_LIMITS:
        return "UNKNOWN"

    if nozzle_delta > 7 or nozzle_std > 4:
        return "DEFECT_RISK"
    elif nozzle_delta > 3 or nozzle_std > 2:
        return "WARNING"
    return "OK"