# PIMSLO (Pi Powered Nimslo)

PIMSLO is a stereoscopic camera that creates 3D-looking animated GIFs using 4 camera lenses. It emulates the classic Nimslo 3D camera, powered by a Raspberry Pi 4B with a quad camera module.

![PIMSLO](assets/pimslo.jpeg)

## Example 3D GIFs

![birds](assets/birds_are_not_real.gif)
![ball_out](assets/ball_out.gif)

## How It Works

1. **Capture**: The quad camera module takes a single image with 4 different perspectives
2. **Crop**: The image is split into 4 quadrants (top-left, top-right, bottom-left, bottom-right)
3. **Parallax**: Each quadrant is slightly offset based on its position to create a depth effect
4. **Animate**: The frames are assembled into an oscillating sequence (1→2→3→4→3→2→1) to create the classic "wiggle" 3D effect
5. **Output**: An animated GIF (and optionally MP4) is created and saved

Processing happens in the background — you can take multiple shots in rapid succession without waiting.

## Application Screenshots

### Main View — Camera Preview
![Main Menu](assets/screenshot_main_menu.png)
*Live camera preview with shutter button, status bar showing WiFi and battery, and side panel buttons.*

### Gallery — Browse Captured GIFs
![Gallery](assets/screenshot_gallery.png)
*File list with animated GIF preview. New captures appear automatically with a processing indicator.*

### Color & Focus Settings
![Color](assets/screenshot_color.png)
*Saturation, contrast, sharpness sliders with auto/manual focus control. Camera preview stays visible for real-time adjustment.*

### Image Config — Parallax & Framerate
![Config](assets/screenshot_config.png)
*Parallax strength (None/Low/Normal/High), resolution, GIF framerate, loop count, auto-upload toggle.*

### Sync — USB & Cloud
![Sync](assets/screenshot_sync.png)
*Sync to USB drive, Google Drive via rclone, or batch-convert between GIF and MP4 formats.*

### Settings — Sleep Timer, Sensitivity, WiFi
![Settings](assets/screenshot_settings.png)
*Screen timeout, encoder sensitivity, reset config, restart, WiFi setup info.*

### WiFi Captive Portal
![WiFi Portal](assets/wifi_portal_screenshot.png)
*Scan for networks, connect with password, manage saved networks. Same dark theme as the main app.*

## Features

- **Stereoscopic 3D GIFs** using the wiggle/parallax effect
- **Background processing** — capture multiple shots without waiting
- **Live camera preview** embedded in the UI (no separate window)
- **Adjustable color** — saturation, contrast, sharpness with real-time preview
- **Auto/Manual focus** — continuous autofocus or manual lens position control
- **Gallery** with animated GIF preview and auto-refresh
- **USB and Google Drive sync** with progress feedback
- **Configurable parallax** strength (None/Low/Normal/High)
- **Single-adapter WiFi** — no USB dongle needed, captive portal for setup
- **Saved networks** — auto-connects on boot, only configure once per location
- **Configurable screen timeout** and encoder sensitivity
- **Simulation mode** — run the full UI on any computer without hardware
- **PyQt5 UI** with retro-futuristic dark theme

See [docs/FEATURES.md](docs/FEATURES.md) for the complete feature list.

## Hardware

![CIRCUIT](assets/hardware.png)

| Component | Model |
|-----------|-------|
| Computer | Raspberry Pi 4B (2GB+) |
| Camera | Arducam Quad Camera Module (16MP) |
| Display | 4.3" Waveshare LCD (800x480) |
| Battery | PiSugar 3 Pro |
| Input | Adafruit I2C Rotary Encoder + NeoPixel ring |
| ADC | Adafruit ADS1115 (brightness/gain dials) |
| Case | 3D Printed |
| Cooling | 5V Fan |

## Setup

1. 3D print the case and assemble the hardware
2. Install dependencies:
   ```bash
   sudo bash INSTALL.sh
   ```
3. Set up WiFi:
   ```bash
   sudo bash wifi/install_wifi.sh
   sudo systemctl start pimslo-wifi
   ```
4. Start the application:
   ```bash
   pm2 start pimslo.sh
   ```

## Usage

### Taking Photos

- **Shutter button**: Tap the red circle on the touchscreen
- **Rotary encoder**: Full rotation (10+ steps) triggers capture
- **Encoder button**: Press to capture

A white flash confirms the capture. The photo processes in the background — you can take another shot immediately.

### Viewing Photos

Open **Gallery** to browse captured GIFs. New captures appear within seconds with a ⏳ indicator, automatically transitioning to the animated GIF when processing completes.

### WiFi Setup

PIMSLO uses a single WiFi adapter (no USB dongle needed). On boot:

1. PIMSLO tries to connect to any saved/known WiFi networks (30 seconds)
2. If no known network is found, it creates a WiFi access point:
   - **SSID**: `Pimslo`
   - **Password**: `pimslo123`
3. Connect to the `Pimslo` network from your phone or laptop
4. A captive portal opens automatically at `http://10.3.141.1/`
5. Scan for nearby networks, select yours, enter the password
6. PIMSLO connects and **remembers the network** for next time

![WiFi Portal](assets/wifi_portal_screenshot.png)

**Networks are remembered** — you only need to configure WiFi once per location. On subsequent boots, PIMSLO auto-connects to any saved network without needing the portal.

To manage or delete saved networks, connect to the AP and open the **Saved** tab in the portal.

#### First-time WiFi install (new device)

```bash
sudo bash wifi/install_wifi.sh
sudo systemctl start pimslo-wifi
```

### Simulation Mode

Run the full UI on any computer without Raspberry Pi hardware:

```bash
pip install -r requirements-sim.txt
python3 pimslo.py --simulate
```

### Manual GIF Creation

```bash
python manual-gif.py -i my_image.png
python manual-gif.py -i my_image.png -g output.gif -m output.mp4 -p 0.2 -f 6
```

## Configuration

Settings stored in `~/.config/PIMSLO/pimslo.conf`:

| Setting | Values | Default |
|---------|--------|---------|
| parralax_strength | None, Low, Normal, High | Normal |
| resolution | [1920,1080] or [1280,720] | [1920,1080] |
| format | gif, mp4 | gif |
| gif_framerate | 1-30 fps | 6 |
| vid_framerate | 1-30 fps | 15 |
| loop_count | 0-30 (0=infinite) | 0 |
| raws | true, false | true |
| auto_upload | ON, OFF | ON |
| screen_timeout | 30-300 seconds | 90 |
| encoder_sensitivity | 5-25 steps | 10 |
| focus_mode | continuous, manual | continuous |

## Testing

```bash
# Mock tests (run anywhere)
python3 -m pytest tests/ -m mock -v

# Hardware tests (Pi only)
DISPLAY=:0 python3 -m pytest tests/ -m hardware -v

# UI screen walkers
DISPLAY=:0 python3 tests/test_sim_screens.py     # 86 simulation tests
DISPLAY=:0 python3 tests/test_real_screens.py     # 71 real device tests

# WiFi end-to-end
sudo python3 tests/test_wifi_e2e.py               # 5 iterations, real adapter
```

See [docs/TEST-STRATEGY.md](docs/TEST-STRATEGY.md) for the full testing guide.

## Architecture

```
pimslo.py              Main application (PIMSLO class, capture loop, processing)
utils.py               Utility functions (config I/O, USB detection, conversions)
simulation.py          Hardware mocks for simulation mode
ui/
├── main_window.py     PyQt5 main window, signals, panel switching
├── styles.py          QSS stylesheet (dark theme, red accents)
├── widgets.py         StatusBar, SidePanel, SimPreviewWidget
└── panels/
    ├── color_panel.py       Sat/Con/Sharp/Focus controls
    ├── gallery_panel.py     File list, GIF preview, auto-refresh
    ├── sync_panel.py        USB/Cloud sync with status feedback
    ├── image_config_panel.py  Parallax/Resolution/Framerate/Loop
    └── settings_panel.py    Timeout/Sensitivity/About/WiFi
wifi/
├── wifi_manager.py    Scan, connect, save/delete, AP start/stop
├── captive_portal.py  Flask web app for network selection
├── wifi_service.py    Boot service (saved networks → AP fallback)
└── templates/portal.html  Captive portal UI
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full system design.

## Rclone Setup

PIMSLO syncs files to Google Drive via Rclone:

1. Copy config: `cp config/rclone.conf.sample config/rclone.conf`
2. Add your Google Drive credentials
3. The install script copies it to `~/.config/rclone/`

See [Rclone documentation](https://rclone.org/docs/).

## Documentation

- [docs/FEATURES.md](docs/FEATURES.md) — Complete feature list
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture
- [docs/TEST-STRATEGY.md](docs/TEST-STRATEGY.md) — Testing guide

## Contributing

Contributions welcome! Open an issue or submit a pull request.

## License

[MIT License](LICENSE)

## Acknowledgements

- [Raspberry Pi Foundation](https://www.raspberrypi.org/)
- [ArduCAM](https://www.arducam.com/)
- [Adafruit Industries](https://www.adafruit.com/)
- [FFmpeg](https://ffmpeg.org/)
- [PyQt5](https://www.riverbankcomputing.com/software/pyqt/)
- [RClone](https://rclone.org/)
- [Flask](https://flask.palletsprojects.com/)
