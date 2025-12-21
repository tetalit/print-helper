#!/usr/bin/env python3
"""Test script to check material extraction functionality"""

from utils.material_mapping import extract_material_from_filename, MATERIAL_MAP

# Test the filename from the problem
test_filename = "snowflake-with_hanger-3_PETG_32m34s.gcode"

print("Testing material extraction...")
print(f"Filename: {test_filename}")
material = extract_material_from_filename(test_filename)
print(f"Extracted material: {material}")

material_id = MATERIAL_MAP.get(material, -1)
print(f"Material ID: {material_id}")

# Additional tests
test_cases = [
    "test_PLA_file.gcode",
    "ABS_part.gcode", 
    "unknown_material.gcode",
    "PETG_test_file.gcode"
]

print("\nAdditional test cases:")
for case in test_cases:
    extracted = extract_material_from_filename(case)
    id_val = MATERIAL_MAP.get(extracted, -1)
    print(f"  {case} -> material: {extracted}, id: {id_val}")