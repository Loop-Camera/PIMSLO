# PIMSLO System Architecture

## Overview

PIMSLO is a modular Python application that controls a stereoscopic camera device built on a Raspberry Pi 4B. It uses PyQt5 for the GUI with an embedded camera preview (QGlPicamera2), picamera2 for camera control, and various Adafruit I2C peripherals for hardware input. The codebase is organized into: `pimslo.py` (main class, ~1100 lines), `utils.py` (utility functions), `ui/` (PyQt5 GUI), `wifi/` (network management), and `simulation.py` (hardware mocks).

## Entry Point

```
pimslo.sh (PM2 managed)
  -> DISPLAY=:0 python3 pimslo.py
    -> Module-level imports and config loading
    -> __main__ block: kills lingering processes, creates PIMSLO instance, calls run()
```

In simulation mode: `python pimslo.py --simulate` installs hardware mocks before imports.

## Module-Level Code

| Lines | Purpose |
|-------|---------|
| 1-32 | Imports (simulation detection, hardware libs, stdlib) |
| 34-36 | Global `BATTERY` variable, `interrupt_lock` (threading.Lock) |
| 37-50 | Config file path, simulation config override |
| 52-120 | Utility functions (read_file, save_file, get_hostname, etc.) |
| 100-110 | `default_config` loaded from file (or hardcoded in simulation) |

## Thread Model

The application runs 5 daemon threads plus the main GUI thread:

```
Main Thread (GUI event loop via app.display())
  |
  +-- battery_thread      -> update_battery_text()   [polls PiSugar every 5s]
  +-- preview_thread      -> pic_preview()           [camera preview + capture loop]
  +-- gpio_thread         -> gpio_switch()           [monitors GPIO 17 every 1.25s]
  +-- wifi_thread         -> wifi_check()            [checks WiFi/internet every 45s]
  +-- device_retry_thread -> retry_i2c_devices()     [retries failed I2C init every 10s]
```

### Thread Safety

- `interrupt_lock` (threading.Lock) guards access to `self.interrupt` and other shared state
- Pattern: `with interrupt_lock: self.interrupt = True`
- GUI updates from threads must use `self.app.after(0, callback)` for thread-safe execution
- The `self.interrupt` flag pauses background threads when menus/panels are open

## Class Structure: PIMSLO(threading.Thread)

### Initialization (__init__)
1. Sleep 4 seconds (hardware warm-up, skipped in simulation)
2. Load and validate config from `pimslo.conf`
3. Set instance variables (recording state, file paths, hardware flags)
4. Call `setup_gpio()` to initialize I2C, rotary encoder, NeoPixel
5. Run cleanup if `raws=false`
6. Create guizero App (1280x960, fullscreen)
7. Initialize ADC (ADS1115) for analog controls
8. Set up GPIO pin 17 for photo/video switch

### run()
1. `initialize_main_menu()` - creates all GUI elements
2. Starts 4 daemon threads (battery, preview, gpio, wifi)
3. Calls `app.display()` which enters the tkinter event loop

### Capture Pipeline (Photo)
```
pic_preview() loop
  -> rotary_encoder_full_revolution() returns True
  -> capture_wrapper() -> picam2.switch_mode_and_capture_image()
  -> process_picture(image_buffer)
     -> crop_picture() [multiprocess Pool(4)]
     -> create_gif() [FFmpeg concat]
     -> Show GIF preview
     -> [If WiFi] Show MP4+Upload button
        -> mp4_upload_process() -> _mp4_upload_worker()
           -> Create MP4
           -> Upload GIF + MP4 via rclone
           -> Generate shareable link
           -> show_qr_code()
     -> [If auto_upload=ON] upload_to_google_drive()
     -> cleanup()
```

### Video Pipeline
```
process_video()
  -> record_video() [libcamera-vid subprocess]
  -> Encoder rotation stops recording
  -> crop_video() [FFmpeg 4-way crop]
  -> extract_frames() [FFmpeg frame extraction]
  -> reorder_and_combine_frames() [interleaved assembly]
```

## Hardware Abstraction

Each hardware component has a `has_*` flag set during `setup_gpio()`:

| Flag | Component | Fallback |
|------|-----------|----------|
| `has_rotary_encoder` | Seesaw rotary at 0x36 | Shutter button only |
| `has_neopixel` | NeoPixel on seesaw pin 6 | No LED feedback |
| `has_adc` | ADS1115 on default I2C | Buttons show "ADC N/A" |

The `retry_i2c_devices()` thread periodically retries failed initializations, enabling hot-plug support.

## GUI Architecture

```
App (1280x960, fullscreen, black)
+-- top_spacer (20px)
+-- top_menu (grid) [Photo|Video|AnalogGain|Brightness|WiFi|Battery]
+-- preview_area (grid) [camera preview / gallery / processing overlays]
+-- right_spacer (20px)
+-- side_buttons (grid) [Shutter|Color|Gallery|Sync|ImageConfig|Settings]
```

Panels (Color, Gallery, Sync, ImageConfig, Settings) are overlaid by hiding main buttons and showing panel-specific widgets in `side_buttons` and `preview_area`. Each panel has a close button that restores the main layout.

## File System Layout

```
/home/pi/
+-- PIMSLO/                          # Application directory
|   +-- pimslo.py                   # Main application
|   +-- simulation.py               # Hardware mocks for simulation mode
|   +-- manual-gif.py               # Standalone GIF processor
|   +-- tests/                      # Test suite
|   +-- docs/                       # Documentation
|   +-- assets/imgs/                # Button images (red-0..red-100.png)
|   +-- config/                     # Config templates
+-- Pictures/
|   +-- raw/{filename}/             # Cropped quadrant images
|   +-- originals/{filename}/       # Preserved original captures
+-- Videos/
|   +-- raw/{filename}/             # Raw video segments
|   +-- final/                      # Output GIFs and MP4s
+-- .config/PIMSLO/
|   +-- pimslo.conf                # Active configuration
|   +-- default-pimslo.conf        # Factory defaults
+-- drive/Garage_Videos/PIMSLO/    # Rclone mount point
```

In simulation mode, all paths redirect to `$TMPDIR/pimslo_sim/`.

## Configuration System

1. On startup, `read_file()` loads `pimslo.conf`
2. Missing keys are filled from `default-pimslo.conf`
3. Each value is validated against allowed ranges/options
4. Invalid values fall back to defaults
5. Config is saved after validation
6. Photo number is cross-checked against existing files in `Pictures/raw/`

Note: The codebase has both a module-level `config` global and `self.config` instance variable. Some methods reference the global, others use the instance. Both should be kept in sync.
