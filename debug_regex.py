#!/usr/bin/env python3
"""Debug regex pattern for material extraction"""

import re

# Test the exact pattern used in the function
filename = "snowflake-with_hanger-3_PETG_32m34s.gcode"
materials = ["PLA", "PETG", "ABS"]

print(f"Testing filename: {filename}")
print()

for mat in materials:
    pattern = rf"\b{mat}\b"
    print(f"Pattern for {mat}: '{pattern}'")
    
    # Test if the pattern matches
    match = re.search(pattern, filename.upper())
    print(f"  Match found: {match}")
    if match:
        print(f"  Match group: {match.group()}")
        print(f"  Match span: {match.span()}")
    print()
    
    # Also test without word boundaries
    simple_pattern = rf"{mat}"
    simple_match = re.search(simple_pattern, filename.upper())
    print(f"Simple pattern for {mat}: '{simple_pattern}'")
    print(f"  Simple match found: {simple_match}")
    if simple_match:
        print(f"  Simple match group: {simple_match.group()}")
    print("-" * 40)