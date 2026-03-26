import os
import sys
import time
import subprocess
import threading
from multiprocessing import Process, Pool
import shutil
import glob
import socket
import re

# Simulation mode - must be checked before hardware imports
SIMULATE = '--simulate' in sys.argv or os.environ.get('PIMSLO_SIMULATE', '').lower() == 'true'
if SIMULATE:
    from simulation import install_mocks, generate_test_image
    install_mocks()
    print("[SIMULATION MODE] Hardware mocks installed")

from rainbowio import colorwheel
from adafruit_seesaw import seesaw, neopixel, rotaryio, digitalio
from adafruit_extended_bus import ExtendedI2C as I2C
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QTimer
from os import popen, path
import socket
import urllib.request
import datetime
from subprocess import Popen
import psutil
import libcamera
from picamera2 import Picamera2, Preview
from picamera2.controls import Controls
import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15.analog_in import AnalogIn
import RPi.GPIO as GPIO
import json
import random
from PIL import Image
import qrcode

global BATTERY
interrupt_lock = threading.Lock()
processing_lock = threading.Lock()

PIMSLO_CONFIG_FILE = '/home/pi/.config/PIMSLO/pimslo.conf'

if SIMULATE:
    import tempfile as _tempfile
    _sim_base = os.path.join(_tempfile.gettempdir(), 'pimslo_sim')
    _sim_config_dir = os.path.join(_sim_base, '.config', 'PIMSLO')
    os.makedirs(_sim_config_dir, exist_ok=True)
    PIMSLO_CONFIG_FILE = os.path.join(_sim_config_dir, 'pimslo.conf')
    if not os.path.exists(PIMSLO_CONFIG_FILE):
        import json as _json
        with open(PIMSLO_CONFIG_FILE, 'w') as _f:
            _json.dump({
                "gif_framerate": 6, "loop_count": 0,
                "resolution": [1920, 1080], "vid_framerate": 15,
                "format": "gif", "parralax_strength": "Normal",
                "photo_number": 1, "raws": True, "auto_upload": "ON"
            }, _f, indent=4)

# Your provided functions for reading and saving JSON
def read_file(path):
    """function to read a dictionary file"""
    try:
        with open(path) as f:
            data = json.load(f)
            f.close()
    except Exception as e:
        print("ERROR:(read_file) No Data", e)
        data = {}
    return data


def save_file(path, data):
    """function to save data to a dictionary file"""
    print("(save_file) Saving the Following Path: " + path)
    print(json.dumps(data, indent=4))
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
            f.close()
    except Exception as e:
        print("ERROR:(save_file) No Data", e)

# Function to get the capitalized hostname
def get_hostname():
    hostname = socket.gethostname()
    return hostname.upper()

# Function to read and increment the photo number


def read_and_increment_photo_number(config):
    try:
        photo_number =  config["photo_number"]
        if photo_number is None:
            raise ValueError("Photo number not found in config")

        config["photo_number"] = photo_number + 1
        save_file(PIMSLO_CONFIG_FILE, config)
        return photo_number

    except Exception as e:
        print("Error:", e)
        # Return a random number within an appropriate range if there's an error
        return random.randint(1, 999999)


# Local Config File
if SIMULATE:
    default_config = {
        "gif_framerate": 6, "loop_count": 0,
        "resolution": [1920, 1080], "vid_framerate": 15,
        "format": "gif", "parralax_strength": "Normal",
        "photo_number": 1, "raws": True, "auto_upload": "ON",
        "screen_timeout": 90, "encoder_sensitivity": 10,
        "focus_mode": "continuous"
    }
else:
    default_config = read_file('/home/pi/.config/PIMSLO/default-pimslo.conf')
config = default_config

def extract_number(file):
    # Extract the numerical part of the filename
    match = re.search(r'\d+', file)
    return int(match.group()) if match else 0

def get_window_id(get_window_id_command):
    window_process = subprocess.Popen(get_window_id_command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    window_id, error = window_process.communicate()
    return window_id.strip()

def is_usb_drive(partition):
    try:
        if 'usb' in partition.device or '/media/' in partition.mountpoint:
            return True
    except AttributeError:
        pass
    return False

def is_drive_writeable(mountpoint):
    test_file = os.path.join(mountpoint, "write_test.txt")
    try:
        with open(test_file, 'w') as f:
            f.write('test')
        os.remove(test_file)
        return True
    except:
        return False

def check_usb_drives():
    partitions = psutil.disk_partitions()
    for partition in partitions:
        if is_usb_drive(partition):
            if is_drive_writeable(partition.mountpoint):
                return partition.mountpoint
            else:
                return

def get_charging():
    global CHARGING
    output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    if(output):
        if 'battery_charging: true' in output:
            CHARGING = True
        else:
            CHARGING = False
    else:
        CHARGING = False

def convert_brightness(value):
    if value < 0.2:
        return -1.0
    elif value > 3.1:
        return 1.0
    else:
        # Scale the value to be between -1 and 1
        scaled_value = (value / 3.1) * 2 - 1
        # Round to 1 decimal place
        rounded_value = round(scaled_value, 1)
        # Adjust to the nearest even tenth
        adjusted_value = round(rounded_value * 5) / 5
        return adjusted_value

def convert_exposure(value):
    if value < 0.2:
        return 0
    elif value > 3.1:
        return 100
    else:
        return int((value / 3.1) * 100)
    
def get_battery():
    global BATTERY
    output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    if(output):
        BATTERY = output.capitalize().strip("\n").split(" ")
        
        # Extract and convert the battery value to an integer
        try:
            battery_value = int(float(BATTERY[1]))
        except ValueError:
            return "Invalid Battery Value"

        # Format and return
        return f"BATTERY: {battery_value}%"
    else:
        return ""

def preform_crop(args):
    image_buffer, region, output_path = args
    cropped = image_buffer.crop(region)
    cropped.save(output_path, quality=100, subsampling=0)
    
class PIMSLO(threading.Thread):
    def __init__(self):
        super().__init__()
        if not SIMULATE:
            time.sleep(4)
            os.popen("DISPLAY=:0 xset dpms force on").read()
            # Screen timeout applied after config loads (see end of __init__)
        self.debug = True
        self.config = None
        # Check to see if there is a config file, if not, use the defaults
        if path.exists(PIMSLO_CONFIG_FILE):
            # load configuation variables
            print(" Loading Config File")
            pimslo_config = read_file(PIMSLO_CONFIG_FILE)
            print("pimslo_config : ", json.dumps(pimslo_config, indent=4))

            # If config file is empty or corrupted, use defaults
            if  pimslo_config is None or len(pimslo_config.keys()) < 2:
                print("Config file is empty or corrupted, using defaults")
                self.config = default_config.copy()
                save_file(PIMSLO_CONFIG_FILE, self.config)
            else:
                # Merge loaded config with defaults (defaults fill in missing keys)
                for key in default_config:
                    if key not in pimslo_config:
                        print(f"Missing key '{key}' in config, using default value: {default_config[key]}")
                        pimslo_config[key] = default_config[key]
                
                # Save the updated config with missing keys filled in
                save_file(PIMSLO_CONFIG_FILE, pimslo_config)
                
                # Initialize config from pimslo_config
                self.config = pimslo_config.copy()
                
                # Now validate and update config values
                print("Validating config values")
                
                # Validate parralax_strength
                if pimslo_config.get("parralax_strength") and pimslo_config["parralax_strength"] in ['None', 'Low', 'Normal', 'High']:
                    self.config["parralax_strength"] = pimslo_config["parralax_strength"]
                else:
                    print(f"Invalid parralax_strength '{pimslo_config.get('parralax_strength')}', using default")
                
                # Validate format
                if pimslo_config.get("format") and pimslo_config["format"] in ['gif', 'mp4']:
                    self.config["format"] = pimslo_config["format"]
                else:
                    print(f"Invalid format '{pimslo_config.get('format')}', using default")
                
                # Validate resolution
                if pimslo_config.get("resolution") and pimslo_config["resolution"] in [[1920,1080], [1280,720]]:
                    self.config["resolution"] = pimslo_config["resolution"]
                else:
                    print(f"Invalid resolution '{pimslo_config.get('resolution')}', using default")
                
                # Validate gif_framerate
                try:
                    gif_fps = int(pimslo_config.get('gif_framerate', 0))
                    if 0 < gif_fps <= 30:
                        self.config["gif_framerate"] = gif_fps
                    else:
                        print(f"Invalid gif_framerate {gif_fps}, using default")
                except:
                    print("Invalid gif_framerate format, using default")
                
                # Validate vid_framerate
                try:
                    vid_fps = int(pimslo_config.get('vid_framerate', 0))
                    if 0 < vid_fps <= 30:
                        self.config["vid_framerate"] = vid_fps
                    else:
                        print(f"Invalid vid_framerate {vid_fps}, using default")
                except:
                    print("Invalid vid_framerate format, using default")
                
                # Validate photo_number
                try:
                    photo_num = int(pimslo_config.get('photo_number', 0))
                    if not SIMULATE:
                        # look at folder names in /home/Pictures/raw and get the highest number
                        # it makes sure that if there is an error in the config
                        # no files get overwritten
                        folder_names = os.listdir("/home/pi/Pictures/raw")
                        folder_names.sort(key=extract_number)
                        highest_number = int(folder_names[-1].split(get_hostname())[1])
                        if highest_number > photo_num:
                            photo_num = highest_number + 1

                    if 0 < photo_num <= 1000000:
                        self.config["photo_number"] = photo_num
                    else:
                        print(f"Invalid photo_number {photo_num}, using default")
                except:
                    print("Invalid photo_number format, using default")
                
                # Validate loop_count (0 is valid for infinite loop)
                try:
                    loop_cnt = int(pimslo_config.get('loop_count', -1))
                    if 0 <= loop_cnt <= 30:
                        self.config["loop_count"] = loop_cnt
                    else:
                        print(f"Invalid loop_count {loop_cnt}, using default")
                except:
                    print("Invalid loop_count format, using default")
                
                # Validate raws (boolean)
                if isinstance(pimslo_config.get('raws'), bool):
                    self.config["raws"] = pimslo_config["raws"]
                else:
                    print(f"Invalid raws value '{pimslo_config.get('raws')}', using default")
                
                # Validate auto_upload
                if pimslo_config.get("auto_upload") and pimslo_config["auto_upload"] in ['ON', 'OFF']:
                    self.config["auto_upload"] = pimslo_config["auto_upload"]
                else:
                    print(f"Invalid auto_upload '{pimslo_config.get('auto_upload')}', using default")
                
                print("Config validation completed")
        else:
            # No config file exists, create one with defaults
            print("No config file found, creating with defaults")
            save_file(PIMSLO_CONFIG_FILE, default_config)
        
        self.hostname = get_hostname()
        self.recording = False
        self.filename = None
        self.current_file_index = 0
        if SIMULATE:
            import tempfile
            self.video_final_dir = os.path.join(tempfile.gettempdir(), 'pimslo_sim', 'Videos', 'final')
            os.makedirs(self.video_final_dir, exist_ok=True)
            from simulation import generate_sample_gallery
            generate_sample_gallery(self.video_final_dir, count=5)
        else:
            self.video_final_dir = "/home/pi/Videos/final"
        self.drive_location = "/home/pi/drive/Garage_Videos/PIMSLO"
        self.drive_remote = "MemoryDevice:"  # Remote name for rclone operations
        self.usb_option = None
        self.interrupt = False
        self.color_window = False
        self.sync = False
        self.gallery = False
        self.brightness_ctrl_state = False
        self.analog_ctrl_state = False
        self.saturation_state = False
        self.contrast_state = False
        self.sharpness_state = False
        self.photo = False
        self.wifi_status = False
        self.internet_status = False
        self.shutter = False
        
        # Initialize device availability flags
        self.has_rotary_encoder = False
        self.has_neopixel = False
        self.has_adc = False
        self.i2c = None
        self.i2c_busio = None
        
        # Initialize encoder position tracking
        self.current_value = 0
        self.previous_value = 0
        
        # Initialize GPIOs and peripherals
        self.setup_gpio()
        if self.has_neopixel:
            self.led_off()
        
        # cleanup old files
        if bool(self.config["raws"]) == True:
            print(f"No Cleanup")
        else:
            print(f"Cleaning Up")
            self.cleanup()
        
        # Create PyQt5 application and main window
        self._simulate = SIMULATE
        self.qt_app = QApplication.instance() or QApplication(sys.argv)
        from ui.main_window import PimsloMainWindow
        self.window = PimsloMainWindow(self)
        # Alias for backward compatibility in code that references self.app
        self.app = self.qt_app

        # Create the I2C bus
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
        # Set the mode to use the GPIO number, not the pin number
        GPIO.setmode(GPIO.BCM)
        # GPIO 17 is set as an input and uses the internal pull-down resistor
        GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
        # Apply screen timeout from config
        if not SIMULATE:
            timeout = self.config.get("screen_timeout", 90)
            os.popen(f"DISPLAY=:0 xset dpms {timeout} {timeout} {timeout}").read()
            print(f"(init) Screen timeout set to {timeout}s")

        # Store encoder sensitivity from config
        self.encoder_threshold = self.config.get("encoder_sensitivity", 10)

        print("Setup Complete")
    
    # Function to create the filename
    def create_filename(self):
        photo_number = read_and_increment_photo_number(self.config)
        self.filename = f"{self.hostname}{photo_number:06}"
        print("Generated Filename:", self.filename)
        
    def reset_config(self):
        # Reset the current active config
        pimslo_config = read_file(PIMSLO_CONFIG_FILE)
        # If config is empty or corrupted, start with defaults
        if not pimslo_config:
            pimslo_config = default_config.copy()
        
        # Reset all config values to defaults
        for key in default_config:
            pimslo_config[key] = default_config[key]
        
        # Reset the local config
        for key in default_config:
            self.config[key] = default_config[key]

        save_file(PIMSLO_CONFIG_FILE, pimslo_config)

    def brightness_ctrl(self):
        if not self.has_adc:
            print("(brightness_ctrl) ADC not available")
            return
        self.brightness_ctrl_state = not self.brightness_ctrl_state
        state = "ON" if self.brightness_ctrl_state else "OFF"
        if hasattr(self, 'window'):
            self.window.signals.brightness_updated.emit(f"BR:{state}")
        print(f"(brightness_ctrl) Brightness control: {state}")

    def analog_ctrl(self):
        if not self.has_adc:
            print("(analog_ctrl) ADC not available")
            return
        self.analog_ctrl_state = not self.analog_ctrl_state
        state = "ON" if self.analog_ctrl_state else "OFF"
        if hasattr(self, 'window'):
            self.window.signals.gain_updated.emit(f"AG:{state}")
        print(f"(analog_ctrl) Analog gain control: {state}")
        
    def shutter_enable(self):
        with interrupt_lock:
            self.shutter = True
        
    def wifi_check(self):
        if SIMULATE:
            self.wifi_status = True
            self.internet_status = False
            self.host = "PIMSLO-SIM"
            self.ip_address = "127.0.0.1"
            self.ssid = "Simulation"
            if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                self.window.signals.wifi_updated.emit("WiFi: SIM")
            while True:
                time.sleep(45)
            return
        while True:
            with interrupt_lock:
                interrupted = self.interrupt
            # Check the state of the environment
            if (not interrupted):
                gw = os.popen("ip -4 route show default").read().split()
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    s.connect((gw[2], 0))
                    self.host = socket.gethostname()
                    self.ip_address = s.getsockname()[0]
                    self.ssid = os.popen("iwgetid -r").read()
                    print(f'(wifi_check) HOTSPOT ENABLED ✅')
                    self.wifi_status = True
                    if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                        self.window.signals.wifi_updated.emit("WiFi: ON")
                except IndexError:
                    self.wifi_status = False
                    print(f'(wifi_check) HOTSPOT DISABLED ❌')
                    if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                        self.window.signals.wifi_updated.emit("WiFi: OFF")
            try:
                response = urllib.request.urlopen('http://www.google.com')
                self.internet_status = True
                print(f'(wifi_check) WiFi ✅{time.strftime("%Y%m%d_%H%M%S")}')
            except Exception as e:
                print(
                    f'(wifi_check) WiFi ❌{time.strftime("%Y%m%d_%H%M%S")}')
                print("Internet Not Connected")
                self.internet_status = False
            time.sleep(45)
        
    def gpio_switch(self):
        if SIMULATE:
            while True:
                time.sleep(1.25)
            return
        try:
            while True:
                with interrupt_lock:
                    interrupted = self.interrupt
                if not interrupted:
                    previous_photo = self.photo
                    self.photo = GPIO.input(17)
                    if previous_photo != self.photo:
                        is_photo = not self.photo
                        if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                            self.window.signals.mode_changed.emit(is_photo)
                        print(f"(gpio_switch) Mode: {'Photo' if is_photo else 'Video'}")
                time.sleep(1.25)
        except KeyboardInterrupt:
            if not self.config.get("raws", True):
                GPIO.cleanup()
            
    def format_exports(self):
        """Generate missing MP4s from GIFs and vice versa."""
        print("(format_exports) Starting format conversion")
        try:
            files = os.listdir(self.video_final_dir)
            gif_files = set(f for f in files if f.endswith('.gif'))
            mp4_files = set(f for f in files if f.endswith('.mp4'))
            for gif in gif_files:
                mp4_version = os.path.splitext(gif)[0] + ".mp4"
                if mp4_version not in mp4_files:
                    input_path = os.path.join(self.video_final_dir, gif)
                    output_path = os.path.join(self.video_final_dir, mp4_version)
                    print(f"(format_exports) Converting {gif} -> {mp4_version}")
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error",
                                   "-stream_loop", "9", "-i", input_path,
                                   "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                                   output_path], capture_output=True)
            for mp4 in mp4_files:
                gif_version = os.path.splitext(mp4)[0] + ".gif"
                if gif_version not in gif_files:
                    input_path = os.path.join(self.video_final_dir, mp4)
                    output_path = os.path.join(self.video_final_dir, gif_version)
                    print(f"(format_exports) Converting {mp4} -> {gif_version}")
                    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error",
                                   "-i", input_path, output_path], capture_output=True)
            print("(format_exports) Format conversion complete")
        except Exception as e:
            print(f"(format_exports) Error: {e}")
        return

    def sync_usb(self):
        """Sync files to USB drive. Raises on failure."""
        print("(sync_usb) Starting USB sync")
        self.usb_path = check_usb_drives()
        if not self.usb_path:
            raise RuntimeError("No USB drive found")
        try:
            os.makedirs(self.usb_path + "/PIMSLO", exist_ok=True)
            sync_cmd = Popen(['rsync', '-avzP', '--update', '--append',
                             '--include=*.gif', '--include=*.mp4', '--exclude=*',
                             self.video_final_dir + "/", self.usb_path + "/PIMSLO/"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            for line in iter(sync_cmd.stdout.readline, ""):
                print(line, end='')
            sync_cmd.wait()
            print("(sync_usb) USB sync complete")
        except Exception as e:
            print(f"(sync_usb) Error: {e}")
        return

    def sync_rclone(self):
        """Sync files to Google Drive via rclone. Raises on failure."""
        print("(sync_rclone) Starting rclone sync")
        if not self.internet_status:
            raise RuntimeError("No internet connection")
        try:
            if not path.ismount(self.drive_location):
                raise RuntimeError("Google Drive not mounted")
            upload_cmd = Popen(['rsync', '-avzP', '--update', '--append',
                               '--include=*.gif', '--include=*.mp4', '--exclude=*',
                               self.video_final_dir, str(self.drive_location) + "/"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            for line in iter(upload_cmd.stdout.readline, ""):
                print(line, end='')
            upload_cmd.wait()
            print("(sync_rclone) Rclone sync complete")
        except Exception as e:
            print(f"(sync_rclone) Error: {e}")
            raise

    def update_battery_text(self):
        time.sleep(5)
        while True:
            if SIMULATE:
                text = "BAT: 75% SIM"
            else:
                text = get_battery()
            if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                self.window.signals.battery_updated.emit(text)
            time.sleep(5)

    def capture_wrapper(self):
        start_time = time.time()
        still_config = self.picam2.create_still_configuration(
            main={"size": (4656, 3496), "format": "RGB888"},
            queue=False
        )
        still_config["transform"] = libcamera.Transform(hflip=1, vflip=1)
        end_time = time.time()
        capture_time = end_time - start_time
        print(f"(capture_wrapper) STARTING CAMERA: {capture_time} seconds")
        time.sleep(0.1)

        start_time = time.time()
        captured_image = self.picam2.switch_mode_and_capture_image(still_config)
        end_time = time.time()
        capture_time = end_time - start_time
        print(f"(capture_wrapper) CAPTURING PICTURE: {capture_time} seconds")

        return captured_image
    
    def controls_wrapper(self, ctrls):
        self.picam2.set_controls(ctrls)
        
    def pic_preview(self):
        if SIMULATE:
            self._sim_pic_preview()
            return
        # Camera preview is now handled by the PyQt5 main window (QGlPicamera2 widget).
        # This thread just handles capture triggering and control updates.
        # Wait for the main window to initialize the camera
        while not hasattr(self, 'picam2') or self.picam2 is None:
            time.sleep(0.5)
        print("(pic_preview) Camera ready, entering capture loop")
        # Camera preview is embedded in the Qt window — no xdotool needed.
        # Enter the capture wait loop.
        while True:
            print("(pic_preview) Waiting for capture trigger")
            self.red_led_on()
            ctrls = Controls(self.picam2)
            time.sleep(0.5)
            self.create_filename()
            self.setup_directories()
            self.shutter = False
            self.allow_capture = True
            self.pic_path = os.path.join(self.pic_dir, "captured.png")
            print(f"(pic_preview) Ready: {self.pic_path}")

            if self.has_rotary_encoder:
                self.current_value = int(self.encoder.position)
                self.previous_value = self.current_value
            else:
                self.current_value = 0
                self.previous_value = 0

            # Wait for shutter trigger (GUI button, rotary encoder, or encoder button)
            while True:
                # Check GUI shutter button first (doesn't need encoder)
                if self.shutter and self.allow_capture:
                    self.allow_capture = False
                    self.shutter = False
                    break
                # Check rotary encoder
                if self.has_rotary_encoder and self.rotary_encoder_full_revolution():
                    break
                elif not self.has_rotary_encoder:
                    time.sleep(0.25)

                with interrupt_lock:
                    interrupted = self.interrupt
                # Apply camera controls while waiting
                if not interrupted:
                    if self.analog_ctrl_state and self.has_adc:
                        analogue_gain = convert_exposure(self.chan0.voltage)
                        ctrls.AnalogueGain = analogue_gain
                        if hasattr(self, 'window'):
                            self.window.signals.gain_updated.emit(f"AG:{analogue_gain}")
                    else:
                        ctrls.AnalogueGain = 5
                    if self.brightness_ctrl_state and self.has_adc:
                        brightness = convert_brightness(self.chan1.voltage)
                        ctrls.Brightness = brightness
                        if hasattr(self, 'window'):
                            self.window.signals.brightness_updated.emit(f"BR:{brightness}")
                    else:
                        ctrls.Brightness = 0
                    if self.saturation_state:
                        ctrls.Saturation = getattr(self, '_saturation_val', 1)
                    else:
                        ctrls.Saturation = 1
                    if self.contrast_state:
                        ctrls.Contrast = getattr(self, '_contrast_val', 1)
                    else:
                        ctrls.Contrast = 1
                    if self.sharpness_state:
                        ctrls.Sharpness = getattr(self, '_sharpness_val', 1)
                    else:
                        ctrls.Sharpness = 1
                    if 'AfMode' in self.picam2.camera_controls:
                        focus_mode = getattr(self, '_focus_mode', 'continuous')
                        if focus_mode == 'manual':
                            ctrls.AfMode = libcamera.controls.AfModeEnum.Manual
                            lens_pos = getattr(self, '_lens_position', 0.0)
                            ctrls.LensPosition = lens_pos
                        else:
                            ctrls.AfMode = libcamera.controls.AfModeEnum.Continuous
                            ctrls.AfSpeed = libcamera.controls.AfSpeedEnum.Fast
                    controls_thread = threading.Thread(
                        target=self.controls_wrapper, args=(ctrls,))
                    controls_thread.start()
                    controls_thread.join(timeout=3)

            # Capture triggered — capture image then queue processing in background
            print("(pic_preview) Shutter triggered, capturing...")
            start_time = time.time()
            captured_image = self.capture_wrapper()
            capture_time = round(time.time() - start_time, 2)
            print(f"(pic_preview) Capture time: {capture_time}s")

            # Save context for background processing (avoid race with next capture)
            ctx = {
                'filename': self.filename,
                'pic_dir': self.pic_dir,
                'video_final_dir': self.video_final_dir,
            }

            # Process in background thread — capture loop returns immediately
            bg = threading.Thread(
                target=self.process_picture,
                args=(captured_image, ctx),
                daemon=True
            )
            bg.start()
            print("(pic_preview) Processing queued in background, ready for next capture")
            time.sleep(0.5)  # Brief pause before next capture cycle

    # _sim_pic_preview removed — simulation now uses _sim_capture_loop + PyQt5 SimPreviewWidget

    def run(self):
        # Show the PyQt5 window
        self.window.show()
        self.window.setup_camera_preview()

        # Start background threads
        self.battery_thread = threading.Thread(target=self.update_battery_text, daemon=True)
        self.battery_thread.start()
        if not SIMULATE:
            self.preview_picture_thread = threading.Thread(target=self.pic_preview, daemon=True)
            self.preview_picture_thread.start()
        else:
            self._sim_preview_thread = threading.Thread(target=self._sim_capture_loop, daemon=True)
            self._sim_preview_thread.start()
        self.gpio_thread = threading.Thread(target=self.gpio_switch, daemon=True)
        self.gpio_thread.start()
        self.wifi_thread = threading.Thread(target=self.wifi_check, daemon=True)
        self.wifi_thread.start()
        if not SIMULATE:
            self.device_retry_thread = threading.Thread(target=self.retry_i2c_devices, daemon=True)
            self.device_retry_thread.start()

        # Enter Qt event loop (blocking)
        sys.exit(self.qt_app.exec_())

    def _sim_capture_loop(self):
        """Simulation mode: wait for shutter press, generate test image."""
        while True:
            time.sleep(0.5)
            self.create_filename()
            self.setup_directories()
            self.shutter = False
            self.allow_capture = True

            while not self.shutter:
                time.sleep(0.25)

            self.allow_capture = False
            test_image = generate_test_image()
            ctx = {
                'filename': self.filename,
                'pic_dir': self.pic_dir,
                'video_final_dir': self.video_final_dir,
            }
            threading.Thread(
                target=self.process_picture,
                args=(test_image, ctx),
                daemon=True
            ).start()
            print("(sim_capture) Processing queued, ready for next capture")
            time.sleep(0.5)
                
    def setup_gpio(self):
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
        
        print("(setup_gpio) GPIO setup complete")
    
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
                    
                    # Update UI to reflect ADC availability
                    if hasattr(self, 'window') and hasattr(self.window, 'signals'):
                        self.window.signals.gain_updated.emit("AG:OFF")
                        self.window.signals.brightness_updated.emit("BR:OFF")
                except Exception as e:
                    print(f"(retry_i2c_devices) ADC still not available: {e}")
    
    def update_adc_buttons(self):
        """Update the ADC-related buttons when ADC becomes available."""
        if self.has_adc and hasattr(self, 'window'):
            self.window.signals.gain_updated.emit("AG:OFF")
            self.window.signals.brightness_updated.emit("BR:OFF")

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
        
    def setup_directories(self):
        if SIMULATE:
            import tempfile
            base = os.path.join(tempfile.gettempdir(), 'pimslo_sim')
            self.pic_dir = os.path.join(base, 'Pictures', 'raw', self.filename)
            self.pic_dir_path = os.path.join(base, 'Pictures', 'raw')
            self.video_raw_dir = os.path.join(base, 'Videos', 'raw', self.filename)
            self.originals_folder = os.path.join(base, 'Pictures', 'originals')
            self.originals_dir = os.path.join(self.originals_folder, self.filename)
            self.video_final_dir = os.path.join(base, 'Videos', 'final')
        else:
            self.pic_dir = f"/home/pi/Pictures/raw/{self.filename}"
            self.pic_dir_path = f"/home/pi/Pictures/raw"
            self.video_raw_dir = f"/home/pi/Videos/raw/{self.filename}"
            self.originals_folder = "/home/pi/Pictures/originals"
            self.originals_dir = f"{self.originals_folder}/{self.filename}"
        os.makedirs(self.originals_dir, exist_ok=True)
        os.makedirs(self.pic_dir, exist_ok=True)
        os.makedirs(self.video_raw_dir, exist_ok=True)
        os.makedirs(self.video_final_dir, exist_ok=True)
        self.video_combined_path = os.path.join(self.video_raw_dir, "combined_video.h264")


    def restart_app(self):
        # Close any lingering instance of libcamera-vid/still
        subprocess.Popen(['pkill', 'libcamera-vid']).wait()
        subprocess.Popen(['pkill', 'libcamera-still']).wait()
        # Close any lingering instance of ffmpeg
        subprocess.Popen(['pkill', 'ffmpeg']).wait()
        print("Closed libcamera-vid, ffmpeg, and exiting...")
        sys.exit(0)
        
    def cleanup(self):
        if SIMULATE:
            import tempfile
            base = os.path.join(tempfile.gettempdir(), 'pimslo_sim')
            raw_dir = os.path.join(base, 'Pictures', 'raw')
            vid_dir = os.path.join(base, 'Videos', 'raw')
            if os.path.exists(raw_dir):
                shutil.rmtree(raw_dir, ignore_errors=True)
            if os.path.exists(vid_dir):
                shutil.rmtree(vid_dir, ignore_errors=True)
        else:
            subprocess.run(f"rm -rf /home/pi/Pictures/raw/*", shell=True)
            subprocess.run(f"rm -rf /home/pi/Videos/raw/*", shell=True)

    def is_button_pressed(self):
        if self.has_rotary_encoder:
            return not self.rotary_encoder_button.value
        return False

    def update_image(self, current_value, previous_value):
        # Wake screen on encoder activity
        if not SIMULATE:
            subprocess.Popen("DISPLAY=:0 xset dpms force on", shell=True)
        
    def rotary_encoder_full_revolution(self):
        if not self.has_rotary_encoder:
            return False
        try:
            time.sleep(0.1)
            raw_pos = self.encoder.position
            # Handle overflow values from encoder init
            if raw_pos is None or abs(raw_pos) > 100000:
                self.previous_value = 0
                return False
            self.current_value = int(raw_pos)

            with interrupt_lock:
                interrupted = self.interrupt
            if interrupted:
                # When a panel is open, forward encoder movement to the panel
                delta = self.current_value - self.previous_value
                if delta != 0 and hasattr(self, 'window') and hasattr(self.window, 'signals'):
                    self.window.signals.encoder_moved.emit(delta)
                self.previous_value = self.current_value
                return False

            # Check encoder button press
            if self.is_button_pressed() and self.allow_capture:
                self.allow_capture = False
                print(f"(rotary_encoder) Button press capture: pos={self.current_value}")
                self.previous_value = self.current_value
                self.shutter = False
                return True

            delta = abs(self.current_value - self.previous_value)

            # Ignore erratic jumps (encoder glitch)
            if delta > 40:
                print(f"(rotary_encoder) Erratic jump ignored: {self.previous_value} -> {self.current_value}")
                self.previous_value = self.current_value
                return False

            # Full revolution: threshold position change triggers capture
            threshold = getattr(self, 'encoder_threshold', 10)
            if delta >= threshold and self.allow_capture:
                self.allow_capture = False
                print(f"(rotary_encoder) Full revolution: {self.previous_value} -> {self.current_value}")
                self.previous_value = self.current_value
                self.shutter = False
                return True

            # Small movement — wake screen
            if delta > 0:
                self.update_image(self.current_value, self.previous_value)

            return False
        except OSError as e:
            print(f"(rotary_encoder) OSError: {e}")
            return False




    def crop_picture(self, image_buffer: Image.Image):
        width, height = image_buffer.size
        regions = [
            (0, 0, width/2, height/2),
            (width/2, 0, width, height/2),
            (0, height/2, width/2, height),
            (width/2, height/2, width, height)
        ]

        args = []
        for index, region in enumerate(regions, start=1):
            args.append((image_buffer, region, os.path.join(self.pic_dir, f"{self.filename}-{str(index).zfill(4)}.png")))

        with Pool(2) as pool:  # Use 2 workers to leave CPU for camera preview
            pool.map(preform_crop, args)


        return False
   
    def upload_to_google_drive(self):
        if self.wifi_status and self.internet_status:
            print("(upload_to_google_drive) Uploading GIF to Google Drive")
            try:
                print("(upload_to_google_drive)Internet Connection Found")
                # Create folder structure and upload the GIF using rclone
                folder_name = self.filename
                drive_folder = f"{self.drive_location}/{folder_name}"
                subprocess.run(["rclone", "mkdir", drive_folder], check=True)
                subprocess.run(["rclone", "copy", self.gif_path, drive_folder], check=True)
                print(f"(upload_to_google_drive) GIF uploaded successfully to {folder_name}")
            except Exception as e:
                print(f"(upload_to_google_drive) Error uploading GIF: {str(e)}")
        else:
            print("(upload_to_google_drive) Wi-Fi not connected. Skipping upload.")
    
    def process_picture(self, image_buffer, ctx=None):
        """Process a captured image: crop, create GIF, optionally upload.

        ctx: dict with 'filename', 'pic_dir', 'video_final_dir' for thread-safe
             background processing. If None, falls back to self.* attributes.
        """
        filename = ctx['filename'] if ctx else self.filename
        pic_dir = ctx['pic_dir'] if ctx else self.pic_dir
        video_final_dir = ctx['video_final_dir'] if ctx else self.video_final_dir

        if not SIMULATE:
            subprocess.Popen("DISPLAY=:0 xset dpms force on", shell=True)

        # Show capture flash via signal (thread-safe)
        if hasattr(self, 'window') and hasattr(self.window, 'signals'):
            self.window.signals.flash_requested.emit()

        self.green_led_on(0.1)
        print(f"(process_picture) Starting: {filename}")

        # Create placeholder PNG immediately so gallery shows the item right away
        try:
            placeholder = Image.new('RGB', (960, 720), (20, 20, 30))
            from PIL import ImageDraw
            draw = ImageDraw.Draw(placeholder)
            draw.text((380, 340), "Processing...", fill=(200, 50, 70))
            draw.text((350, 370), filename, fill=(150, 150, 160))
            placeholder_path = os.path.join(video_final_dir, f"{filename}.png")
            placeholder.save(placeholder_path)
            print(f"(process_picture) Placeholder: {placeholder_path}")
        except Exception as e:
            print(f"(process_picture) Placeholder failed: {e}")

        retry_count = 0
        max_retries = 2

        while retry_count < max_retries:
            try:
                # Acquire lock — crop_picture and create_gif read from self.*
                with processing_lock:
                    self.filename = filename
                    self.pic_dir = pic_dir
                    self.video_final_dir = video_final_dir

                    # Step 1: Crop
                    print(f"(process_picture) Cropping {filename}")
                    start_time = time.time()
                    self.crop_picture(image_buffer)
                    print(f"(process_picture) Crop: {round(time.time()-start_time, 2)}s")

                    # Create 2x2 grid preview PNG for gallery
                    try:
                        quad_paths = [os.path.join(pic_dir, f"{filename}-{i:04d}.png") for i in range(1, 5)]
                        if all(os.path.exists(p) for p in quad_paths):
                            imgs = [Image.open(p) for p in quad_paths]
                            thumb_w, thumb_h = 480, 360
                            thumbs = [img.resize((thumb_w, thumb_h), Image.LANCZOS) for img in imgs]
                            grid = Image.new('RGB', (thumb_w * 2, thumb_h * 2))
                            grid.paste(thumbs[0], (0, 0))
                            grid.paste(thumbs[1], (thumb_w, 0))
                            grid.paste(thumbs[2], (0, thumb_h))
                            grid.paste(thumbs[3], (thumb_w, thumb_h))
                            preview_path = os.path.join(video_final_dir, f"{filename}.png")
                            grid.save(preview_path, quality=80)
                            print(f"(process_picture) Grid preview: {os.path.getsize(preview_path)//1024}KB")
                    except Exception as e:
                        print(f"(process_picture) Grid preview failed: {e}")

                    # Step 2: Create GIF
                    self.green_led_on(0.3)
                    print(f"(process_picture) Creating GIF for {filename}")
                    start_time = time.time()
                    self.create_gif()
                    print(f"(process_picture) GIF: {round(time.time()-start_time, 2)}s")

                    gif_path = os.path.join(video_final_dir, f"{filename}.gif")
                    if not os.path.exists(gif_path) or os.path.getsize(gif_path) == 0:
                        raise Exception(f"GIF not created: {gif_path}")

                    self.green_led_on(0.8)
                    print(f"(process_picture) Complete: {filename}")

                break  # Success

            except Exception as e:
                retry_count += 1
                print(f"(process_picture) Error ({retry_count}/{max_retries}): {e}")
                if retry_count >= max_retries:
                    print(f"(process_picture) Max retries for {filename}")

        # Auto-upload if enabled
        if config.get("auto_upload") == "ON" and self.internet_status:
            try:
                self.upload_to_google_drive()
            except Exception as e:
                print(f"(process_picture) Upload error: {e}")

        # Cleanup
        if not config.get("raws", True):
            self.cleanup()
        self.led_off()

        # No panel to close — process_picture doesn't open a panel
        # The interrupt flag is cleared so the capture loop continues

        self.interrupt = False
        print("(process_picture) Done")

    def create_gif(self):
        """Create an animated GIF from cropped quadrant images."""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with open(os.path.join(self.pic_dir, "input.txt"), "w") as f:
                    for i in range(1, 5):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{self.filename}-{i:04}.png')}'\n")
                    for i in range(3, 0, -1):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{self.filename}-{i:04}.png')}'\n")

                self.gif_path = os.path.join(self.video_final_dir, f"{self.filename}.gif")
                gif_command = f'ffmpeg -hide_banner -loglevel error -r {config["gif_framerate"]} -f concat -safe 0 -i {os.path.join(self.pic_dir, "input.txt")} -vf "fps={config["gif_framerate"]}" -y -c:v gif -loop {config["loop_count"]} {self.gif_path}'
                print(f"(create_gif) {gif_command}")
                subprocess.run(gif_command, shell=True, check=True)

                if not os.path.exists(self.gif_path) or os.path.getsize(self.gif_path) == 0:
                    raise Exception("GIF file was not created or is empty")

                # Copy to USB if available
                self.usb_path = check_usb_drives()
                if self.usb_path:
                    os.makedirs(self.usb_path + "/PIMSLO", exist_ok=True)
                    shutil.copy2(self.gif_path, self.usb_path + "/PIMSLO")
                    for i in range(1, 5):
                        src = os.path.join(self.pic_dir, f"{self.filename}-{i:04}.png")
                        if os.path.exists(src):
                            shutil.copy2(src, self.usb_path + "/PIMSLO")
                    print("(create_gif) Copied to USB")
                return  # Success

            except Exception as e:
                print(f"(create_gif) Error (attempt {attempt+1}/{max_retries}): {e}")
                time.sleep(1)


if __name__ == '__main__':
    try:
        if SIMULATE:
            print("[SIMULATION MODE] Starting PIMSLO GUI without hardware")
        else:
            print("Running PIMSLO Application")
            subprocess.Popen(['pkill', 'libcamera-vid']).wait()
            subprocess.Popen(['pkill', 'libcamera-still']).wait()
            subprocess.Popen(['pkill', 'ffmpeg']).wait()
        pimslo = PIMSLO()
        pimslo.run()
    except KeyboardInterrupt:
        print("CTRL+C Pressed (Keyboard Interrupt)")
        if not SIMULATE:
            subprocess.Popen(['pkill', 'libcamera-vid']).wait()
            subprocess.Popen(['pkill', 'libcamera-still']).wait()
            subprocess.Popen(['pkill', 'ffmpeg']).wait()
        print("Exiting...")
        sys.exit(0)
