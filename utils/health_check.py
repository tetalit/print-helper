"""
Health check system for the 3D printer monitoring system.
Monitors the status of critical services: camera, OctoPrint, Telegram.
"""
import time
import asyncio
import requests
from typing import Dict, Optional, Tuple
from telegram import Bot
from config.config import PRINTER_IP, BOT_TOKEN, ALLOWED_CHAT_ID
from utils.logger import get_logger
from utils.camera import CameraService

logger = get_logger('health')


class HealthStatus:
    def __init__(self, healthy: bool, message: str = "", latency_ms: Optional[float] = None):
        self.healthy = healthy
        self.message = message
        self.latency_ms = latency_ms
        self.timestamp = time.time()

    def to_dict(self) -> Dict:
        return {
            "healthy": self.healthy,
            "message": self.message,
            "latency_ms": self.latency_ms,
            "timestamp": self.timestamp
        }


class HealthChecker:
    """Centralized health checker for all system components."""

    def __init__(self, printer_ip: str = None, bot_token: str = None, chat_id: str = None):
        self.printer_ip = printer_ip or PRINTER_IP
        self.bot_token = bot_token or BOT_TOKEN
        self.chat_id = chat_id or ALLOWED_CHAT_ID
        self.camera_service = CameraService(printer_ip=self.printer_ip) if self.printer_ip else None
        self._last_check: Dict[str, HealthStatus] = {}

    def check_octoprint(self) -> HealthStatus:
        """Check if OctoPrint API is accessible."""
        if not self.printer_ip:
            return HealthStatus(False, "PRINTER_IP not configured")

        start_time = time.time()
        try:
            url = f"http://{self.printer_ip}/api/version"
            headers = {"Content-Type": "application/json"}
            response = requests.get(url, headers=headers, timeout=5)
            latency_ms = (time.time() - start_time) * 1000

            if response.status_code == 200:
                data = response.json()
                version = data.get("server", "unknown")
                return HealthStatus(True, f"OctoPrint v{version}", latency_ms)
            else:
                return HealthStatus(False, f"HTTP {response.status_code}", latency_ms)

        except requests.exceptions.Timeout:
            return HealthStatus(False, "Connection timeout (5s)")
        except requests.exceptions.ConnectionError as e:
            return HealthStatus(False, f"Connection error: {str(e)[:50]}")
        except Exception as e:
            return HealthStatus(False, f"Error: {str(e)[:50]}")

    def check_camera(self) -> HealthStatus:
        """Check if the camera is accessible and returns valid images."""
        if not self.camera_service:
            return HealthStatus(False, "Camera service not initialized")

        start_time = time.time()
        try:
            frame = self.camera_service.fetch_snapshot_safe()
            latency_ms = (time.time() - start_time) * 1000

            if frame is not None:
                h, w = frame.shape[:2]
                return HealthStatus(True, f"Camera OK ({w}x{h})", latency_ms)
            else:
                return HealthStatus(False, "Failed to fetch snapshot")

        except Exception as e:
            return HealthStatus(False, f"Error: {str(e)[:50]}")

    def check_telegram(self) -> HealthStatus:
        """Check if Telegram bot API is accessible."""
        if not self.bot_token:
            return HealthStatus(False, "BOT_TOKEN not configured")

        start_time = time.time()
        try:
            # Create a completely independent event loop in a separate thread
            # This avoids conflicts with the bot's polling loop
            import threading
            
            result = {'me': None, 'error': None}
            
            def run_check():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    bot = Bot(token=self.bot_token)
                    result['me'] = loop.run_until_complete(bot.get_me())
                except Exception as e:
                    result['error'] = e
                finally:
                    loop.close()
            
            thread = threading.Thread(target=run_check)
            thread.start()
            thread.join(timeout=5)
            
            if thread.is_alive():
                return HealthStatus(False, "Telegram API timeout (5s)")
            
            if result['error']:
                raise result['error']
            
            me = result['me']
            latency_ms = (time.time() - start_time) * 1000
            return HealthStatus(True, f"Bot @{me.username}", latency_ms)

        except asyncio.TimeoutError:
            return HealthStatus(False, "Telegram API timeout (5s)")
        except Exception as e:
            return HealthStatus(False, f"Error: {str(e)[:50]}")

    def check_all(self) -> Dict[str, HealthStatus]:
        """Check all services and return their status."""
        results = {
            "octoprint": self.check_octoprint(),
            "camera": self.check_camera(),
            "telegram": self.check_telegram()
        }
        self._last_check = results
        return results

    def is_healthy(self) -> bool:
        """Check if all services are healthy."""
        if not self._last_check:
            self.check_all()
        return all(status.healthy for status in self._last_check.values())

    def get_status_report(self) -> Dict:
        """Get a comprehensive status report."""
        if not self._last_check:
            self.check_all()

        all_healthy = all(status.healthy for status in self._last_check.values())
        return {
            "overall_healthy": all_healthy,
            "services": {
                name: status.to_dict()
                for name, status in self._last_check.items()
            },
            "timestamp": time.time()
        }


# Global health checker instance
_health_checker: Optional[HealthChecker] = None


def get_health_checker() -> HealthChecker:
    """Get the global health checker instance."""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker()
    return _health_checker


def check_system_health() -> Dict[str, HealthStatus]:
    """Check all system services and return their status."""
    return get_health_checker().check_all()


def is_system_healthy() -> bool:
    """Check if all system services are healthy."""
    return get_health_checker().is_healthy()


def get_health_report() -> Dict:
    """Get a comprehensive health report."""
    return get_health_checker().get_status_report()
