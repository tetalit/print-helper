import re

MATERIAL_MAP = {
    "PLA": 0,
    "PETG": 1,
    "ABS": 2,
}

# допустимые разделители в имени файла
_DELIM = r"[_\-.]"

def extract_material_from_filename(filename: str) -> str | None:
    filename = filename.upper()

    for mat in MATERIAL_MAP.keys():
        pattern = rf"(?:^|{_DELIM})({mat})(?:$|{_DELIM})"

        if re.search(pattern, filename):
            return mat

    return None