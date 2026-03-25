# PIMSLO Feature List

## Camera & Capture

- **Still image capture** via quad Arducam camera module (4656x3496 full resolution)
- **Video recording** via libcamera-vid with configurable framerate (1-30 fps)
- **Live camera preview** via Qt GL window overlay on GUI
- **Auto-focus** support (continuous mode via libcamera AfMode)
- **Configurable resolution**: 1080p (1920x1080) or 720p (1280x720)
- **Photo/Video mode toggle** via physical GPIO switch (GPIO 17)
- **Shutter trigger** via: rotary encoder full revolution, encoder button press, or GUI button

## Image Processing

- **Quadrant extraction**: crops single quad-camera image into 4 separate images using multiprocessing Pool(4)
- **Parallax/wiggle effect** with 4 strength levels:
  - None (0.0), Low (0.1), Normal (0.2), High (0.3)
- **Animated GIF creation** with oscillating sequence (1-2-3-4-3-2-1)
- **MP4 creation** with H.264 encoding and yuv420p pixel format
- **Configurable GIF framerate** (1-30 fps, default 6)
- **Configurable loop count** (0=infinite, 1-30)
- **FFmpeg retry logic** (3 retries with error windows)
- **Bulk re-processing** of originals folder

## Camera Controls

- **Brightness** via ADC analog input (ADS1115 channel 1, range -1.0 to 1.0)
- **Analog gain** via ADC analog input (ADS1115 channel 0, range 1-100)
- **Saturation** adjustment (0-32, default 1.0) via GUI slider
- **Contrast** adjustment (0-32, default 1.0) via GUI slider
- **Sharpness** adjustment (0-16, default 1.0) via GUI slider

## Hardware Integration

- **Rotary encoder** (Adafruit STEMMA QT I2C at 0x36) for menu navigation and shutter
- **NeoPixel LED ring** (6 LEDs) for status: red=ready, green=processing, blue/orange=states
- **PiSugar 3 Pro** battery monitoring via TCP socket (127.0.0.1:8423)
- **ADC** (ADS1115) for analog brightness and gain controls
- **GPIO switch** (pin 17) for photo/video mode toggle
- **Automatic I2C device retry** (10-second interval) for hot-plug support
- **Graceful degradation**: each hardware component has a `has_*` flag; UI adapts when hardware is unavailable

## User Interface

- **Full-screen GUI** on 4.3" Waveshare LCD (1280x960) via guizero
- **Main menu** with 6 side buttons: Shutter, Color, Gallery, Sync, Image Config, Settings
- **Top status bar**: Photo/Video mode, Analog Gain, Brightness, WiFi status, Battery level
- **Gallery view**: ListBox navigation with GIF/PNG preview, video playback via VLC
- **Color settings panel**: checkboxes to enable saturation/contrast/sharpness sliders
- **Image config panel**: parallax, resolution, framerate, loop count, auto-upload toggle
- **Settings panel**: About, Reset Config, Restart App, WiFi settings
- **Sync panel**: USB sync, Rclone sync, bulk MP4+GIF export with progress indicators
- **QR code display** for Google Drive shareable links (auto-timeout 60 seconds)
- **5-step progress bar** via colored clear buttons
- **Screen timeout** (90 seconds) with DPMS power management

## File Management

- **Auto-incrementing photo numbering** (1-1,000,000) with collision detection
- **Raw image preservation** (configurable via "raws" setting)
- **Originals backup** in separate directory
- **Automatic cleanup** of raw files after processing
- **File deletion** (individual and bulk) from gallery
- **USB drive auto-detection** and file copy via rsync

## Cloud & Network

- **Google Drive upload** via rclone (copy + shareable link generation)
- **Auto-upload** after capture (when auto_upload=ON and WiFi available)
- **MP4 creation + upload workflow** with cancel support
- **QR code shareable links** via rclone link command
- **USB sync** via rsync with progress tracking
- **WiFi monitoring** (45-second interval, internet check via google.com)
- **RaspAP wireless AP** (SSID: Pimslo, password: pimslo123)
- **mDNS** via avahi-daemon ({hostname}.local)

## Background Photo Processing

Photos are processed entirely in the background, allowing rapid-fire capture:
- Press shutter → flash → camera immediately returns to preview
- Processing (crop + GIF creation) happens in a background thread
- Gallery shows "Processing..." placeholder within 3-5 seconds
- Multiple captures can be queued — each processes in order
- No waiting between shots

## Configuration

12 configurable parameters stored in `~/.config/PIMSLO/pimslo.conf`:

| Parameter | Values | Default |
|-----------|--------|---------|
| photo_number | 1-1,000,000 | 1 |
| parralax_strength | None/Low/Normal/High | Normal |
| resolution | [1920,1080] or [1280,720] | [1920,1080] |
| format | gif/mp4 | gif |
| vid_framerate | 1-30 | 15 |
| gif_framerate | 1-30 | 6 |
| loop_count | 0-30 (0=infinite) | 0 |
| raws | true/false | true |
| auto_upload | ON/OFF | ON |
| screen_timeout | 30-300 seconds | 90 |
| encoder_sensitivity | 5-25 steps | 10 |
| focus_mode | continuous/manual | continuous |

## Simulation Mode

- Run the full GUI on any computer without Raspberry Pi hardware
- All hardware (camera, GPIO, I2C, ADC, NeoPixel) is mocked via `simulation.py`
- Simulated camera capture generates a colored test pattern image
- File paths redirect to OS temp directory
- Launch: `python pimslo.py --simulate` or `PIMSLO_SIMULATE=true python pimslo.py`
- Install deps: `pip install -r requirements-sim.txt`

## Capture Feedback

- **Flash**: Quick full-screen white flash (150ms) on every capture — shutter button or encoder
- **Instant gallery item**: A placeholder "Processing..." image appears in Gallery within 3-5 seconds of capture
- **Grid preview**: After cropping, a 2x2 quadrant grid thumbnail replaces the placeholder
- **Auto-update to GIF**: Gallery auto-refreshes every 3 seconds — when the GIF finishes, the preview transitions to the animated GIF automatically (no need to leave and re-enter Gallery)

## Rotary Encoder Navigation

The rotary encoder serves dual purpose depending on context:

- **Main view**: Full rotation (10+ position change) triggers photo capture. Button press also triggers capture.
- **Gallery panel**: CW rotation moves selection down (next file), CCW moves up (previous file). Preview updates as you navigate.
- **Other panels**: Encoder movement is tracked but doesn't trigger capture while panels are open.

The encoder communicates with the UI via Qt signals (`encoder_moved`) for thread-safe gallery navigation.

## UI Screen Walkers

Automated test scripts that walk through every screen and take screenshots:

- **`tests/test_sim_screens.py`** - Walks all screens in simulation mode, captures screenshots to `/tmp/pimslo_sim_screenshots/`
- **`tests/test_real_screens.py`** - Walks all screens on real hardware, captures screenshots to `/tmp/pimslo_real_screenshots/`

Both scripts programmatically click: Main Menu, Color Settings (with slider toggles), Gallery, Sync, Image Config (Parallax, Resolution, Framerate, Loop, Auto Upload), Settings, and back to Main Menu.

## Standalone Tools

- **manual-gif.py**: Command-line tool for creating stereoscopic GIFs from a single image
  - Configurable parallax strength, framerate, loop count
  - GIF and MP4 output
  - FFmpeg retry logic
  - Input validation
