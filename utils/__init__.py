"""
Utilities package for the 3D printer monitoring system.
"""

from .material_mapping import extract_material_from_filename, MATERIAL_MAP
from .rolling_stats import RollingStats
from .autorules import auto_label, MATERIAL_LIMITS

__all__ = [
    'extract_material_from_filename',
    'MATERIAL_MAP',
    'RollingStats',
    'auto_label',
    'MATERIAL_LIMITS'
]

def clear_console():
    return None