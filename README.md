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

## Rclone Setup

PIMSLO uses Rclone to sync files to a remote storage service like Google Drive. To set up Rclone:

1. Create a copy of the `rclone.conf.sample` file in the `config` directory and rename it to `rclone.conf`:
   ```bash
   cp config/rclone.conf.sample config/rclone.conf
   ```

2. Open the `rclone.conf` file and add your remote storage configuration. For example, to set up Google Drive:
   ```
   [PIMSLO]
   type = drive
   client_id = your_client_id
   client_secret = your_client_secret
   scope = drive
   token = {"access_token":"your_access_token","token_type":"Bearer","refresh_token":"your_refresh_token","expiry":"2023-06-10T12:34:56.789012345Z"}
   ```

   Replace `your_client_id`, `your_client_secret`, and the token values with your actual Google Drive API credentials.

3. Save the `rclone.conf` file.

4. The install script will copy the `rclone.conf` file to the appropriate location (`/home/pi/.config/rclone/`) during the setup process.

Note: Make sure to keep your `rclone.conf` file secure and do not share it publicly, as it contains sensitive information for accessing your remote storage.

For more information on configuring Rclone, refer to the [official Rclone documentation](https://rclone.org/docs/).

## Setup

1. 3D print the case and assemble the hardware components
2. Install the required software dependencies by running:
   ```bash
   sudo bash .INSTALL.sh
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

To manually create GIFs or MP4s from an image:
```bash
python manual-gif.py -i my_image.png
python manual-gif.py -g my_output.gif -m my_output.mp4
```

To create an MP4 from a GIF:
```bash
ffmpeg -hide_banner -loglevel error -stream_loop 9 -i {INPUT}.gif -c:v libx264 -crf 18 -pix_fmt yuv420p {OUTPUT}.mp4
```

### API Usage

For programmatic use, import `manual-gif.py` and use the main API:

```python
from manual_gif import create_stereoscopic_gif, GIFConversionError

try:
    result = create_stereoscopic_gif(
        input_image='capture.png',
        output_gif='output.gif',
        output_mp4='output.mp4',
        parallax_strength=0.2,
        gif_framerate=4,
        gif_loop_count=8
    )
    print(f"GIF: {result['gif_path']}")
    print(f"MP4: {result['mp4_path']}")
except GIFConversionError as e:
    print(f"Error: {e}")
```

Available parameters:
- `input_image`: Path to input PNG/JPEG (required)
- `output_gif`: Output GIF path (default: input_stereo.gif)
- `output_mp4`: Optional MP4 output path
- `output_dir`: Directory for intermediate cropped images
- `parallax_strength`: Depth effect 0.0–1.0 (default: 0.2)
- `gif_framerate`: Frames per second 1–30 (default: 4)
- `gif_loop_count`: Loop iterations, -1 for infinite (default: 8)
- `mp4_loop_count`: MP4 loop iterations (default: 9)

The function returns a dict with `gif_path`, `mp4_path`, `images_dir`, and `cropped_images`.

Custom exceptions:
- `GIFConversionError`: Raised for all conversion failures with descriptive messages

Validation functions:
- `validate_ffmpeg_available()`: Check FFmpeg is installed
- `validate_input_file(path)`: Verify file exists and is readable
- `validate_directory(path)`: Verify directory exists and is writable

## Configuration

PIMSLO settings can be configured via the `pimslo.conf` file located at `~/.config/PIMSLO/pimslo.conf`. Available settings include:

- `parralax_strength`: Parallax effect strength (None, Low, Normal, High)
- `resolution`: Image resolution ([1920, 1080] or [1280, 720])
- `format`: Output format (gif or mp4)
- `vid_framerate`: Video framerate (1-30)
- `gif_framerate`: GIF framerate (1-30)
- `loop_count`: Number of loops for GIFs (1-30)
- `photo_number`: Starting photo number (1-1000000)
- `raws`: Keep raw image files (true or false)
- `auto_upload`: Enable auto-upload to Google Drive (ON or OFF)
- `drive_location`: Google Drive folder location to Upload Pictures to

## Contributing

Contributions to the PIMSLO project are welcome! If you encounter any issues or have suggestions for improvements, please open an issue or submit a pull request on the GitHub repository.

## License

This project is licensed under the [MIT License](LICENSE).

## Acknowledgements

PIMSLO was inspired by the Nimslo 3D camera and builds upon the work of many open-source projects. Special thanks to the following individuals and communities:

- [Jer]
- [Raspberry Pi Foundation](https://www.raspberrypi.org/)
- [ArduCAM](https://www.arducam.com/)
- [Adafruit Industries](https://www.adafruit.com/)
- [FFmpeg](https://ffmpeg.org/)
- [GuiZero](https://lawsie.github.io/guizero/)
- [RClone](https://rclone.org/)