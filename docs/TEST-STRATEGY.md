# PIMSLO Test Strategy

## Test Categories

### Mock Tests (`-m mock`)

Tests that mock all hardware dependencies. Run on any machine with Python 3.

```bash
python3 -m pytest tests/ -m mock -v
```

| File | Tests | What it covers |
|------|-------|----------------|
| `test_manual_gif.py` | 25 | manual-gif.py: validation, parallax math, FFmpeg commands, full pipeline |
| `test_pimslo_utils.py` | 38 | Utility functions: read/save file, hostname, number extraction, USB detection, brightness/exposure conversion, battery parsing, image cropping, photo numbering |
| `test_pimslo_config.py` | 41 | Config validation: all 9 parameters with valid/invalid/edge cases |

**Total: 104 mock tests**

### Hardware Tests (`-m hardware`)

Tests that require actual Raspberry Pi hardware. Skip gracefully when hardware is unavailable.

```bash
DISPLAY=:0 python3 -m pytest tests/ -m hardware -v
```

| File | Tests | What it covers |
|------|-------|----------------|
| `test_hardware.py` | 9 | I2C devices (rotary encoder, ADC), GPIO, NeoPixel, camera capture, battery socket |
| `test_capture_pipeline.py` | 4 | Full capture-to-GIF pipeline, parallax crop verification |

**Total: 13 hardware tests**

### Run Everything

```bash
DISPLAY=:0 python3 -m pytest tests/ -v
```

## Mocking Strategy

### conftest.py

The `tests/conftest.py` file pre-populates `sys.modules` with `MagicMock` objects for all hardware-specific modules before any test imports. This allows `pimslo.py` to be imported without crashing on non-Pi machines.

Mocked modules: RPi.GPIO, picamera2, guizero, board, busio, adafruit_seesaw, adafruit_ads1x15, libcamera, rainbowio, psutil, qrcode.

### Importing pimslo.py in Tests

Since `pimslo.py` has module-level side effects (config file reads, `os.popen` calls), tests use `importlib.util.spec_from_file_location` with `os.popen` patched:

```python
spec = importlib.util.spec_from_file_location("pimslo", "/path/to/pimslo.py")
pimslo = importlib.util.module_from_spec(spec)
with patch('os.popen', return_value=MagicMock(read=MagicMock(return_value=''))):
    spec.loader.exec_module(pimslo)
```

### Hardware Tests: Real Imports

Hardware test files remove conftest's mocks at the top of the file so real hardware libraries are used:

```python
from unittest.mock import MagicMock
for _mod in _REAL_MODULES:
    if _mod in sys.modules and isinstance(sys.modules[_mod], MagicMock):
        del sys.modules[_mod]
```

Tests skip gracefully when hardware is busy or unavailable using `pytest.skip()`.

## Simulation Mode Testing

To test the simulation mode itself:

```bash
# On any machine with guizero installed:
pip install -r requirements-sim.txt
python pimslo.py --simulate

# The GUI should launch, all buttons should be clickable,
# and pressing shutter should generate a test GIF.
```

## UI Screen Walkers

Automated scripts that programmatically click through every screen and take screenshots for visual inspection. Run these after ANY display/UI changes.

### Simulation Screen Walker

```bash
pm2 stop pimslo
DISPLAY=:0 python3 tests/test_sim_screens.py
# Screenshots saved to /tmp/pimslo_sim_screenshots/
```

Walks through: Main Menu, Color Settings, Gallery, Sync, Image Config (Parallax, Resolution, Framerate, Loop), Settings, and back to Main Menu. Verifies no ghost artifacts, proper widget cleanup, and correct layout.

### Real Device Screen Walker

```bash
pm2 stop pimslo
DISPLAY=:0 python3 tests/test_real_screens.py
# Screenshots saved to /tmp/pimslo_real_screenshots/
pm2 start pimslo.sh
```

Same flow as the simulation walker but with real hardware (camera preview, GPIO, etc.). Verifies the actual device UI renders correctly.

## Adding New Tests

1. **Mock tests**: Add to existing files or create new `tests/test_*.py` files. Mark with `@pytest.mark.mock`.
2. **Hardware tests**: Add to `test_hardware.py` or `test_capture_pipeline.py`. Mark with `@pytest.mark.hardware`. Use `pytest.skip()` when hardware is unavailable.
3. **Config file fixtures**: Use the `temp_config_dir` fixture from conftest for tests that need config files.
4. **Directory fixtures**: Use the `temp_picture_dirs` fixture for tests that create files.
