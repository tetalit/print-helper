import re

MATERIAL_MAP = {
    "PLA": 0,
    "PETG": 1,
    "ABS": 2,
}

def extract_material_from_filename(filename: str) -> str | None:
    for mat in MATERIAL_MAP:
        # Pattern: match material surrounded by non-word characters or at string boundaries
        pattern = rf"(?:^|[^a-zA-Z0-9])(?P<material>{mat})(?:$|[^a-zA-Z0-9])"
        match = re.search(pattern, filename.upper())
        if match:
            return match.group('material')
    return None