# 3D Printer Monitoring System Documentation

## Overview
This is a comprehensive 3D printer monitoring system with spaghetti detection (print failure detection) and Telegram bot integration. The system monitors ongoing prints, detects failures, and provides real-time updates through a Telegram bot interface.

## Architecture

### Main Components
- **Main Application**: Orchestrates all services using a centralized application class
- **Printer Service**: Manages communication with the OctoPrint API
- **Telegram Bot Service**: Handles user interactions via Telegram
- **Spaghetti Detector**: Monitors for print failures using computer vision (YOLO)
- **Camera Service**: Centralized service for capturing images from the printer camera
- **Configuration Manager**: Unified configuration system with validation
- **Health Checker**: Monitors system components status
- **Path Manager**: Reliable path handling across the project

### Key Features
- Real-time print monitoring
- Spaghetti detection (print failure detection) with adaptive threshold
- Timelapse creation (GIF)
- Remote control via Telegram
- Adaptive learning from user feedback
- Graceful shutdown handling
- **NEW**: Health monitoring (`/health` command)
- **NEW**: Log rotation (10MB max per file)
- **NEW**: Reliable path handling (works from .exe and any directory)
- **NEW**: Configuration validation

## Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install opencv-python requests python-telegram-bot pillow numpy ultralytics python-dotenv pyyaml
   ```
3. Set up environment variables (`.env`):
   - `PRINTER_IP` - OctoPrint IP address
   - `TELEGRAM_CHAT_ID` - Your Telegram chat ID
   - `BOT_TOKEN` - Telegram bot token

## Configuration

All configuration settings are managed through the unified configuration system:

```python
from config.config_manager import ConfigManager
config = ConfigManager()
```

### Environment Variables
| Variable | Description | Default |
|----------|-------------|---------|
| `PRINTER_IP` | OctoPrint IP address | Required |
| `TELEGRAM_CHAT_ID` | Your Telegram chat ID | Required |
| `BOT_TOKEN` | Telegram bot token | Required |
| `AUTO_STOP_ENABLED` | Enable auto-stop on critical defects | `True` |
| `CONF_THRESH` | Detection confidence threshold | `0.6` |
| `IOU_THRESH` | IoU threshold for NMS | `0.5` |
| `CONSENSUS_K` | Frames needed for consensus | `3` |
| `WINDOW_S` | Time window for consensus (seconds) | `6.0` |
| `SAMPLE_INTERVAL` | Camera poll interval (seconds) | `2.0` |
| `COOLDOWN_AFTER_ALERT` | Cooldown between alerts (seconds) | `10.0` |

### Runtime Configuration
Runtime settings are stored in `config/runtime_config.json` and can be adjusted dynamically.

## Telegram Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Show main menu |
| `/health` | Check system health status |
| **Menu Buttons** | |
| Статус принтера | Get printer status + photo |
| Пауза | Pause current print |
| Продолжить | Resume paused print |
| Прервать печать | Cancel current print |
| Вкл/Выкл подсветку | Toggle bed LED |
| Оценить дефекты | Review detected defects |

## Services

### CameraService
Centralized service for capturing images from the printer camera with proper resource management.

### SpaghettiDetector
Uses YOLO computer vision to detect print failures with:
- Adaptive confidence threshold adjustment
- Temporal consensus (K frames in window)
- Non-maximum suppression

### TelegramBot
Handles user interactions, notifications, and remote commands.

### PrinterManager
Manages communication with the OctoPrint API for printer status and controls.

### HealthChecker
Monitors system components:
- OctoPrint API connectivity
- Camera availability
- Telegram bot status

## Error Handling
The system implements centralized error handling with:
- Proper logging with rotation (10MB max, 5 backups)
- Graceful degradation
- Thread-safe operations

## Logging
All important events are logged with appropriate severity levels:
- Log file: `logs/monitor.log`
- Rotation: 10MB per file
- Backups: 5 rotated files kept

## Directory Structure
```
3d_printer_parser/
├── config/              # Configuration files
├── logs/                # Log files (auto-created)
├── spaghetti_alerts/    # Temporary alert images
├── training_data/       # Labeled training data
│   ├── confirmed_defects/
│   └── false_positives/
├── timelapse_images/    # Timelapse frames
├── utils/
│   ├── paths.py         # Path management
│   ├── health_check.py  # Health monitoring
│   └── logger.py        # Logging setup
└── printer/
    └── detector/        # Detection components
```

## Security
- Input validation for all user inputs
- Secure handling of credentials (environment variables)
- Environment variable validation
- Allowed chat ID restriction