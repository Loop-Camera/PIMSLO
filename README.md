# PIMSLO (Pi Powered Nimslo)

PIMSLO is a stereoscopic camera device that uses 4 camera lenses to create captivating 3D-looking GIFs and videos. It is designed to emulate the functionality of a Nimslo 3D camera, but powered by a Raspberry Pi and a quad camera setup.

![PIMSLO](assets/pimslo.jpeg)

## Example Images

![birds](assets/birds_are_not_real.gif)
![ball_out](assets/ball_out.gif)

## Features

- Capture 3D-looking GIFs and videos using the Wiggle Effect
- Intuitive user interface with physical controls like switches and a rotary encoder
- Adjustable camera settings including brightness, analog gain, saturation, contrast, and sharpness
- Auto-focus functionality
- Built-in gallery for viewing and managing captured media
- USB and cloud sync options for transferring files
- Customizable image settings like parallax strength, resolution, loop count, and framerate
- Wireless access point for configuration and file transfer
- QR code sharing for Google Drive uploads
- Simulation mode for UI development without hardware

See [docs/FEATURES.md](docs/FEATURES.md) for the complete feature list.

## Hardware

![CIRCUIT](assets/hardware.png)
- Raspberry Pi 4B (2GB minimum)
- Arducam Quad Camera Module (16MP)
- Arducam Flex Cable Kit (x2)
- 3D Printed Case
- Rotary Encoder Handle
- PiSugar 3 Pro
- 4.3" Waveshare LCD Screen
- Threaded Tripod Mount Screws (x2)
- 5V Fan
- Adafruit I2C Rotary Encoder
- 3D Printed Rotary Encoder Handle
- Adafruit ADC1115 16-bit ADC

## Setup

1. 3D print the case and assemble the hardware components
2. Install the required software dependencies by running:
   ```bash
   sudo bash INSTALL.sh
   ```

## Usage

### Running the Application

Use PM2 to run the PIMSLO application:
```bash
pm2 start pimslo.sh
```

Alternatively, you can run the application manually:
```bash
DISPLAY=:0 python3 /home/pi/PIMSLO/pimslo.py
```

### Simulation Mode

Run the full PIMSLO GUI on any computer without Raspberry Pi hardware:

```bash
# Install simulation dependencies (non-Pi machines only)
pip install -r requirements-sim.txt

# Launch simulation
python3 pimslo.py --simulate
```

All hardware (camera, GPIO, I2C, ADC, NeoPixel) is mocked. Pressing the shutter generates a colored test pattern image and runs the full GIF processing pipeline. File paths are redirected to your OS temp directory.

### Testing

```bash
# Mock tests (run anywhere, no hardware needed)
python3 -m pytest tests/ -m mock -v

# Hardware tests (Raspberry Pi only)
DISPLAY=:0 python3 -m pytest tests/ -m hardware -v

# All tests
DISPLAY=:0 python3 -m pytest tests/ -v
```

See [docs/TEST-STRATEGY.md](docs/TEST-STRATEGY.md) for the full testing guide.

### Web Interface

Access the web interface at `http://{HOSTNAME}.local`
- Username: admin
- Password: pimslo

### Wireless Access Point

Connect to the PIMSLO wireless access point:
- SSID: Pimslo
- Passphrase: pimslo123

You should be able to reach the device at `10.0.1.2` on Windows or `10.0.0.2` on Linux/OSX. Or `{HOSTNAME}.local` on all platforms if connected via USB-C OTG into the Raspberry Pi

### Manually Creating GIFs/MP4s

```bash
python manual-gif.py -i my_image.png
python manual-gif.py -i my_image.png -g output.gif -m output.mp4 -p 0.2 -f 6
```

## Configuration

PIMSLO settings are stored in `~/.config/PIMSLO/pimslo.conf`:

| Setting | Values | Default |
|---------|--------|---------|
| parralax_strength | None, Low, Normal, High | Normal |
| resolution | [1920,1080] or [1280,720] | [1920,1080] |
| format | gif, mp4 | gif |
| vid_framerate | 1-30 | 15 |
| gif_framerate | 1-30 | 6 |
| loop_count | 0-30 (0=infinite) | 0 |
| photo_number | 1-1000000 | 1 |
| raws | true, false | true |
| auto_upload | ON, OFF | ON |

## Rclone Setup

PIMSLO uses Rclone to sync files to Google Drive:

1. Copy the sample config:
   ```bash
   cp config/rclone.conf.sample config/rclone.conf
   ```

2. Add your Google Drive credentials to `config/rclone.conf`

3. The install script copies the config to `~/.config/rclone/`

For details, see the [Rclone documentation](https://rclone.org/docs/).

## Documentation

- [docs/FEATURES.md](docs/FEATURES.md) - Complete feature list
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - System architecture and design
- [docs/TEST-STRATEGY.md](docs/TEST-STRATEGY.md) - Testing approach and guide

## Contributing

Contributions to the PIMSLO project are welcome! If you encounter any issues or have suggestions for improvements, please open an issue or submit a pull request on the GitHub repository.

## License

This project is licensed under the [MIT License](LICENSE).

## Acknowledgements

PIMSLO was inspired by the Nimslo 3D camera and builds upon the work of many open-source projects. Special thanks to:

- [Jer]
- [Raspberry Pi Foundation](https://www.raspberrypi.org/)
- [ArduCAM](https://www.arducam.com/)
- [Adafruit Industries](https://www.adafruit.com/)
- [FFmpeg](https://ffmpeg.org/)
- [GuiZero](https://lawsie.github.io/guizero/)
- [RClone](https://rclone.org/)
