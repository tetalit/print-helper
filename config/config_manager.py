"""
Unified configuration management system for the 3D printer monitoring system.
"""
import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from dotenv import load_dotenv
from utils.paths import model_path, runtime_config_path

load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class Config:
    """Configuration data class containing all settings for the system."""
    # Environment-based settings
    printer_ip: str
    bot_token: str
    allowed_chat_id: str

    # Detection settings
    auto_stop_enabled: bool = True
    conf_thresh: float = field(default=0.6, metadata={'min': 0.0, 'max': 1.0})
    iou_thresh: float = field(default=0.5, metadata={'min': 0.0, 'max': 1.0})
    consensus_k: int = field(default=5, metadata={'min': 1})
    window_s: float = field(default=6.0, metadata={'min': 0.1})
    sample_interval: float = field(default=2.0, metadata={'min': 0.1})
    cooldown_after_alert: float = field(default=10.0, metadata={'min': 0.0})
    model_path: str = ""

    # Runtime configuration path
    runtime_config_path: str = ""

    def __post_init__(self):
        """Validate configuration after initialization."""
        if not self.printer_ip:
            raise ValueError("PRINTER_IP not set in environment")
        if not self.bot_token:
            raise ValueError("BOT_TOKEN not set in environment")
        if not self.allowed_chat_id:
            raise ValueError("ALLOWED_CHAT_ID not set in environment")

        # Set default model path if not provided
        if not self.model_path:
            self.model_path = str(model_path())

        # Set default runtime config path
        if not self.runtime_config_path:
            self.runtime_config_path = str(runtime_config_path())

        # Validate numeric ranges
        self._validate_numeric('conf_thresh', 0.0, 1.0)
        self._validate_numeric('iou_thresh', 0.0, 1.0)
        self._validate_numeric('consensus_k', 1, None)
        self._validate_numeric('window_s', 0.1, None)
        self._validate_numeric('sample_interval', 0.1, None)
        self._validate_numeric('cooldown_after_alert', 0.0, None)

    def _validate_numeric(self, name: str, min_val: Optional[float], max_val: Optional[float]):
        """Validate a numeric configuration value."""
        value = getattr(self, name, None)
        if value is None:
            return
        if min_val is not None and value < min_val:
            raise ValueError(f"{name} must be >= {min_val}, got {value}")
        if max_val is not None and value > max_val:
            raise ValueError(f"{name} must be <= {max_val}, got {value}")


class ConfigManager:
    """Centralized configuration manager that handles both static and runtime configuration."""
    
    def __init__(self):
        self._config: Optional[Config] = None
        self._load_config()
    
    def _load_config(self) -> None:
        """Load configuration from environment variables and runtime config."""
        # Load static config from environment
        static_config = {
            'printer_ip': os.getenv("PRINTER_IP"),
            'bot_token': os.getenv("BOT_TOKEN"),
            'allowed_chat_id': os.getenv("TELEGRAM_CHAT_ID"),
            'auto_stop_enabled': os.getenv("AUTO_STOP_ENABLED", "True").lower() in ("true", "1", "yes"),
            'conf_thresh': float(os.getenv("CONF_THRESH", "0.6")),
            'iou_thresh': float(os.getenv("IOU_THRESH", "0.5")),
            'consensus_k': int(os.getenv("CONSENSUS_K", "3")),
            'window_s': float(os.getenv("WINDOW_S", "6.0")),
            'sample_interval': float(os.getenv("SAMPLE_INTERVAL", "2.0")),
            'cooldown_after_alert': float(os.getenv("COOLDOWN_AFTER_ALERT", "10.0")),
            'model_path': os.getenv("YOLO_MODEL_PATH") or str(model_path())
        }

        # Load runtime config and override static config if present
        runtime_config = self._load_runtime_config()
        if runtime_config:
            static_config.update(runtime_config)

        self._config = Config(**static_config)
        logger.info("Configuration loaded successfully")

    def _load_runtime_config(self) -> Dict[str, Any]:
        """Load runtime configuration from JSON file."""
        config_path = runtime_config_path()
        try:
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    runtime_config = json.load(f)
                    logger.info(f"Runtime configuration loaded from {config_path}")
                    return runtime_config
        except Exception as e:
            logger.error(f"Error loading runtime configuration: {e}")

        return {}

    def save_runtime_config(self) -> None:
        """Save runtime configuration to JSON file."""
        if not self._config:
            raise RuntimeError("Configuration not initialized")

        runtime_config = {
            'conf_thresh': self._config.conf_thresh,
            'iou_thresh': self._config.iou_thresh,
            'consensus_k': self._config.consensus_k,
            'window_s': self._config.window_s,
            'sample_interval': self._config.sample_interval,
            'cooldown_after_alert': self._config.cooldown_after_alert
        }

        try:
            config_path = Path(self._config.runtime_config_path)
            # Ensure directory exists
            config_path.parent.mkdir(parents=True, exist_ok=True)

            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(runtime_config, f, indent=2, ensure_ascii=False)
            logger.info(f"Runtime configuration saved to {config_path}")
        except Exception as e:
            logger.error(f"Error saving runtime configuration: {e}")
    
    def get_config(self) -> Config:
        """Get the current configuration."""
        if not self._config:
            raise RuntimeError("Configuration not initialized")
        return self._config
    
    def update_config(self, **kwargs) -> None:
        """Update configuration values and save to runtime config."""
        if not self._config:
            raise RuntimeError("Configuration not initialized")
        
        for key, value in kwargs.items():
            if hasattr(self._config, key):
                setattr(self._config, key, value)
                logger.info(f"Updated configuration: {key} = {value}")
            else:
                logger.warning(f"Unknown configuration key: {key}")
        
        # Save updated runtime config
        self.save_runtime_config()
    
    def validate_config(self) -> bool:
        """Validate the current configuration."""
        if not self._config:
            logger.error("Configuration not initialized")
            return False
        
        try:
            # Config is already validated in __post_init__
            # This method just confirms it's loaded
            return True
        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            return False


# Global configuration manager instance
_config_manager = ConfigManager()


def get_config() -> Config:
    """Get the global configuration."""
    return _config_manager.get_config()


def update_config(**kwargs) -> None:
    """Update the global configuration."""
    _config_manager.update_config(**kwargs)


def validate_config() -> bool:
    """Validate the global configuration."""
    return _config_manager.validate_config()