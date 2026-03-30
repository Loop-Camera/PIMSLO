"""simulation.py - Mock hardware for running PIMSLO GUI without Raspberry Pi.

Provides drop-in replacements for all hardware-specific modules so the full
GUI can run on any computer with Python 3 + guizero + Pillow + qrcode.

Usage:
    python pimslo.py --simulate
    # or
    PIMSLO_SIMULATE=true python pimslo.py
"""
import sys
import os
import types
import math
from unittest.mock import MagicMock


# --- GPIO Mock ---

class MockGPIO:
    BCM = 11
    BOARD = 10
    OUT = 0
    IN = 1
    HIGH = 1
    LOW = 0
    PUD_UP = 22
    PUD_DOWN = 21
    RISING = 31
    FALLING = 32
    BOTH = 33

    _pin_states = {}

    @classmethod
    def setmode(cls, mode):
        pass

    @classmethod
    def setup(cls, pin, mode, pull_up_down=None):
        cls._pin_states[pin] = 0

    @classmethod
    def input(cls, pin):
        return cls._pin_states.get(pin, 0)

    @classmethod
    def output(cls, pin, value):
        cls._pin_states[pin] = value

    @classmethod
    def cleanup(cls):
        cls._pin_states.clear()

    @classmethod
    def setwarnings(cls, flag):
        pass


# --- Camera Mocks ---

class MockPicamera2:
    def __init__(self):
        self.camera_controls = {'AfMode': True}

    def create_preview_configuration(self, **kwargs):
        return {"transform": None}

    def create_still_configuration(self, **kwargs):
        return {"transform": None}

    def configure(self, config):
        pass

    def start_preview(self, *args, **kwargs):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def close(self):
        pass

    def autofocus_cycle(self):
        return True

    def switch_mode_and_capture_image(self, config):
        return generate_test_image()

    def set_controls(self, ctrls):
        pass

    def capture_image(self):
        return generate_test_image()


class MockPreview:
    QTGL = 0
    QT = 1
    NULL = 2


class MockControls:
    def __init__(self, camera=None):
        pass

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)


class MockTransform:
    def __init__(self, hflip=0, vflip=0):
        self.hflip = hflip
        self.vflip = vflip


# --- Seesaw / Rotary Encoder Mocks ---

class MockSeesaw:
    INPUT_PULLUP = 2

    def __init__(self, i2c=None, addr=None):
        pass

    def pin_mode(self, pin, mode):
        pass


class MockDigitalIO:
    def __init__(self, seesaw=None, pin=None):
        self._value = True  # Not pressed

    @property
    def value(self):
        return self._value


class MockIncrementalEncoder:
    def __init__(self, seesaw=None):
        self._position = 0

    @property
    def position(self):
        return self._position

    @position.setter
    def position(self, val):
        self._position = val


class MockNeoPixel:
    def __init__(self, seesaw=None, pin=None, n=1):
        self._pixels = [(0, 0, 0)] * n
        self.brightness = 0

    def fill(self, color):
        self._pixels = [color] * len(self._pixels)

    def __setitem__(self, idx, color):
        self._pixels[idx] = color

    def __getitem__(self, idx):
        return self._pixels[idx]

    def show(self):
        pass


# --- I2C / ADC Mocks ---

class MockI2C:
    def __init__(self, *args, **kwargs):
        pass

    def try_lock(self):
        return True

    def unlock(self):
        pass


class MockADS1115:
    def __init__(self, i2c=None):
        pass


class MockAnalogIn:
    def __init__(self, ads=None, pin=None):
        self._voltage = 1.5

    @property
    def voltage(self):
        return self._voltage

    @property
    def value(self):
        return int((self._voltage / 3.3) * 65535)


class MockBoard:
    SCL = 3
    SDA = 2


# --- Utility Mocks ---

def colorwheel(pos):
    """Generate RGB color from position 0-255."""
    pos = pos % 256
    if pos < 85:
        return (int(255 - pos * 3), int(pos * 3), 0)
    elif pos < 170:
        pos -= 85
        return (0, int(255 - pos * 3), int(pos * 3))
    else:
        pos -= 170
        return (int(pos * 3), 0, int(255 - pos * 3))


# --- libcamera controls mock ---

class MockAfModeEnum:
    Manual = 0
    Auto = 1
    Continuous = 2


class MockAfSpeedEnum:
    Normal = 0
    Fast = 1


class MockLibcameraControls:
    AfModeEnum = MockAfModeEnum
    AfSpeedEnum = MockAfSpeedEnum


# --- Test Image Generator ---

def generate_sample_gallery(video_final_dir, count=10, quality=90):
    """Generate sample GIF and PNG files for the simulation gallery.

    Creates small animated GIFs and preview PNGs so Gallery, Sync, and
    preview screens have content to display.

    Args:
        video_final_dir: Directory path where sample files will be saved
        count: Number of sample files to generate (default 10)
        quality: JPEG quality for PNG previews (1-100, default 90)

    Returns:
        list: Paths to all generated files
    """
    from PIL import Image, ImageDraw, ImageFilter
    import struct
    os.makedirs(video_final_dir, exist_ok=True)

    # More diverse color schemes for variety
    color_schemes = [
        [(200, 60, 60), (60, 200, 60), (100, 100, 200)],
        [(60, 60, 200), (200, 200, 60), (200, 60, 200)],
        [(200, 60, 200), (60, 200, 200), (200, 200, 200)],
        [(100, 180, 100), (180, 100, 180), (180, 180, 100)],
        [(220, 140, 40), (40, 140, 220), (140, 220, 40)],
        [(120, 80, 160), (160, 120, 80), (80, 160, 120)],
        [(200, 150, 100), (150, 100, 200), (100, 200, 150)],
        [(100, 200, 180), (180, 100, 200), (200, 180, 100)],
        [(60, 120, 180), (180, 180, 60), (120, 60, 180)],
        [(180, 60, 120), (120, 180, 60), (60, 180, 120)],
        [(220, 100, 80), (80, 220, 100), (100, 80, 220)],
        [(100, 220, 180), (180, 100, 220), (220, 180, 100)],
    ]

    generated_files = []
    for i in range(min(count, len(color_schemes))):
        name = f"PIMSLO{i + 1:06d}"
        gif_path = os.path.join(video_final_dir, f"{name}.gif")
        png_path = os.path.join(video_final_dir, f"{name}.png")

        # Skip if already exists
        if os.path.exists(gif_path) and os.path.getsize(gif_path) > 0:
            continue

        colors = color_schemes[i]
        width, height = 480, 360

        # Create frames for animated GIF with parallax-like effect
        frames = []
        for offset in [-15, -5, 5, 15, 5, -5, -15, -5, 5]:
            frame = Image.new('RGB', (width, height), colors[0])
            draw = ImageDraw.Draw(frame)

            # Draw background gradient effect
            for y in range(height):
                grad_color = tuple(
                    max(0, min(255, colors[0][j] + int((y / height) * offset)))
                    for j in range(3)
                )
                draw.line((0, y, width, y), fill=grad_color)

            # Draw some shapes for visual interest
            center_x = width // 2 + offset
            center_y = height // 2
            draw.ellipse([center_x - 100, center_y - 60, center_x + 100, center_y + 60],
                        fill=colors[1])
            draw.rectangle([center_x - 40, center_y - 40, center_x + 40, center_y + 40],
                          fill=colors[2])

            # Add labels
            try:
                draw.text((width // 2 - 60, height // 2 + 70),
                         f"Sample {i + 1}", fill=(255, 255, 255))
                draw.text((width // 2 - 40, height // 2 + 100),
                         "SIMULATION", fill=(200, 200, 200))
            except Exception:
                pass

            # Apply subtle blur for depth effect
            if i % 2 == 0:
                frame = frame.filter(ImageFilter.GaussianBlur(radius=0.3))

            frames.append(frame)

        # Save as animated GIF
        frames[0].save(
            gif_path,
            save_all=True,
            append_images=frames[1:],
            duration=200,
            loop=0
        )

        # Save first frame as PNG preview
        frames[0].save(png_path, quality=quality)

        generated_files.extend([gif_path, png_path])

    print(f"[SIMULATION] Generated {len(generated_files) // 2} sample gallery files "
          f"in {video_final_dir}")

    return generated_files


def generate_test_image():
    """Generate a 4656x3496 test image simulating quad camera capture."""
    from PIL import Image, ImageDraw

    width, height = 4656, 3496
    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)

    colors = [(180, 60, 60), (60, 180, 60), (60, 60, 180), (180, 180, 60)]
    labels = ['Lens 1 (TL)', 'Lens 2 (TR)', 'Lens 3 (BL)', 'Lens 4 (BR)']
    regions = [
        (0, 0, width // 2, height // 2),
        (width // 2, 0, width, height // 2),
        (0, height // 2, width // 2, height),
        (width // 2, height // 2, width, height),
    ]

    for color, label, region in zip(colors, labels, regions):
        draw.rectangle(region, fill=color)
        cx = (region[0] + region[2]) // 2
        cy = (region[1] + region[3]) // 2
        try:
            draw.text((cx - 80, cy - 30), label, fill=(255, 255, 255))
            draw.text((cx - 100, cy + 10), "SIMULATION MODE", fill=(255, 255, 255))
        except Exception:
            pass

    return img


def install_mocks():
    """Inject all hardware mocks into sys.modules.

    Must be called BEFORE any hardware imports in pimslo.py.
    """
    # RPi.GPIO
    mock_rpi = types.ModuleType('RPi')
    mock_rpi.GPIO = MockGPIO
    sys.modules['RPi'] = mock_rpi
    sys.modules['RPi.GPIO'] = MockGPIO

    # board
    mock_board = MockBoard()
    sys.modules['board'] = mock_board

    # busio
    mock_busio = types.ModuleType('busio')
    mock_busio.I2C = MockI2C
    sys.modules['busio'] = mock_busio

    # picamera2
    mock_picamera2 = types.ModuleType('picamera2')
    mock_picamera2.Picamera2 = MockPicamera2
    mock_picamera2.Preview = MockPreview
    sys.modules['picamera2'] = mock_picamera2

    mock_picamera2_controls = types.ModuleType('picamera2.controls')
    mock_picamera2_controls.Controls = MockControls
    sys.modules['picamera2.controls'] = mock_picamera2_controls

    # libcamera
    mock_libcamera = types.ModuleType('libcamera')
    mock_libcamera.Transform = MockTransform
    mock_libcamera.controls = MockLibcameraControls()
    sys.modules['libcamera'] = mock_libcamera

    # adafruit_seesaw
    mock_seesaw_pkg = types.ModuleType('adafruit_seesaw')
    sys.modules['adafruit_seesaw'] = mock_seesaw_pkg

    mock_seesaw_mod = types.ModuleType('adafruit_seesaw.seesaw')
    mock_seesaw_mod.Seesaw = MockSeesaw
    sys.modules['adafruit_seesaw.seesaw'] = mock_seesaw_mod

    mock_neopixel = types.ModuleType('adafruit_seesaw.neopixel')
    mock_neopixel.NeoPixel = MockNeoPixel
    sys.modules['adafruit_seesaw.neopixel'] = mock_neopixel

    mock_rotaryio = types.ModuleType('adafruit_seesaw.rotaryio')
    mock_rotaryio.IncrementalEncoder = MockIncrementalEncoder
    sys.modules['adafruit_seesaw.rotaryio'] = mock_rotaryio

    mock_digitalio = types.ModuleType('adafruit_seesaw.digitalio')
    mock_digitalio.DigitalIO = MockDigitalIO
    sys.modules['adafruit_seesaw.digitalio'] = mock_digitalio

    # adafruit_extended_bus
    mock_ext_bus = types.ModuleType('adafruit_extended_bus')
    mock_ext_bus.ExtendedI2C = MockI2C
    sys.modules['adafruit_extended_bus'] = mock_ext_bus

    # adafruit_ads1x15
    mock_ads_pkg = types.ModuleType('adafruit_ads1x15')
    sys.modules['adafruit_ads1x15'] = mock_ads_pkg

    mock_ads1115 = types.ModuleType('adafruit_ads1x15.ads1115')
    mock_ads1115.ADS1115 = MockADS1115
    mock_ads1115.P0 = 0
    mock_ads1115.P1 = 1
    sys.modules['adafruit_ads1x15.ads1115'] = mock_ads1115

    mock_analog_in = types.ModuleType('adafruit_ads1x15.analog_in')
    mock_analog_in.AnalogIn = MockAnalogIn
    sys.modules['adafruit_ads1x15.analog_in'] = mock_analog_in

    # rainbowio
    mock_rainbow = types.ModuleType('rainbowio')
    mock_rainbow.colorwheel = colorwheel
    sys.modules['rainbowio'] = mock_rainbow

    # psutil (for non-Pi machines that may not have it)
    if 'psutil' not in sys.modules:
        try:
            import psutil
        except ImportError:
            sys.modules['psutil'] = MagicMock()
