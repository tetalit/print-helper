#!/usr/bin/env python3
"""Test improved regex patterns for material extraction"""

import re

filename = "snowflake-with_hanger-3_PETG_32m34s.gcode"
materials = ["PLA", "PETG", "ABS"]

print(f"Testing filename: {filename}")
print()

def extract_material_from_filename_new(filename: str) -> str | None:
    """New improved function to extract material from filename"""
    for mat in ["PLA", "PETG", "ABS"]:
        # Pattern: match material surrounded by non-word characters or at string boundaries
        pattern = rf"(?:^|[^a-zA-Z0-9])(?P<material>{mat})(?:$|[^a-zA-Z0-9])"
        match = re.search(pattern, filename.upper())
        if match:
            return match.group('material')
    return None

# Test the new function
result = extract_material_from_filename_new(filename)
print(f"New function result: {result}")

# Test with more filenames
test_files = [
    "part_PLA_1h20m.gcode",
    "test-PETG-file.gcode",
    "ABS_model_v2.gcode",
    "unknown_material.gcode",
    "my_PETG_part.gcode",
    "PLA_test.gcode"
]

print("\nTesting other filenames:")
for test_file in test_files:
    result = extract_material_from_filename_new(test_file)
    print(f"  {test_file} -> {result}")