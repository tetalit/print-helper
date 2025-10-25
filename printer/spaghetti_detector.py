from .detector.service import SpaghettiDetectorService

_detector = None

def run_spaghetti_detector():
    global _detector
    if _detector is None:
        _detector = SpaghettiDetectorService()
        _detector.start()
