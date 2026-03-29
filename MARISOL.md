# MARISOL.md — Pipeline Context for PIMSLO

## Pipeline History
- 2026-03-28 — Implemented comprehensive rewrite of `manual-gif.py` with modern features including custom `GIFConversionError` exception class, validation functions (`validate_ffmpeg_available`, `validate_input_file`, `validate_directory`), and utility functions for FFmpeg retry logic and path building.
- 2026-03-28 — Test suite now passes **116 tests** with only **1 expected failure** (`test_battery_socket` fails when PiSugar daemon is not running).
- 2026-03-18 — Initial project setup with PyQt5 GUI, quad camera support, and simulation mode for non-Pi development.

- *2026-03-28* — Implement: Perfect! Let me summarize what was accomplished:

## Summary

### What was implemented

Integrated t

## Current Status
- **Test Count**: 116 passing, 1 expected failure
- **Framework**: Python 3 with PyQt5, guizero (legacy), and pytest
- **Hardware Target**: Raspberry Pi 4B with Arducam Quad Camera Module
- **Simulation Mode**: Fully functional on non-Pi machines with mocked hardware


## Quick Reference
- Mock tests: `python3 -m pytest tests/ -m mock -v`
- Hardware tests: `DISPLAY=:0 python3 -m pytest tests/ -m hardware -v`
- UI simulation walkthrough: `DISPLAY=:0 python3 tests/test_sim_screens.py`
- UI real device walkthrough: `DISPLAY=:0 python3 tests/test_real_screens.py`
- Start app: `pm2 start pimslo.sh`
- Simulation: `python3 pimslo.py --simulate`


## Dependencies (from requirements.txt)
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


## Documentation Files
- `docs/FEATURES.md` - Complete feature list (7 sections: Camera, Processing, Controls, Hardware, UI, Management, Cloud)
- `docs/ARCHITECTURE.md` - System architecture and class structure
- `docs/TEST-STRATEGY.md` - Testing guide with mock/hardware test categories
- `camera-variables.md` - Camera control parameters from libcamera
- `CLAUDE.md` - Claude Code working environment guidelines
- `MARISOL.md` - This file, pipeline context and history


## Common Test Patterns
- `@pytest.mark.mock` - Tests that mock all hardware dependencies
- `@pytest.mark.hardware` - Tests requiring actual Raspberry Pi hardware
- Screen walkers (test_sim_screens.py, test_real_screens.py) - Visual UI verification via screenshots
- Integration tests (test_gallery_refresh.py, test_encoder_gallery.py) - Feature-specific walkthroughs


## Known Limitations
- `test_battery_socket` expects PiSugar daemon running on port 8423
- Hardware tests skip gracefully when devices unavailable
- Sim mode redirects file paths to `$TMPDIR/pimslo_sim/`

