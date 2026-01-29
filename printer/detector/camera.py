from typing import Optional

import numpy as np

from utils.camera import fetch_snapshot as _central_fetch_snapshot

def fetch_snapshot(timeout: float = 5.0) -> Optional[np.ndarray]:
    """
    Fetch a snapshot from the printer camera.
    
    Args:
        timeout: Request timeout in seconds (ignored as handled by central service)
        
    Returns:
        Image as numpy array (BGR format) or None if failed
    """
    # Use the centralized camera service
    return _central_fetch_snapshot()