"""
Path management utility for the 3D printer monitoring system.
Provides centralized, reliable path handling across the project.
"""
import os
import sys
from pathlib import Path
from typing import Optional
from utils.logger import get_logger

logger = get_logger('paths')


class PathManager:
    """
    Centralized path manager that handles all project paths reliably.
    Works correctly whether running from source, .exe, or any directory.
    """

    def __init__(self):
        self._project_root: Optional[Path] = None
        self._initialized = False

    def initialize(self, override_root: Optional[str] = None) -> None:
        """
        Initialize the path manager with the project root.

        Args:
            override_root: Optional override for project root path
        """
        if self._initialized:
            return

        if override_root:
            self._project_root = Path(override_root).resolve()
        else:
            # Try to detect project root
            self._project_root = self._detect_project_root()

        self._initialized = True
        logger.info(f"PathManager initialized: {self._project_root}")

    def _detect_project_root(self) -> Path:
        """
        Detect the project root directory by looking for key files.
        """
        # Method 1: Check if running as PyInstaller executable
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            exe_path = Path(sys.executable).parent
            if (exe_path / "yolo_spaghetti_93%.pt").exists():
                logger.info("Detected running as executable")
                return exe_path

        # Method 2: Check if running in development mode
        # Look for main.py or yolo_spaghetti_93%.pt
        current = Path.cwd()

        # Check current directory first
        if (current / "main.py").exists() or (current / "yolo_spaghetti_93%.pt").exists():
            logger.info("Detected project root in current directory")
            return current.resolve()

        # Check parent directories (up to 3 levels)
        for _ in range(3):
            if (current / "main.py").exists() or (current / "yolo_spaghetti_93%.pt").exists():
                logger.info(f"Detected project root at {current}")
                return current.resolve()
            current = current.parent

        # Fallback: use directory of this file's parent
        fallback = Path(__file__).resolve().parent.parent
        logger.warning(f"Using fallback project root: {fallback}")
        return fallback

    @property
    def project_root(self) -> Path:
        """Get the project root directory."""
        if not self._initialized:
            self.initialize()
        return self._project_root

    @property
    def config_dir(self) -> Path:
        """Get the config directory."""
        return self.project_root / "config"

    @property
    def logs_dir(self) -> Path:
        """Get the logs directory."""
        return self.project_root / "logs"

    @property
    def training_data_dir(self) -> Path:
        """Get the training data directory."""
        return self.project_root / "training_data"

    @property
    def confirmed_defects_dir(self) -> Path:
        """Get the confirmed defects directory."""
        return self.training_data_dir / "confirmed_defects"

    @property
    def false_positives_dir(self) -> Path:
        """Get the false positives directory."""
        return self.training_data_dir / "false_positives"

    @property
    def spaghetti_alerts_dir(self) -> Path:
        """Get the spaghetti alerts directory."""
        return self.project_root / "spaghetti_alerts"

    @property
    def timelapse_dir(self) -> Path:
        """Get the timelapse directory."""
        return self.project_root / "timelapse_images"

    @property
    def model_path(self) -> Path:
        """Get the default model path."""
        return self.project_root / "yolo_spaghetti_93%.pt"

    @property
    def runtime_config_path(self) -> Path:
        """Get the runtime config path."""
        return self.config_dir / "runtime_config.json"

    @property
    def training_data_json_path(self) -> Path:
        """Get the training data JSON path."""
        return self.project_root / "training_data.json"

    @property
    def log_file_path(self) -> Path:
        """Get the main log file path."""
        return self.logs_dir / "monitor.log"

    def ensure_directories(self) -> None:
        """Create all necessary directories if they don't exist."""
        dirs = [
            self.config_dir,
            self.logs_dir,
            self.training_data_dir,
            self.confirmed_defects_dir,
            self.false_positives_dir,
            self.spaghetti_alerts_dir,
            self.timelapse_dir,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)
        logger.debug("All project directories ensured")

    def get_absolute_path(self, path: str) -> Path:
        """
        Convert any path to an absolute path.
        If path is relative, it's relative to project root.
        """
        p = Path(path)
        if p.is_absolute():
            return p.resolve()
        return (self.project_root / p).resolve()

    def safe_path(self, path: str, must_exist: bool = False) -> Optional[Path]:
        """
        Safely resolve a path, optionally checking if it exists.

        Args:
            path: Path to resolve
            must_exist: If True, return None if path doesn't exist

        Returns:
            Resolved Path or None if it doesn't exist and must_exist=True
        """
        try:
            p = self.get_absolute_path(path)
            if must_exist and not p.exists():
                logger.warning(f"Path does not exist: {p}")
                return None
            return p
        except Exception as e:
            logger.error(f"Error resolving path '{path}': {e}")
            return None

    def join(self, *parts: str) -> Path:
        """Join path parts relative to project root."""
        return self.project_root.joinpath(*parts)


# Global path manager instance
_path_manager: Optional[PathManager] = None


def get_path_manager() -> PathManager:
    """Get the global path manager instance."""
    global _path_manager
    if _path_manager is None:
        _path_manager = PathManager()
        _path_manager.initialize()
    return _path_manager


def initialize_paths(root: Optional[str] = None) -> PathManager:
    """Initialize the global path manager with optional root override."""
    global _path_manager
    _path_manager = PathManager()
    _path_manager.initialize(root)
    return _path_manager


# Convenience functions for common paths
def project_root() -> Path:
    """Get project root directory."""
    return get_path_manager().project_root


def config_dir() -> Path:
    """Get config directory."""
    return get_path_manager().config_dir


def logs_dir() -> Path:
    """Get logs directory."""
    return get_path_manager().logs_dir


def training_data_dir() -> Path:
    """Get training data directory."""
    return get_path_manager().training_data_dir


def confirmed_defects_dir() -> Path:
    """Get confirmed defects directory."""
    return get_path_manager().confirmed_defects_dir


def false_positives_dir() -> Path:
    """Get false positives directory."""
    return get_path_manager().false_positives_dir


def spaghetti_alerts_dir() -> Path:
    """Get spaghetti alerts directory."""
    return get_path_manager().spaghetti_alerts_dir


def timelapse_dir() -> Path:
    """Get timelapse directory."""
    return get_path_manager().timelapse_dir


def model_path() -> Path:
    """Get model path."""
    return get_path_manager().model_path


def runtime_config_path() -> Path:
    """Get runtime config path."""
    return get_path_manager().runtime_config_path


def training_data_json_path() -> Path:
    """Get training data JSON path."""
    return get_path_manager().training_data_json_path


def log_file_path() -> Path:
    """Get log file path."""
    return get_path_manager().log_file_path
