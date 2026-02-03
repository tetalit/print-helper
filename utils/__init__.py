import os

def clear_console():
    """Clear the console in a cross-platform way."""
    os.system("cls" if os.name == "nt" else "clear")

__all__ = ["clear_console"]
