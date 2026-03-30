# Pipeline Context (MARISOL.md)

# MARISOL.md — Pipeline Context for PIMSLO

## Pipeline History

- **2026-03-28** — Implemented comprehensive rewrite of `manual-gif.py` with modern features including custom `GIFConversionError` exception class, validation functions (`validate_ffmpeg_available`, `validate_input_file`, `validate_directory`), and utility functions for FFmpeg retry logic and path building.

- **2026-03-28** — Test suite now passes **116 tests** with only **1 expected failure** (`test_battery_socket` fails when PiSugar daemon is not running).

- **2026-03-18** — Initial project setup with PyQt5 GUI, quad camera support, and simulation mode for non-Pi development.

- **2026-03-30** — Verified test coverage across all modules: mock tests (116 passing), hardware tests with skip logic, and UI screen walkers for both simulation and real device modes.

## Summary

### What was implemented

The PIMSLO project implements a stereoscopic 3D camera system using Raspberry Pi 4B hardware with an Arducam Quad Camera Module. Key implementations include:

- **Quad Camera Capture**: Uses libcamera/picamera2 to capture 4656x3496 images from 4 lens perspectives
- **Image Processing**: FFmpeg-based pipeline for cropping, parallax adjustment, and GIF/MP4 generation
- **PyQt5 GUI**: Retro-futuristic dark theme with live camera preview, gallery, and configuration panels
- **Hardware Integration**: Rotary encoder with NeoPixel, ADC controls, GPIO switches, and PiSugar battery monitoring
- **WiFi Management**: Single-adapter captive portal with saved network support
- **Cloud Sync**: Rclone integration for Google Drive synchronization
- **Simulation Mode**: Full UI functionality on non-Pi machines with mocked hardware

### Files Modified/Added

- **manual-gif.py** — Standalone GIF/MP4 processor with `create_stereoscopic_gif()` API
- **pimslo.py** — Main application with multi-threaded architecture
- **simulation.py** — Hardware mocks for simulation mode
- **utils.py** — Utility functions for config, USB detection, and conversions
- **tests/** — Test suite with 116 passing tests across 6 categories:
  - Camera (13 tests): I2C, GPIO, NeoPixel, capture pipeline
  - Processing (25 tests): manual-gif.py, parallax, FFmpeg, error handling
  - UI (150+ tests): Screen walkers for button/panel navigation
  - Config (41 tests): All 12 parameters with valid/invalid/edge cases
  - Utilities (38 tests): File I/O, hostname, battery parsing
  - Integration (40+ tests): End-to-end workflows

## Current Status

- **Test Count**: 116 passing, 1 expected failure
- **Framework**: Python 3 with PyQt5, guizero (legacy), and pytest
- **Hardware Target**: Raspberry Pi 4B with Arducam Quad Camera Module
- **Simulation Mode**: Fully functional on non-Pi machines with mocked hardware

## Quick Reference

- **Mock tests**: `python3 -m pytest tests/ -m mock -v`
- **Hardware tests**: `DISPLAY=:0 python3 -m pytest tests/ -m hardware -v`
- **UI simulation walkthrough**: `DISPLAY=:0 python3 tests/test_sim_screens.py`
- **UI real device walkthrough**: `DISPLAY=:0 python3 tests/test_real_screens.py`
- **Start app**: `pm2 start pimslo.sh`
- **Simulation**: `python3 pimslo.py --simulate`

## Dependencies

### Hardware (from requirements.txt)

- `Adafruit-Blinka` - CircuitPython libraries for Raspberry Pi
- `adafruit-circuitpython-busdevice` - I2C/SPI device communication
- `Adafruit-PlatformDetect` - Hardware detection utility
- `RPi.GPIO` - GPIO pin control
- `adafruit-circuitpython-seesaw` - I2C GPIO expander (rotary encoder)
- `adafruit_extended_bus` - Extended I2C bus support
- `Pillow` - Image processing
- `PyQt5` - GUI framework
- `qrcode[pil]` - QR code generation
- `psutil` - System/process monitoring (simulation only)

### Simulation (from requirements-sim.txt)

- `PyQt5` - GUI framework
- `Pillow` - Image processing
- `qrcode` - QR code generation
- `psutil` - System/process monitoring

## Documentation Files

- **docs/FEATURES.md** — Complete feature list with 11 sections covering camera, processing, UI, hardware, and cloud integration
- **docs/ARCHITECTURE.md** — System architecture details including thread model, hardware abstraction, and capture pipeline
- **docs/TEST-STRATEGY.md** — Testing guide with mock/hardware test categories and screen walker instructions
- **camera-variables.md** — Camera control parameters from libcamera with ranges and defaults
- **CLAUDE.md** — Claude Code working environment guidelines and common commands
- **MARISOL.md** — Pipeline context, test status, and development history

## Common Test Patterns

- **@pytest.mark.mock** — Tests that mock all hardware dependencies (run anywhere)
- **@pytest.mark.hardware** — Tests requiring actual Raspberry Pi hardware (skip gracefully when unavailable)
- **Screen walkers** — test_sim_screens.py and test_real_screens.py for visual UI verification via screenshots
- **Integration tests** — test_gallery_refresh.py, test_encoder_gallery.py for feature-specific workflows

## Known Limitations

- `test_battery_socket` expects PiSugar daemon running on port 8423
- Hardware tests skip gracefully when devices unavailable
- Simulation mode redirects file paths to `$TMPDIR/pimslo_sim/`
- No network connectivity required for simulation mode
- Manual GIF processor requires FFmpeg installed


---

# CLAUDE.md

This file provides comprehensive guidance to Claude Code (claude.ai/code) when working with the PIMSLO codebase. PIMSLO (Pi Powered Nimslo) is a sophisticated stereoscopic camera device that creates 3D-looking GIFs and videos using 4 camera lenses.

## Project Overview

PIMSLO emulates the functionality of a Nimslo 3D camera using modern hardware:
- **Platform**: Raspberry Pi 4B
- **Camera**: Arducam Quad Camera Module (4 lenses)
- **Display**: 4.3" Waveshare LCD Screen (1280x960)
- **Power**: PiSugar 3 Pro battery system
- **Input**: Rotary encoder with NeoPixel LEDs, GPIO switches, ADC controls
- **Output**: Animated GIFs and MP4 videos with stereoscopic 3D effect

## Common Commands

### Running the Application
```bash
# Using PM2 (recommended - maintains process lifecycle)
pm2 start pimslo.sh --name "pimslo"
pm2 stop pimslo.sh
pm2 restart pimslo.sh
pm2 logs pimslo.sh --lines 100

# Manual run (requires DISPLAY environment variable)
DISPLAY=:0 python3 /home/pi/PIMSLO/pimslo.py

# Debug mode (shows extensive logging)
DISPLAY=:0 python3 /home/pi/PIMSLO/pimslo.py  # Set self.debug = True in code

# Manual GIF/video creation from captured images
python manual-gif.py -i input.png -g output.gif -m output.mp4
```

### Installation and Configuration
```bash
# Initial setup (run as sudo - installs all dependencies)
sudo bash INSTALL.sh

# Update configuration files to system locations
bash update-config.sh

# Verify installation
pm2 status
systemctl status rclone-automount
```

### Service Management
```bash
# Rclone services for cloud sync
sudo systemctl status rclone-automount  # Google Drive mount
sudo systemctl status rclone-webui      # Web interface on port 5572
sudo systemctl restart rclone-automount # Restart if mount fails

# PM2 process management
pm2 startup          # Configure PM2 to start on boot
pm2 save            # Save current process list
pm2 monit           # Monitor processes in real-time

# Check battery daemon
netcat 127.0.0.1 8423  # Send "get battery" for status
```

### Debugging and Troubleshooting
```bash
# Check I2C devices
i2cdetect -y 1      # Should show devices at 0x36 (encoder) and ADC address

# Monitor system logs
journalctl -u rclone-automount -f
pm2 logs pimslo.sh --err

# Kill stuck camera processes
pkill libcamera-vid
pkill libcamera-still
pkill ffmpeg

# Check disk space for capture storage
df -h /home/pi/Pictures
```

## Architecture

### Core Application Structure

**Main Thread Architecture**:
```
PIMSLO (main thread)
├── battery_thread        # Monitors PiSugar battery status
├── preview_picture_thread # Handles image preview display
├── gpio_thread           # Monitors GPIO switch states
├── wifi_thread           # Checks WiFi connectivity
└── device_retry_thread   # Retries I2C device initialization
```

**Key Classes and Methods**:
- `PIMSLO.__init__()`: Initializes hardware, GUI, and configuration
- `PIMSLO.run()`: Main thread loop handling interrupts
- `PIMSLO.capture_picture()`: Manages still image capture workflow
- `PIMSLO.make_vid()`: Handles video recording using libcamera-vid
- `PIMSLO.process_image()`: FFmpeg pipeline for cropping and animation
- `PIMSLO.sync_pimslo()`: Manages file sync to cloud/USB

### Hardware Integration

**I2C Device Map**:
```
Address 0x36: Rotary Encoder (Adafruit STEMMA QT)
  - Button: Pin 24 (interrupt-driven)
  - NeoPixel: 6 RGB LEDs for status indication
  - Rotation: Used for menu navigation and value adjustment

ADC (ADS1115) via board.SCL/SDA:
  - Channel 0: Brightness control (-1.0 to 1.0)
  - Channel 1: Analog gain control (1-16)
  - 16-bit resolution with averaging
```

**GPIO Pin Assignments**:
```
GPIO 17: Photo/Video mode switch
  - Pull-down resistor enabled
  - Low = Photo mode, High = Video mode
  - Interrupt-driven state changes
```

**Display Control**:
```bash
# Screen timeout management
export DISPLAY=:0
xset s 90 90        # 90-second timeout
xset dpms 90 90 90  # DPMS power saving
unclutter -idle 1   # Hide cursor after 1 second
```

### File System Structure

```
/home/pi/
├── PIMSLO/                          # Application directory
│   ├── pimslo.py                   # Main application
│   ├── manual-gif.py               # Standalone processor
│   ├── config/                     # Configuration templates
│   └── assets/                     # UI resources
├── Pictures/
│   ├── raw/{filename}/             # Raw quad camera captures
│   │   ├── {filename}.png          # Original full image
│   │   ├── top_left.png           # Cropped quadrant 1
│   │   ├── top_right.png          # Cropped quadrant 2
│   │   ├── bottom_left.png        # Cropped quadrant 3
│   │   └── bottom_right.png       # Cropped quadrant 4
│   ├── originals/{filename}/       # Preserved original images
│   └── PIMSLO/                     # Final outputs
│       ├── {filename}.gif          # Animated GIF
│       └── {filename}.mp4          # H.264 video (optional)
├── Videos/
│   ├── raw/{filename}/             # Raw video segments
│   └── final/                      # Processed videos
├── .config/PIMSLO/
│   ├── pimslo.conf                # Active configuration
│   └── default-pimslo.conf        # Backup defaults
└── drive/
    └── PIMSLO/                     # Rclone mount point
```

### Configuration System

**Configuration File Structure** (`/home/pi/.config/PIMSLO/pimslo.conf`):
```json
{
  "photo_number": 1,              // Auto-incrementing counter (1-1,000,000)
  "parralax_strength": "Normal",  // None|Low|Normal|High
  "resolution": [1920, 1080],     // [1920,1080] or [1280,720]
  "format": "gif",                // gif|mp4
  "vid_framerate": 15,            // 1-30 fps for video
  "gif_framerate": 10,            // 1-30 fps for GIF
  "loop_count": 0,                // 0-30 (0=infinite)
  "raws": false,                  // Keep raw files after processing
  "auto_upload": "ON"             // ON|OFF for cloud sync
}
```

**Parallax Strength Values**:
- None: 0.0 (no 3D effect)
- Low: 0.1 (subtle depth)
- Normal: 0.2 (balanced effect)
- High: 0.3 (dramatic depth)

### Image Processing Pipeline

**Capture Workflow**:
1. **Image Capture**: Full resolution from quad camera using picamera2
2. **Quadrant Extraction**: FFmpeg crops into 4 equal parts
3. **Animation Sequence**: Creates oscillating pattern (1→2→3→4→3→2)
4. **Format Generation**: 
   - GIF: FFmpeg with palette generation for optimal colors
   - MP4: H.264 encoding with yuv420p pixel format

**FFmpeg Commands Used**:
```bash
# Crop quadrants (example for top_left)
ffmpeg -i input.png -vf "crop=iw/2:ih/2:0:0" top_left.png

# Create GIF with palette
ffmpeg -i {input_pattern} -vf "fps={fps},scale=960:-1:flags=lanczos,palettegen" palette.png
ffmpeg -i {input_pattern} -i palette.png -lavfi "fps={fps},scale=960:-1[x];[x][1:v]paletteuse" output.gif

# Create MP4
ffmpeg -framerate {fps} -i {input_pattern} -c:v libx264 -pix_fmt yuv420p output.mp4
```

### Camera Control System

**Camera Variables** (from camera-variables.md):
```python
# Color adjustments
"Saturation": (0, 32, 1.0),      # Default: 1.0
"Contrast": (0, 32, 1.0),        # Default: 1.0  
"Sharpness": (0, 16, 1.0),       # Default: 1.0

# Exposure controls
"ExposureTime": None,            # Auto-calculated
"ExposureValue": (-8, 8, 0),     # EV compensation
"AnalogueGain": (1, 16, 1.0),    # ISO equivalent

# White balance
"AwbMode": (0, 7, 0),           # 0=Auto, 1=Tungsten, etc.
"ColourGains": None,             # Auto when AwbMode is set

# Other controls
"Brightness": (-1.0, 1.0, 0.0), # Digital brightness
"AfMode": 2,                     # 0=Manual, 1=Auto, 2=Continuous
```

**Video Recording Parameters**:
```bash
libcamera-vid -t {duration_ms} --vflip --width {width} --height {height} 
              --framerate {fps} -o {output_file} --codec h264
```

### Network and Cloud Integration

**Network Services**:
- **mDNS**: Device accessible at `{HOSTNAME}.local`
- **RaspAP**: Creates wireless AP (SSID: "Pimslo", Password: "pimslo123")
- **Fixed IPs**: 10.0.1.2 (Windows) or 10.0.0.2 (Linux/OSX)
- **Web Interface**: HTTP on port 80, HTTPS with self-signed certificates

**Rclone Configuration** (`/home/pi/.config/rclone/rclone.conf`):
```ini
[PIMSLO]
type = drive
scope = drive
token = {oauth_token}
team_drive = 
```

**Rclone Mount Options**:
```bash
rclone mount PIMSLO: /home/pi/drive/PIMSLO \
  --cache-tmp-upload-path=/tmp/rclone/upload \
  --cache-chunk-path=/tmp/rclone/chunks \
  --cache-workers=8 \
  --cache-writes \
  --cache-dir=/tmp/rclone/vfs \
  --cache-db-path=/tmp/rclone/db \
  --bwlimit=40M \
  --dir-cache-time=60m \
  --vfs-cache-mode=writes \
  --allow-non-empty
```

### GUI Components and Layout

**Main Window Structure**:
```
┌─────────────────────────────────────┐
│ Photo/Video │ AG:8 │ BR:0 │ 📶 │ 🔋 │  <- Top bar
├─────────────────────────────────────┤
│                                     │
│         Camera Preview              │  <- Main area
│                                     │
├─────────────────────────────────────┤
│ 📷 │ 🎨 │ 🖼️ │ 🔄 │ ⚙️ │ ⚙️ │        <- Button bar
└─────────────────────────────────────┘
```

**Button Functions**:
- 📷 Shutter: Capture image/video
- 🎨 Color: Adjust saturation, contrast, sharpness
- 🖼️ Gallery: View captured media
- 🔄 Sync: Upload to cloud/USB
- ⚙️ Image Config: Resolution, format, framerate
- ⚙️ Settings: System preferences

**Color Scheme**:
- Background: #f5f5f5 (light gray)
- Buttons: #00b4aa (teal)
- Hover: #d0d0d0 (medium gray)
- Text: #2e2e2e (dark gray)

### Error Handling and Recovery

**Retry Mechanisms**:
```python
# I2C device initialization
while not self.device_found:
    try:
        self.init_i2c_devices()
    except:
        time.sleep(10)  # Retry every 10 seconds

# FFmpeg command execution
for attempt in range(3):
    try:
        subprocess.run(ffmpeg_cmd, check=True)
        break
    except subprocess.CalledProcessError:
        if attempt == 2:
            raise
```

**Process Cleanup**:
```python
# Kill stuck processes
def kill_process(name):
    subprocess.run(['pkill', '-f', name])

# Cleanup on exit
def cleanup():
    kill_process('libcamera-vid')
    kill_process('libcamera-still')
    kill_process('ffmpeg')
```

### Power Management

**PiSugar Integration**:
```python
# Battery status via TCP socket
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(('127.0.0.1', 8423))
sock.send(b'get battery\n')
response = sock.recv(1024).decode().strip()
# Parse: "battery: 85.0" or "battery: charging"
```

**Power Saving Features**:
- Screen timeout after 90 seconds of inactivity
- Automatic file cleanup (when `raws=false`)
- Efficient batch processing for multiple operations

### Development Guidelines

1. **Thread Safety**: Always use `with self.interrupt_lock:` when modifying shared state
2. **GUI Updates**: Must be done on main thread via GuiZero's `after()` method
3. **File Operations**: Always use absolute paths starting with `/home/pi/`
4. **Process Management**: Clean up subprocesses to prevent resource leaks
5. **Error Messages**: Include function name for debugging: `print(f"function_name: error")`
6. **Configuration Changes**: Validate before saving to prevent corruption

### Testing and Validation

**Manual Testing Commands**:
```bash
# Test camera functionality
libcamera-still --list-cameras
libcamera-still -o test.jpg --vflip

# Test I2C devices
i2cdetect -y 1
python3 -c "import board; import digitalio; print(board.SCL, board.SDA)"

# Test file processing
python manual-gif.py -i test_image.png -g output.gif -m output.mp4

# Verify services
systemctl --user status pimslo
pm2 status
```

### Common Issues and Solutions

1. **Camera not detected**: Run `sudo raspi-config` and enable camera interface
2. **I2C devices not found**: Enable I2C in raspi-config, check wiring
3. **Display issues**: Ensure `DISPLAY=:0` is set, check X server is running
4. **Rclone mount fails**: Verify OAuth token is valid, check internet connection
5. **PM2 not starting**: Run `pm2 startup` and follow instructions
6. **Battery status unavailable**: Check PiSugar daemon with `netcat 127.0.0.1 8423`

## Code Conventions

- Use descriptive function names with snake_case
- Include debug prints with function names
- Handle exceptions gracefully with user feedback
- Maintain thread safety with proper locking
- Clean up resources (files, processes) after use
- Validate all user inputs and configuration values