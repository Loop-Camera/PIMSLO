"""conftest.py — Minimal test configuration for PIMSLO tests."""
import sys
from unittest.mock import MagicMock

# Mock hardware modules that aren't available outside the Raspberry Pi
_MOCK_MODULES = [
    'RPi', 'RPi.GPIO',
    'picamera', 'picamera2',
    'guizero',
    'board', 'digitalio', 'busio',
    'gpiozero',
    'adafruit_seesaw', 'adafruit_seesaw.seesaw', 'adafruit_seesaw.neopixel',
    'adafruit_seesaw.rotaryio', 'adafruit_seesaw.digitalio',
    'adafruit_ads1x15', 'adafruit_ads1x15.ads1115', 'adafruit_ads1x15.analog_in',
]

for _mod in _MOCK_MODULES:
    sys.modules.setdefault(_mod, MagicMock())
