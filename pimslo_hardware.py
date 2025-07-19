"""
Hardware interfaces for PIMSLO
Handles I2C devices, GPIO, camera, and LED control
"""

import time
import threading
import board
import busio
import RPi.GPIO as GPIO
from rainbowio import colorwheel
from adafruit_seesaw import seesaw, neopixel, rotaryio, digitalio
from adafruit_extended_bus import ExtendedI2C as I2C
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn
from picamera2 import Picamera2, Preview
from picamera2.controls import Controls
import libcamera
import subprocess
import socket

# Global interrupt lock shared with main module
interrupt_lock = threading.Lock()


class PimsloHardware:
    """Hardware interface class for PIMSLO"""
    
    def __init__(self):
        # Initialize device availability flags
        self.has_rotary_encoder = False
        self.has_neopixel = False
        self.has_adc = False
        self.i2c = None
        self.i2c_busio = None
        
        # Initialize hardware components
        self.seesaw = None
        self.rotary_encoder_button = None
        self.encoder = None
        self.pixel = None
        self.ads = None
        self.chan0 = None
        self.chan1 = None
        
        # Initialize camera
        self.cam = None
        
        # Setup GPIO and I2C devices
        self.setup_gpio()
        self.setup_adc()
        
    def setup_gpio(self):
        """Initialize GPIO and I2C devices"""
        try:
            self.i2c = I2C(1)
            print("(setup_gpio) Setup i2c")
        except Exception as e:
            print(f"(setup_gpio) Error initializing I2C: {e}")
            print("(setup_gpio) I2C bus not available - all I2C devices will be disabled")
            self.i2c = None
            return

        try:
            # For Rotary Encoder
            self.seesaw = seesaw.Seesaw(self.i2c, addr=0x36)
            self.seesaw.pin_mode(24, self.seesaw.INPUT_PULLUP)
            self.rotary_encoder_button = digitalio.DigitalIO(self.seesaw, 24)
            self.encoder = rotaryio.IncrementalEncoder(self.seesaw)
            self.has_rotary_encoder = True
            print("(setup_gpio) Rotary Encoder Enabled")
            
            # Try to initialize Neopixel if rotary encoder is found
            try:
                self.pixel = neopixel.NeoPixel(self.seesaw, 6, 1)
                self.has_neopixel = True
                print("(setup_gpio) Neopixel Enabled")
            except Exception as e:
                print(f"(setup_gpio) Warning: Neopixel not available: {e}")
                self.has_neopixel = False
                self.pixel = None
                
        except Exception as e:
            print(f"(setup_gpio) Warning: Rotary Encoder not found: {e}")
            print("(setup_gpio) Rotary encoder controls will be disabled")
            self.has_rotary_encoder = False
            self.has_neopixel = False
            self.seesaw = None
            self.rotary_encoder_button = None
            self.encoder = None
            self.pixel = None
        
        # Set the mode to use the GPIO number, not the pin number
        GPIO.setmode(GPIO.BCM)
        # GPIO 17 is set as an input and uses the internal pull-down resistor
        GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
        
        print("(setup_gpio) GPIO setup complete")
    
    def setup_adc(self):
        """Initialize ADC for analog controls"""
        try:
            self.i2c_busio = busio.I2C(board.SCL, board.SDA)
            # Create the ADC object using the I2C bus
            self.ads = ADS.ADS1115(self.i2c_busio)
            # Create single-ended input on channel 0 and 1
            self.chan0 = AnalogIn(self.ads, ADS.P0)
            self.chan1 = AnalogIn(self.ads, ADS.P1)
            self.has_adc = True
            print("(init) ADC (ADS1115) Enabled")
        except Exception as e:
            print(f"(init) Warning: ADC (ADS1115) not found: {e}")
            print("(init) Analog controls will be disabled")
            self.has_adc = False
            self.i2c_busio = None
            self.ads = None
            self.chan0 = None
            self.chan1 = None
    
    def retry_i2c_devices(self):
        """Periodically retry initialization of failed I2C devices"""
        retry_interval = 10  # seconds
        
        while True:
            time.sleep(retry_interval)
            
            # Try to initialize I2C bus if it failed
            if self.i2c is None:
                try:
                    with interrupt_lock:
                        self.i2c = I2C(1)
                    print("(retry_i2c_devices) I2C bus successfully initialized on retry")
                except Exception as e:
                    print(f"(retry_i2c_devices) I2C bus still not available: {e}")
                    continue
            
            # Try to initialize rotary encoder if it's not available
            if not self.has_rotary_encoder and self.i2c is not None:
                try:
                    with interrupt_lock:
                        self.seesaw = seesaw.Seesaw(self.i2c, addr=0x36)
                        self.seesaw.pin_mode(24, self.seesaw.INPUT_PULLUP)
                        self.rotary_encoder_button = digitalio.DigitalIO(self.seesaw, 24)
                        self.encoder = rotaryio.IncrementalEncoder(self.seesaw)
                        self.has_rotary_encoder = True
                    print("(retry_i2c_devices) Rotary Encoder successfully initialized on retry")
                    
                    # Try to initialize Neopixel if rotary encoder is now available
                    if not self.has_neopixel:
                        try:
                            with interrupt_lock:
                                self.pixel = neopixel.NeoPixel(self.seesaw, 6, 1)
                                self.has_neopixel = True
                            print("(retry_i2c_devices) Neopixel successfully initialized on retry")
                        except Exception as e:
                            print(f"(retry_i2c_devices) Neopixel still not available: {e}")
                except Exception as e:
                    print(f"(retry_i2c_devices) Rotary Encoder still not available: {e}")
            
            # Try to initialize ADC if it's not available
            if not self.has_adc:
                try:
                    with interrupt_lock:
                        self.i2c_busio = busio.I2C(board.SCL, board.SDA)
                        self.ads = ADS.ADS1115(self.i2c_busio)
                        self.chan0 = AnalogIn(self.ads, ADS.P0)
                        self.chan1 = AnalogIn(self.ads, ADS.P1)
                        self.has_adc = True
                    print("(retry_i2c_devices) ADC (ADS1115) successfully initialized on retry")
                    
                    # Note: UI updates should be handled by the main module
                    # self.on_adc_available() callback can be set by main module
                    if hasattr(self, 'on_adc_available') and self.on_adc_available:
                        self.on_adc_available()
                except Exception as e:
                    print(f"(retry_i2c_devices) ADC still not available: {e}")
    
    def start_retry_thread(self):
        """Start the I2C device retry thread"""
        self.device_retry_thread = threading.Thread(target=self.retry_i2c_devices, daemon=True)
        self.device_retry_thread.start()
    
    # LED Control Methods
    def red_led_on(self):
        if self.has_neopixel:
            self.pixel.fill(colorwheel(0))
            self.pixel.brightness = 0.1
        
    def green_led_on(self, brightness):
        if self.has_neopixel:
            self.pixel.fill(colorwheel(80))
            self.pixel.brightness = brightness
    
    def blue_led_on(self):
        if self.has_neopixel:
            self.pixel.fill(colorwheel(170))
            self.pixel.brightness = 0.1

    def orange_led_on(self):
        if self.has_neopixel:
            self.pixel.fill(colorwheel(25))
            self.pixel.brightness = 0.1
        
    def led_off(self):
        if self.has_neopixel:
            self.pixel.brightness = 0
    
    # Encoder Methods
    def is_button_pressed(self):
        if self.has_rotary_encoder:
            return not self.rotary_encoder_button.value
        return False
    
    def get_encoder_position(self):
        if self.has_rotary_encoder:
            return int(self.encoder.position)
        return 0
    
    # ADC Methods
    def get_brightness_voltage(self):
        if self.has_adc and self.chan1:
            return self.chan1.voltage
        return 0.0
    
    def get_analog_gain_voltage(self):
        if self.has_adc and self.chan0:
            return self.chan0.voltage
        return 0.0
    
    # GPIO Methods
    def get_gpio_state(self, pin):
        return GPIO.input(pin)
    
    # Camera Methods
    def init_camera(self):
        """Initialize the camera"""
        try:
            self.cam = Picamera2()
            return True
        except Exception as e:
            print(f"(init_camera) Error initializing camera: {e}")
            return False
    
    def configure_camera(self, resolution, vflip=True, hflip=False):
        """Configure camera settings"""
        if self.cam:
            camera_config = self.cam.create_still_configuration(
                main={"size": resolution, "format": "RGB888"},
                lores={"size": (960, 540)},
                display="lores",
                buffer_count=1,
                queue=False,
                transform=libcamera.Transform(vflip=vflip, hflip=hflip),
                controls={
                    "AfMode": 2,
                    "AfSpeed": 1,
                }
            )
            self.cam.configure(camera_config)
    
    def start_camera(self):
        """Start the camera"""
        if self.cam:
            self.cam.start()
    
    def stop_camera(self):
        """Stop the camera"""
        if self.cam:
            self.cam.stop()
    
    def close_camera(self):
        """Close the camera"""
        if self.cam:
            self.cam.close()
            self.cam = None
    
    def capture_image(self, output_path):
        """Capture an image"""
        if self.cam:
            self.cam.capture_file(output_path)
    
    def set_camera_controls(self, controls_dict):
        """Set camera controls"""
        if self.cam:
            self.cam.set_controls(controls_dict)


# Utility Functions
def convert_exposure(voltage):
    """Convert ADC voltage to exposure value"""
    voltage_min = 0
    voltage_max = 3.3
    exposure_min = 1
    exposure_max = 12
    exposure_value = exposure_min + (voltage - voltage_min) * \
        (exposure_max - exposure_min) / (voltage_max - voltage_min)
    return int(exposure_value)


def convert_brightness(voltage):
    """Convert ADC voltage to brightness value"""
    voltage_min = 0
    voltage_max = 3.3
    brightness_min = -1.0
    brightness_max = 1.0
    brightness_value = brightness_min + (voltage - voltage_min) * \
        (brightness_max - brightness_min) / (voltage_max - voltage_min)
    return brightness_value


def get_battery():
    """Get battery status from PiSugar daemon"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        sock.connect(('127.0.0.1', 8423))
        sock.send(b'get battery\n')
        response = sock.recv(1024).decode().strip()
        sock.close()
        
        if "battery:" in response:
            battery_value = response.split(":")[1].strip()
            
            # Check for charging state
            if battery_value == "charging":
                return "BATTERY: CHARGING"
            
            # Try to parse as float
            try:
                battery_percent = float(battery_value)
                return f"BATTERY: {int(battery_percent)}%"
            except ValueError:
                return "Invalid Battery Value"
        
        return "Invalid Battery Value"
    except Exception as e:
        print(f"(get_battery) Error: {e}")
        return ""


def kill_camera_processes():
    """Kill any running camera processes"""
    subprocess.run(['pkill', '-f', 'libcamera-vid'], stderr=subprocess.DEVNULL)
    subprocess.run(['pkill', '-f', 'libcamera-still'], stderr=subprocess.DEVNULL)