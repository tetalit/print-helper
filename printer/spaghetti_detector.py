from .detector.service import SpaghettiDetectorService
from utils.logger import get_logger

logger = get_logger('spaghetti_detector')

# Global detector instance for backward compatibility
_detector = None

def run_spaghetti_detector(detector_service: SpaghettiDetectorService = None):
    """
    Run the spaghetti detector service.
    
    Args:
        detector_service: Optional pre-configured detector service instance.
                         If None, creates a new instance.
    """
    global _detector
    if _detector is None:
        if detector_service is None:
            _detector = SpaghettiDetectorService()
        else:
            _detector = detector_service
        logger.info("Starting spaghetti detector service")
        _detector.start()
    else:
        logger.warning("Spaghetti detector service already running")

def get_detector_instance():
    """Get the current detector instance for dependency injection."""
    global _detector
    return _detector
