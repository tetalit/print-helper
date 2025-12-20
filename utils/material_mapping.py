import re

MATERIAL_MAP = {
    "PLA": 0,
    "PETG": 1,
    "ABS": 2,
}

def extract_material_from_filename(filename: str) -> str | None:
    for mat in MATERIAL_MAP:
        if re.search(rf"\b{mat}\b", filename.upper()):
            return mat
    return None