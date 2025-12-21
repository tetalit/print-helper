#!/usr/bin/env python3
"""Debug different regex patterns for material extraction"""

import re

filename = "snowflake-with_hanger-3_PETG_32m34s.gcode"
material = "PETG"

print(f"Testing filename: {filename}")
print(f"Looking for material: {material}")
print()

# Different patterns to try
patterns = [
    rf"\b{material}\b",           # Original: word boundaries
    rf"(^|_|-|\s){material}($|_|-|\s)",  # Allow _, -, space or start/end
    rf"[^a-zA-Z0-9]{material}[^a-zA-Z0-9]", # Non-alphanumeric chars around
    rf"(?:^|[^a-zA-Z0-9]){material}(?:$|[^a-zA-Z0-9])", # Non-capturing groups version
    rf"(?<!\w){material}(?!\w)", # Negative lookbehind and lookahead for word chars
]

for i, pattern in enumerate(patterns):
    print(f"Pattern {i+1}: '{pattern}'")
    match = re.search(pattern, filename.upper())
    print(f"  Match found: {match}")
    if match:
        print(f"  Match group: {match.group()}")
        print(f"  Match span: {match.span()}")
    print()