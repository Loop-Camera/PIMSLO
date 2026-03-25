"""conftest.py - Test configuration for PIMSLO tests."""
import sys
import os
import json
import pytest
import tempfile
import shutil
from unittest.mock import MagicMock

# Mock hardware modules that aren't available outside the Raspberry Pi
_MOCK_MODULES = [
    'RPi', 'RPi.GPIO',
    'picamera', 'picamera2', 'picamera2.controls',
    'guizero', 'guizero.app', 'guizero.widgets',  # Legacy
    'PyQt5', 'PyQt5.QtWidgets', 'PyQt5.QtCore', 'PyQt5.QtGui',
    'board', 'digitalio', 'busio',
    'gpiozero',
    'adafruit_seesaw', 'adafruit_seesaw.seesaw', 'adafruit_seesaw.neopixel',
    'adafruit_seesaw.rotaryio', 'adafruit_seesaw.digitalio',
    'adafruit_ads1x15', 'adafruit_ads1x15.ads1115', 'adafruit_ads1x15.analog_in',
    'adafruit_extended_bus',
    'rainbowio',
    'libcamera', 'libcamera.controls',
    'psutil',
    'qrcode', 'qrcode.constants',
]

for _mod in _MOCK_MODULES:
    sys.modules.setdefault(_mod, MagicMock())

# Set realistic GPIO constants
_mock_gpio = sys.modules['RPi.GPIO']
_mock_gpio.BCM = 11
_mock_gpio.BOARD = 10
_mock_gpio.IN = 1
_mock_gpio.OUT = 0
_mock_gpio.PUD_DOWN = 21
_mock_gpio.PUD_UP = 22
_mock_gpio.input.return_value = False  # Photo mode by default

# Set board SCL/SDA
_mock_board = sys.modules['board']
_mock_board.SCL = 3
_mock_board.SDA = 2

# Set ADS constants
_mock_ads = sys.modules['adafruit_ads1x15.ads1115']
_mock_ads.P0 = 0
_mock_ads.P1 = 1


@pytest.fixture
def temp_config_dir():
    """Create a temporary config directory with default pimslo.conf."""
    tmpdir = tempfile.mkdtemp()
    config_dir = os.path.join(tmpdir, '.config', 'PIMSLO')
    os.makedirs(config_dir)
    default_config = {
        "gif_framerate": 6, "loop_count": 0,
        "resolution": [1920, 1080], "vid_framerate": 15,
        "format": "gif", "parralax_strength": "Normal",
        "photo_number": 1, "raws": True, "auto_upload": "ON"
    }
    config_path = os.path.join(config_dir, 'pimslo.conf')
    with open(config_path, 'w') as f:
        json.dump(default_config, f)
    default_path = os.path.join(config_dir, 'default-pimslo.conf')
    with open(default_path, 'w') as f:
        json.dump(default_config, f)
    yield tmpdir, config_path, default_config
    shutil.rmtree(tmpdir)


@pytest.fixture
def temp_picture_dirs():
    """Create temporary picture/video directory structure."""
    tmpdir = tempfile.mkdtemp()
    dirs = {
        'raw': os.path.join(tmpdir, 'Pictures', 'raw'),
        'originals': os.path.join(tmpdir, 'Pictures', 'originals'),
        'final': os.path.join(tmpdir, 'Videos', 'final'),
        'video_raw': os.path.join(tmpdir, 'Videos', 'raw'),
    }
    for d in dirs.values():
        os.makedirs(d)
    yield tmpdir, dirs
    shutil.rmtree(tmpdir)
