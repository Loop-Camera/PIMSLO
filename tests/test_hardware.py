"""Hardware integration tests - run only on Raspberry Pi with actual hardware.

Run with: DISPLAY=:0 python3 -m pytest tests/test_hardware.py -m hardware -v

These tests remove conftest's mocks and import real hardware libraries.
"""
import sys
import importlib
import pytest
import time

# Remove conftest mocks so we get real hardware modules
_REAL_MODULES = [
    'RPi', 'RPi.GPIO', 'board', 'busio',
    'adafruit_seesaw', 'adafruit_seesaw.seesaw', 'adafruit_seesaw.neopixel',
    'adafruit_seesaw.rotaryio', 'adafruit_seesaw.digitalio',
    'adafruit_ads1x15', 'adafruit_ads1x15.ads1115', 'adafruit_ads1x15.analog_in',
    'adafruit_extended_bus',
    'picamera2', 'picamera2.controls',
    'libcamera', 'libcamera.controls',
]
from unittest.mock import MagicMock
for _mod in _REAL_MODULES:
    if _mod in sys.modules and isinstance(sys.modules[_mod], MagicMock):
        del sys.modules[_mod]

pytestmark = pytest.mark.hardware


class TestI2CDevices:
    def test_rotary_encoder_detected(self):
        """Verify rotary encoder responds on I2C bus 1, address 0x36."""
        from adafruit_extended_bus import ExtendedI2C as I2C
        from adafruit_seesaw import seesaw
        i2c = I2C(1)
        ss = seesaw.Seesaw(i2c, addr=0x36)
        assert ss is not None

    def test_rotary_encoder_position_readable(self):
        """Verify encoder position can be read."""
        from adafruit_extended_bus import ExtendedI2C as I2C
        from adafruit_seesaw import seesaw, rotaryio
        i2c = I2C(1)
        ss = seesaw.Seesaw(i2c, addr=0x36)
        encoder = rotaryio.IncrementalEncoder(ss)
        pos = encoder.position
        assert isinstance(pos, int)

    def test_adc_detected(self):
        """Verify ADS1115 ADC responds and reads a voltage."""
        import board
        import busio
        import adafruit_ads1x15.ads1115 as ADS
        from adafruit_ads1x15.analog_in import AnalogIn
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            ads = ADS.ADS1115(i2c)
            chan = AnalogIn(ads, ADS.P0)
            voltage = chan.voltage
            assert 0.0 <= voltage <= 3.3
        except (ValueError, OSError) as e:
            pytest.skip(f"ADC not available: {e}")

    def test_adc_both_channels(self):
        """Verify both ADC channels read valid voltages."""
        import board
        import busio
        import adafruit_ads1x15.ads1115 as ADS
        from adafruit_ads1x15.analog_in import AnalogIn
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            ads = ADS.ADS1115(i2c)
            chan0 = AnalogIn(ads, ADS.P0)
            chan1 = AnalogIn(ads, ADS.P1)
            assert 0.0 <= chan0.voltage <= 3.3
            assert 0.0 <= chan1.voltage <= 3.3
        except (ValueError, OSError) as e:
            pytest.skip(f"ADC not available: {e}")


class TestGPIO:
    def test_gpio_17_readable(self):
        """Verify GPIO 17 (photo/video switch) can be read."""
        import RPi.GPIO as GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
        value = GPIO.input(17)
        assert value in (0, 1, True, False)
        GPIO.cleanup()


class TestNeoPixel:
    def test_neopixel_controllable(self):
        """Verify NeoPixel LEDs can be set and cleared."""
        from adafruit_extended_bus import ExtendedI2C as I2C
        from adafruit_seesaw import seesaw, neopixel
        i2c = I2C(1)
        ss = seesaw.Seesaw(i2c, addr=0x36)
        pixel = neopixel.NeoPixel(ss, 6, 1)
        pixel.fill((0, 255, 0))
        pixel.brightness = 0.1
        time.sleep(0.3)
        pixel.fill((0, 0, 0))
        pixel.brightness = 0


class TestCamera:
    def test_camera_capture(self):
        """Verify camera can capture a still image."""
        from picamera2 import Picamera2
        try:
            cam = Picamera2()
        except RuntimeError as e:
            pytest.skip(f"Camera not available (busy or not connected): {e}")
        config = cam.create_still_configuration(
            main={"size": (640, 480), "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()
        time.sleep(1)
        image = cam.capture_image()
        cam.stop()
        cam.close()
        assert image is not None
        assert image.size[0] > 0
        assert image.size[1] > 0

    def test_camera_full_resolution(self):
        """Verify camera captures at full quad resolution."""
        from picamera2 import Picamera2
        import libcamera
        try:
            cam = Picamera2()
        except RuntimeError as e:
            pytest.skip(f"Camera not available (busy or not connected): {e}")
        still_config = cam.create_still_configuration(
            main={"size": (4656, 3496), "format": "RGB888"},
            queue=False
        )
        still_config["transform"] = libcamera.Transform(hflip=1, vflip=1)
        preview_config = cam.create_preview_configuration()
        cam.configure(preview_config)
        cam.start()
        time.sleep(2)
        image = cam.switch_mode_and_capture_image(still_config)
        cam.stop()
        cam.close()
        assert image.size == (4656, 3496)


class TestBattery:
    def test_battery_socket(self):
        """Verify PiSugar battery daemon is accessible."""
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        try:
            sock.connect(('127.0.0.1', 8423))
            sock.send(b'get battery\n')
            response = sock.recv(1024).decode()
            assert 'battery' in response.lower()
        finally:
            sock.close()
