"""
Unified configuration management system for the 3D printer monitoring system.
"""
import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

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
    conf_thresh: float = 0.6
    iou_thresh: float = 0.5
    consensus_k: int = 3
    window_s: float = 6.0
    sample_interval: float = 2.0
    cooldown_after_alert: float = 10.0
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
            self.model_path = os.path.join(os.getcwd(), "yolo_spaghetti_93%.pt")
        
        # Set default runtime config path
        if not self.runtime_config_path:
            self.runtime_config_path = os.path.join(os.path.dirname(__file__), "runtime_config.json")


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
            'model_path': os.getenv("YOLO_MODEL_PATH") or os.path.join(os.getcwd(), "yolo_spaghetti_93%.pt")
        }
        
        # Load runtime config and override static config if present
        runtime_config = self._load_runtime_config()
        if runtime_config:
            static_config.update(runtime_config)
        
        self._config = Config(**static_config)
        logger.info("Configuration loaded successfully")
    
    def _load_runtime_config(self) -> Dict[str, Any]:
        """Load runtime configuration from JSON file."""
        config_path = os.path.join(os.path.dirname(__file__), "runtime_config.json")
        try:
            if os.path.exists(config_path):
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
            config_path = self._config.runtime_config_path
            # Ensure directory exists
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            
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
        try:
            # Re-validate required fields
            if not self._config.printer_ip:
                raise ValueError("PRINTER_IP not set in environment")
            if not self._config.bot_token:
                raise ValueError("BOT_TOKEN not set in environment")
            if not self._config.allowed_chat_id:
                raise ValueError("ALLOWED_CHAT_ID not set in environment")
            
            # Validate numeric ranges
            if not (0.0 < self._config.conf_thresh <= 1.0):
                raise ValueError(f"conf_thresh must be between 0.0 and 1.0, got {self._config.conf_thresh}")
            if not (0.0 < self._config.iou_thresh <= 1.0):
                raise ValueError(f"iou_thresh must be between 0.0 and 1.0, got {self._config.iou_thresh}")
            if self._config.consensus_k < 1:
                raise ValueError(f"consensus_k must be positive, got {self._config.consensus_k}")
            if self._config.window_s <= 0:
                raise ValueError(f"window_s must be positive, got {self._config.window_s}")
            if self._config.sample_interval <= 0:
                raise ValueError(f"sample_interval must be positive, got {self._config.sample_interval}")
            if self._config.cooldown_after_alert < 0:
                raise ValueError(f"cooldown_after_alert must be non-negative, got {self._config.cooldown_after_alert}")
            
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