from .detector.service import SpaghettiDetectorService
from utils.logger import get_logger

logger = get_logger('spaghetti_detector')

# Global detector instance for backward compatibility
_detector = None

def run_spaghetti_detector(detector_service: SpaghettiDetectorService = None):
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
    global _detector
    return _detector
