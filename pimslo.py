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
from guizero import App, Text, Window, Picture, PushButton, Box, ListBox, ButtonGroup, utilities, Slider, CheckBox, yesno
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
        "photo_number": 1, "raws": True, "auto_upload": "ON"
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
            os.popen("DISPLAY=:0 xset dpms 90 90 90").read()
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
        
        self.app = App(title="PIMSLO", bg="black", width=1280, height=960)
        if not SIMULATE:
            # Make application fullscreen and remove the cursor
            self.app.tk.attributes("-fullscreen", True)
            self.app.tk.config(cursor="none")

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
        print("Setup Complete")
    
    # Function to create the filename
    def create_filename(self):
        photo_number = read_and_increment_photo_number(self.config)
        self.filename = f"{self.hostname}{photo_number:06}"
        print("Generated Filename:", self.filename)
        
    def show_clearbtn(self):
        self.clear_btn_1.show()
        self.clear_btn_2.show()
        self.clear_btn_3.show()
        self.clear_btn_4.show()
        self.clear_btn_5.show()

    def hide_clearbtn(self):
        self.clear_btn_1.hide()
        self.clear_btn_2.hide()
        self.clear_btn_3.hide()
        self.clear_btn_4.hide()
        self.clear_btn_5.hide()

    def error_clearbtn(self):
        self.clear_btn_1.bg = "red"
        self.clear_btn_2.bg = "red"
        self.clear_btn_3.bg = "red"
        self.clear_btn_4.bg = "red"
        self.clear_btn_5.bg = "red"
    def reset_clearbtn(self):
        self.clear_btn_1.bg = "black"
        self.clear_btn_2.bg = "black"
        self.clear_btn_3.bg = "black"
        self.clear_btn_4.bg = "black"
        self.clear_btn_5.bg = "black"
        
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
            print("(brightness_ctrl) ADC not available, brightness control disabled")
            return
        if self.brightness_ctrl_state == False:
            self.brightness_ctrl_state = True
        else:
            self.brightness_ctrl_state = False
            self.brightness_button.text = "Brightness:OFF"

    def analog_ctrl(self):
        if not self.has_adc:
            print("(analog_ctrl) ADC not available, analog gain control disabled")
            return
        if self.analog_ctrl_state == False:
            self.analog_ctrl_state = True
        else:
            self.analog_ctrl_state = False
            self.analog_gain_button.text="Analog Gain:OFF"
        
    def initialize_main_menu(self):
        print("(initialize_main_menu)Initialize Main Menu")

        # Spacer at the top
        top_spacer = Box(self.app, align="top", height=20)

        # Create the top menu bar
        self.top_menu = Box(self.app, align="top", layout="grid")

        self.photo = GPIO.input(17)
        
        if(not self.photo):
            self.photo_button = PushButton(self.top_menu, text="Photo", grid=[
                                           1, 1], width=10, height=2)
            self.photo_button.text_color = "black"
            self.photo_button.bg = "white"
            self.video_button = PushButton(self.top_menu, text="Video", grid=[
                                           2, 1], width=10, height=2)
            self.video_button.text_color = "white"
            self.video_button.bg = "black"
        else:
            self.photo_button = PushButton(self.top_menu, text="Photo", grid=[
                                           1, 1], width=10, height=2)
            self.photo_button.text_color = "white"
            self.photo_button.bg = "black"
            self.video_button = PushButton(self.top_menu, text="Video", grid=[
                                           2, 1], width=10, height=2)
            self.video_button.text_color = "black"
            self.video_button.bg = "white"
            
        if self.has_adc:
            self.analog_gain_button = PushButton(self.top_menu, text="Analog Gain:OFF", command=self.analog_ctrl, grid=[3, 1], width=15, height=2)
            self.analog_gain_button.text_color = "white"
            self.brightness_button = PushButton(self.top_menu, text="Brightness:OFF", command=self.brightness_ctrl, grid=[4, 1], width=15, height=2)
            self.brightness_button.text_color = "white"
        else:
            self.analog_gain_button = PushButton(self.top_menu, text="ADC N/A", command=None, grid=[3, 1], width=15, height=2)
            self.analog_gain_button.text_color = "gray"
            self.brightness_button = PushButton(self.top_menu, text="ADC N/A", command=None, grid=[4, 1], width=15, height=2)
            self.brightness_button.text_color = "gray"
        self.wifi_status_button = PushButton(self.top_menu, text="Wifi", grid=[5, 1], width=12, height=2)
        self.wifi_status_button.text_color = "white"
        self.battery = PushButton(self.top_menu, text=get_battery(), grid=[6, 1], width=13, height=2)
        self.battery.text_color = "white"

        # Create the main camera preview area
        self.preview_area = Box(self.app, layout="grid",
                                width="fill", height="fill", align="left")
        top_spacer = Box(self.preview_area, grid=[1, 0], height=50, width=0)
        left_spacer = Box(self.preview_area, grid=[0, 0], width=30, height=0)
        # Spacers
        right_spacer = Box(self.app, align="right", width=20)
        
        # Side buttons (Color, Blank, Random, Gallery, Settings)
        self.side_buttons = Box(self.app, align="right", layout="grid")
        
        self.button_1 = PushButton(self.side_buttons, image="./assets/imgs/red-0.png", command=self.shutter_enable, grid=[
                                    1, 0], width=10, height=2)
        
        self.button_1.text_color = "black"
        self.button_1.bg = "black"
        self.button_2 = PushButton(self.side_buttons, text="Color", command=self.color_btn_function, grid=[1, 1], width=10, height=2)
        self.button_2.text_color = "white"
        self.button_3 = PushButton(self.side_buttons, text="Gallery", command=self.gallery_btn_function, grid=[1, 2], width=10, height=3)
        self.button_3.text_color = "white"
        self.button_4 = PushButton(self.side_buttons, text="Sync", command=self.sync_btn_function, grid=[1, 3], width=10, height=2)
        self.button_4.text_color = "white"
        self.button_5 = PushButton(self.side_buttons, text="Image Config", command=self.image_config_btn_function, grid=[1, 4], width=10, height=2)
        self.button_5.text_color = "white"
        self.button_6 = PushButton(self.side_buttons, text="Settings",
                                   command=self.settings_btn_function, grid=[1, 5], width=10, height=3)
        self.button_6.text_color = "white"
        
        # Start the I2C device retry mechanism
        self.device_retry_thread = threading.Thread(target=self.retry_i2c_devices, daemon=True)
        self.device_retry_thread.start()

    def show_buttons(self):
        self.button_1.show()
        self.button_2.show()
        self.button_3.show()
        self.button_4.show()
        self.button_5.show()
        self.button_6.show()
        
    def hide_buttons(self):
        self.button_1.hide()
        self.button_2.hide()
        self.button_3.hide()
        self.button_4.hide()
        self.button_5.hide()
        self.button_6.hide()
        
    def shutter_enable(self):
        with interrupt_lock:
            self.interrupt = True
            self.shutter = True
        if(self.button_1.image != "./assets/imgs/red-100.png"):
            self.button_1.image = "./assets/imgs/red-100.png"      
        self.interrupt = False
        
    def color_btn_function(self):
        print("(initialize_color_settings) Initialize Color Settings")
        with interrupt_lock:
            self.interrupt = True
            self.color_window = True
        
        self.hide_buttons()
        
        if hasattr(self, 'saturation_checkbox'):
            self.title.show()
            self.saturation_checkbox.show()
            self.contrast_checkbox.show()
            self.sharpness_checkbox.show()
            self.close_color_btn.show()
            
            if(self.saturation_state):
                self.saturation_slider.show()
                self.saturation_checkbox.value = 1
            if(self.contrast_state):
                self.contrast_slider.show()
                self.contrast_checkbox.value = 1
            if(self.sharpness_state):
                self.sharpness_slider.show()
                self.sharpness_checkbox.value = 1

        else:
            self.title = PushButton(self.side_buttons, text="Color", grid=[
                                    1, 0], width=10, height=3)
            self.title.text_color = "white"
            self.saturation_checkbox = CheckBox(self.side_buttons, text="Saturation",
                                    command=lambda: self.toggle_slider(self.saturation_checkbox), grid=[1, 1], width=10, height=3)
            self.saturation_checkbox.text_color = "white"
            self.contrast_checkbox = CheckBox(self.side_buttons, text="Contrast",
                                    command=lambda: self.toggle_slider(self.contrast_checkbox), grid=[1, 2], width=10, height=3)
            self.contrast_checkbox.text_color = "white"
            self.sharpness_checkbox = CheckBox(self.side_buttons, text="Sharpness", grid=[
                                    1, 3], command=lambda: self.toggle_slider(self.sharpness_checkbox), width=10, height=3)
            self.sharpness_checkbox.text_color = "white"
            self.close_color_btn = PushButton(self.side_buttons, text=" X ", grid=[
                                    1, 4], width=10, height=5, command=self.close_color)
            self.close_color_btn.text_color = "white"
            
            self.saturation_slider = Slider(
                self.side_buttons, start=0, end=32, grid=[0, 1], align="left", visible=False, width=200, height=40)
            self.saturation_slider.value = 1  # setting a default value
            self.saturation_slider.text_color = "white"
            self.saturation_slider.bg = "black"
            
            self.contrast_slider = Slider(
                self.side_buttons, start=0, end=32, grid=[0, 2], align="left", visible=False, width=200, height=40)
            self.contrast_slider.value = 1  # setting a default value
            self.contrast_slider.text_color = "white"
            self.contrast_slider.bg = "black"

            self.sharpness_slider = Slider(
                self.side_buttons, start=0, end=16, grid=[0, 3], align="left", visible=False, width=200, height=40)
            self.sharpness_slider.value = 1  # setting a default value
            self.sharpness_slider.text_color = "white"
            self.sharpness_slider.bg = "black"


    def toggle_slider(self, checkbox):
        # Determine which checkbox was toggled and set the corresponding state variable
        if checkbox == self.saturation_checkbox:
            self.saturation_state = checkbox.value
            self.saturation_slider.visible = checkbox.value
            if self.saturation_slider.visible:
                self.saturation_slider.show()
            else:
                self.saturation_slider.hide()
        elif checkbox == self.contrast_checkbox:
            self.contrast_state = checkbox.value
            self.contrast_slider.visible = checkbox.value
            if self.contrast_slider.visible:
                self.contrast_slider.show()
            else:
                self.contrast_slider.hide()
        elif checkbox == self.sharpness_checkbox:
            self.sharpness_state = checkbox.value
            self.sharpness_slider.visible = checkbox.value
            if self.sharpness_slider.visible:
                self.sharpness_slider.show()
            else:
                self.sharpness_slider.hide()

    def close_color(self):
        # Destroy the settings window
        self.title.hide()
        self.saturation_checkbox.hide()
        self.contrast_checkbox.hide()
        self.sharpness_checkbox.hide()
        self.close_color_btn.hide()
        self.saturation_slider.hide()
        self.contrast_slider.hide()
        self.sharpness_slider.hide()
        
        self.show_buttons()
        self.interrupt = False
        self.color_window = False
    
    def sync_btn_function(self):
        print("(sync_btn_function) Initialize Sync Settings")
        with interrupt_lock:
            self.interrupt = True
            self.sync = True

        self.hide_buttons()
        
        self.photo_button.hide()
        self.video_button.hide()
        self.analog_gain_button.hide()
        self.brightness_button.hide()
        self.wifi_status_button.hide()

        self.clear_btn_1 = PushButton(self.top_menu, text="", grid=[
                                1, 1], width=10, height=2)
        self.clear_btn_2 = PushButton(self.top_menu, text="", grid=[
                                2, 1], width=10, height=2)
        self.clear_btn_3 = PushButton(self.top_menu, text="", grid=[
                                3, 1], width=15, height=2)
        self.clear_btn_4 = PushButton(self.top_menu, text="", grid=[
            4, 1], width=15, height=2)
        self.clear_btn_5 = PushButton(self.top_menu, text="", grid=[
                                5, 1], width=12, height=2)
        self.reset_clearbtn()
        
        gif_count = len(glob.glob(os.path.join(
            self.video_final_dir, "**", "*.gif"), recursive=True))
        mp4_count = len(glob.glob(os.path.join(
            self.video_final_dir, "**", "*.mp4"), recursive=True))
        self.file_count = str(gif_count + mp4_count)
        
        self.sync_title = PushButton(self.side_buttons, text="SYNC", grid=[
                                1, 0], width=10, height=3)
        self.sync_title.text_color = "white"
        
        self.box1 = Box(self.side_buttons, layout="grid", 
                        grid=[0, 0])
        self.box2 = Box(self.side_buttons, layout="grid",
                        grid=[0, 1])
        self.box3 = Box(self.side_buttons, layout="grid",
                        grid=[0, 2])
        self.box4 = Box(self.side_buttons, layout="grid",
                        grid=[0, 3])
        
        self.detail_text = Text(self.box1, text=self.file_count + " total items to Sync", grid=[
            0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
        self.detail_text.text_color = "black"
        
        
        if(self.file_count != "0"):
            self.usb_btn = PushButton(self.side_buttons, text="USB", grid=[
                1, 1], width=10, height=4, command=self.sync_usb)
            self.usb_btn.text_color = "white"
            self.rclone_btn = PushButton(self.side_buttons, text="Rclone", grid=[
                                    1, 2], width=10, height=4, command=self.sync_rclone)
            self.rclone_btn.text_color = "white"
            self.format_btn = PushButton(self.side_buttons, text="MP4+GIF", grid=[
                1, 3], width=10, height=3, command=self.format_exports)
            self.format_btn.text_color = "white"
            self.usb_text = Text(self.box2, text="Sync PIMSLO with connected USB", grid=[
                                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.usb_text.text_color = "black"
            self.rclone_text = Text(self.box3, text="Sync PIMSLO to Google Drive", grid=[
                                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.rclone_text.text_color = "black"
            self.format_text = Text(self.box4, text="Create Both MP4s and GIFs", grid=[
                                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.format_text.text_color = "black"
        else:
            self.usb_btn = PushButton(self.side_buttons, text="-", grid=[
                1, 1], width=10, height=4)
            self.usb_btn.text_color = "white"
            self.rclone_btn = PushButton(self.side_buttons, text="-", grid=[
                                    1, 2], width=10, height=4)
            self.rclone_btn.text_color = "white"
            self.format_btn = PushButton(self.side_buttons, text="-", grid=[
                1, 3], width=10, height=3)
            self.format_btn.text_color = "white"
            self.usb_text = Text(self.box2, text="Add Photos to Enable Sync", grid=[
                                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.usb_text.text_color = "black"
            self.rclone_text = Text(self.box3, text="Add Photos to Enable Sync", grid=[
                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.rclone_text.text_color = "black"
            self.format_text = Text(self.box4, text="", grid=[
                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.format_text.text_color = "black"
        self.close_sync_btn = PushButton(self.side_buttons, text=" X ", grid=[
            1, 4], width=10, height=2, command=self.close_sync)
        self.close_sync_btn.text_color = "white"

    def close_sync(self):
        # Destroy the settings window
        self.sync_title.destroy()
        self.usb_btn.destroy()
        self.rclone_btn.destroy()
        self.format_btn.destroy()
        self.close_sync_btn.destroy()
        self.box1.destroy()
        self.box2.destroy()
        self.box3.destroy()
        self.box4.destroy()
        self.clear_btn_1.destroy()
        self.clear_btn_2.destroy()
        self.clear_btn_3.destroy()
        self.clear_btn_4.destroy()
        self.clear_btn_5.destroy()

        self.show_buttons()
        self.photo_button.show()
        self.video_button.show()
        self.analog_gain_button.show()
        self.brightness_button.show()
        self.wifi_status_button.show()
        self.interrupt = False
        self.sync = False

    def gallery_btn_function(self):
        with interrupt_lock:
            self.interrupt = True
            self.gallery = True
            
        self.hide_buttons()
        
        self.photo_button.hide()
        self.video_button.hide()
        self.analog_gain_button.hide()
        self.brightness_button.hide()
        self.wifi_status_button.hide()
        
        # Step 1: Create the gallery_title
        if hasattr(self, 'gallery_title'):
            self.gallery_title.show()
            self.previous_btn.show()
            self.next_btn.show()
            self.delete_btn.show()
            self.delete_all_btn.show()
            self.close_gallery_btn.show()
            self.show_clearbtn()
        else:
            self.clear_btn_1 = PushButton(self.top_menu, text="", grid=[
                                  1, 1], width=10, height=2)
            self.clear_btn_2 = PushButton(self.top_menu, text="", grid=[
                                    2, 1], width=10, height=2)
            self.clear_btn_3 = PushButton(self.top_menu, text="", grid=[
                3, 1], width=15, height=2)
            self.clear_btn_4 = PushButton(self.top_menu, text="", grid=[
                4, 1], width=15, height=2)
            self.clear_btn_5 = PushButton(self.top_menu, text="", grid=[
                                    5, 1], width=12, height=2)
            
            self.gallery_title = PushButton(self.side_buttons, text="Gallery", grid=[
                                    1, 0], width=10, height=2)
            self.gallery_title.text_color = "white"

            self.previous_btn = PushButton(self.side_buttons, text="Previous", grid=[
                1, 1], width=10, height=2, command=self.previous_file)
            self.previous_btn.text_color = "white"

            self.next_btn = PushButton(self.side_buttons, text="Next", grid=[
                1, 2], width=10, height=2, command=self.next_file)
            self.next_btn.text_color = "white"

            self.delete_btn = PushButton(self.side_buttons, text="Delete", grid=[
                1, 3], width=10, height=2, command=self.delete_file)
            self.delete_btn.text_color = "white"

            self.delete_all_btn = PushButton(self.side_buttons, text="Delete All", grid=[
                                    1, 4], width=10, height=2, command=self.confirm_delete)
            self.delete_all_btn.text_color = "white"

            self.close_gallery_btn = PushButton(self.side_buttons, text=" X ", grid=[
                1, 5], width=10, height=2, command=self.close_gallery)
            self.close_gallery_btn.text_color = "white"

        # Step 2: Display the loading message
        self.loading_box = Box(self.preview_area, layout="grid",
                          width="fill", grid=[1, 0], align="left")
        self.loading_text = Text(self.loading_box, grid=[1, 0], text="Loading Gallery...", color="white", size=24)
        self.loading_text.text_color = "white"
        
        # List only .mp4 and .gif files in the directory
        self.files = [f for f in os.listdir(self.video_final_dir) if os.path.isfile(os.path.join(self.video_final_dir, f)) and f.lower().endswith(('.gif'))]
        # Sort the files in descending order based on the extracted number
        self.files.sort(key=extract_number, reverse=True)
        
        self.app.update()
        
        # Create a list to track valid files
        valid_files = []
        
        for file in self.files:
            try:
                # GIF files are assumed to be valid
                valid_files.append(file.split(".")[0])
            except Exception as e:
                print(f"(gallery_btn_function) Error processing {file}: {e}")
                # Skip this file
                continue
        
        # Update the files list to only include valid files
        self.files = valid_files

        # Step 3: Hide the loading message after previews are generated
        self.loading_text.hide()
        self.loading_box.hide()
        self.app.update()
        
        if self.files:
            self.file_listbox = ListBox(self.preview_area, items=self.files, grid=[1, 1], width=175, height=310,
            command=self.show_preview
            )
            self.file_listbox.text_color = "white"

            # Set the value of file_listbox to the first file
            self.file_listbox.value = self.file_listbox.items[0]
            self.current_file_index = 0
            self.show_preview(self.file_listbox.value)
        else:
            self.no_files_text = Text(self.preview_area, text="No files found", color="gray",
                                      size=18, grid=[1, 1])
            self.file_listbox = None
        
            
    def close_gallery(self):
        self.gallery_title.hide()
        self.previous_btn.hide()
        self.next_btn.hide()
        self.delete_btn.hide()
        self.delete_all_btn.hide()
        self.close_gallery_btn.hide()
        # Destroy the listbox and loading box to avoid ghost artifacts
        if hasattr(self, 'file_listbox') and self.file_listbox is not None:
            self.file_listbox.destroy()
            del self.file_listbox
        if hasattr(self, 'no_files_text'):
            self.no_files_text.destroy()
            del self.no_files_text
        if hasattr(self, 'loading_box'):
            self.loading_box.destroy()
            del self.loading_box
        if hasattr(self, 'preview_picture') and self.preview_picture:
            try:
                self.preview_picture.destroy()
            except Exception:
                pass
            self.preview_picture = None
        self.hide_clearbtn()
        
        # Destroy the gallery window
        self.show_buttons()
        self.photo_button.show()
        self.video_button.show()
        self.analog_gain_button.show()
        self.brightness_button.show()
        self.wifi_status_button.show()
        self.interrupt = False
        self.gallery = False
        
    def image_config_btn_function(self):
        with interrupt_lock:
            self.interrupt = True
            self.image_config = True

        self.hide_buttons()

        self.photo_button.hide()
        self.video_button.hide()
        self.analog_gain_button.hide()
        self.brightness_button.hide()
        self.wifi_status_button.hide()
        
        if hasattr(self, 'image_config_title'):
            self.image_config_title.show()
            self.show_clearbtn()
            self.parralax_strength_btn.show()
            self.resolution_btn.show()
            self.loop_btn.show()
            self.framerate_btn.show()
            self.format_btn.show()
            self.close_image_config_btn.show()
        else:
            self.clear_btn_1 = PushButton(self.top_menu, text="", grid=[
                1, 1], width=10, height=2)
            self.clear_btn_2 = PushButton(self.top_menu, text="", grid=[
                2, 1], width=10, height=2)
            self.clear_btn_3 = PushButton(self.top_menu, text="", grid=[
                3, 1], width=15, height=2)
            self.clear_btn_4 = PushButton(self.top_menu, text="", grid=[
                4, 1], width=15, height=2)
            self.clear_btn_5 = PushButton(self.top_menu, text="", grid=[
                5, 1], width=12, height=2)

            self.image_config_title = PushButton(self.side_buttons, text="Image Config", grid=[
                1, 1], width=10, height=2)
            self.image_config_title.text_color = "black"
            self.image_config_title.bg = "white"
            self.parralax_strength_btn = PushButton(self.side_buttons, text="Parallax", grid=[
                1, 2], width=10, height=2, command=self.parralax_strength_fnc)
            self.parralax_strength_btn.text_color = "white"
            self.resolution_btn = PushButton(self.side_buttons, text="Resolution", grid=[
                1, 3], width=10, height=2, command=self.resolution_fnc)
            self.resolution_btn.text_color = "white"
            self.loop_btn = PushButton(self.side_buttons, text="Loop", grid=[
                1, 4], width=10, height=2, command=self.loop_fnc)
            self.loop_btn.text_color = "white"
            self.framerate_btn = PushButton(self.side_buttons, text="Framerate", grid=[
                1, 5], width=10, height=2, command=self.framerate_fnc)
            self.framerate_btn.text_color = "white"
            self.format_btn = PushButton(self.side_buttons, text="Auto Upload", grid=[
                1, 6], width=10, height=2, command=self.format_fnc)
            self.format_btn.text_color = "white"
            self.close_image_config_btn = PushButton(self.side_buttons, text="X", grid=[
                1, 7], width=10, height=1, command=self.close_image_config_window)
            self.close_image_config_btn.text_color = "white"
            self.parralax_strength_box = Box(self.preview_area, grid=[
                1, 1], width="fill", height="fill", align="left")
            self.resolution_box = Box(self.preview_area, grid=[
                                      1, 1], width="fill", height="fill", align="left")
            self.loop_box = Box(self.preview_area, grid=[
                1, 1], width="300", height="300", align="left")
            self.framerate_box = Box(self.preview_area, grid=[
                1, 1], width="500", height="300", align="left")
            self.format_box = Box(self.preview_area, grid=[
                1, 1], width="500", height="300", align="left")
                        # Add spacers after the resolution_box to ensure it stays centered
            self.right_spacer = Box(self.preview_area, grid=[2, 1], width="fill", align="right")
            self.bottom_spacer = Box(self.preview_area, grid=[1, 2], height="fill", align="bottom")
            self.update_settings_box_styles("")

    def update_button_styles(self, active_btn):
        # List of all buttons
        all_buttons = [self.parralax_strength_btn, self.resolution_btn, self.loop_btn, self.framerate_btn, self.format_btn, self.image_config_title]

        # Update the style of the other buttons
        for btn in all_buttons:
            if btn != active_btn:
                btn.text_color = "white"
                btn.bg = "black"
            else:
                active_btn.text_color = "black"
                active_btn.bg = "white"
    
    def update_settings_box_styles(self, active_box):
        # List of all buttons
        all_boxes = [self.format_box, self.parralax_strength_box,
                       self.resolution_box, self.framerate_box, self.loop_box]

        # Update the style of the other buttons
        for box in all_boxes:
            if box != active_box:
                box.hide()
            else:
                box.show()
        if hasattr(self, 'framerate_label'):
            self.framerate_label.hide()
        if hasattr(self, 'resolution_options'):
            self.resolution_options.hide()
        if hasattr(self, 'loop_count_label'):
            self.loop_count_label.hide()
        if hasattr(self, 'parralax_strength_options'):
            self.parralax_strength_options.hide()
    
    def parralax_strength_settings(self):
        config["parralax_strength"]= self.parralax_strength_options.value
        self.parralax_strength_options.selected = config["parralax_strength"]
        self.parralax_strength_text.value = f"Parralax Strength: {self.parralax_strength_options.value_text}"
        return

    # Your individual functions then become much simpler:
    def parralax_strength_fnc(self):
        self.update_button_styles(self.parralax_strength_btn)
        self.update_settings_box_styles(self.parralax_strength_box)
        if hasattr(self, 'parralax_strength_text'):
            self.parralax_strength_box.show()
            self.parralax_strength_text.show()
            self.parralax_strength_options.show()
        else:
            self.parralax_strength_text = Text(self.parralax_strength_box, text="Parralax Strength", grid=[
                                          0, 0], size=20, font="Arial", color="white", bg="black", align="top")
            self.parralax_strength_text.text_color = "white"
            self.parralax_strength_options = ButtonGroup(self.parralax_strength_box, options=["None","Low","Normal", "High"], grid=[
                1, 1], selected=config["parralax_strength"], horizontal=True, command=self.parralax_strength_settings, align="left")
            self.parralax_strength_options.text_size = 15
            self.parralax_strength_text.value = f"Parralax Strength: {self.parralax_strength_options.value_text}"
            self.parralax_strength_options.text_color = "white"
            self.parralax_strength_text.text_color = "white"
        
    def resolution_fnc(self):
        self.update_button_styles(self.resolution_btn)
        self.update_settings_box_styles(self.resolution_box)
        if hasattr(self, 'resolution_text'):
            self.resolution_box.show()
            self.resolution_text.show()
            self.resolution_options.show()
        else:
            # Resolution Title
            self.resolution_text = Text(self.resolution_box, text="Resolution", grid=[
                                        0, 0], size=20, font="Arial", color="white", bg="black", align="top")
            # Resolution ButtonGroup Options
            if config["resolution"][1] == 1080:
                self.res_option = "1080p"
            elif config["resolution"][1] == 720:
                self.res_option = "720p"
            else:
                self.res_option = "1080p"
            self.resolution_options = ButtonGroup(self.resolution_box, options=[["1080p", "1080p"], ["720p", "720p"]], grid=[
                1, 1], selected=self.res_option, horizontal=True, command=self.resolution_settings, align="left")
            self.resolution_options.text_size = 15
            self.resolution_options.text_color = "white"
            self.resolution_text.value = f"Resolution: {self.resolution_options.value_text}"

    def loop_fnc(self):
        self.update_button_styles(self.loop_btn)
        self.update_settings_box_styles(self.loop_box)
        if hasattr(self, 'loop_text'):
            self.loop_box.show()
            self.loop_text.show()
            self.loop_count_minus_btn.show()
            self.loop_count_label.show()
            self.loop_count_plus_btn.show()
        else:
            # Loop Count Settings
            self.loop_text = Text(self.loop_box, text="Loop Count:", grid=[
                0, 0], size=20, font="Arial", color="white", bg="black", align="top")
            self.loop_text.text_color = "white"
            # Minus and Plus buttons for loop count
            self.loop_count_minus_btn = PushButton(self.loop_box, text="-", grid=[0,1], width="fill", command=self.decrease_loop_count, align="left")
            self.loop_count_minus_btn.text_color = "black"
            self.loop_count_minus_btn.bg = "white"
            self.loop_count_label = Text(self.loop_box, text="  " + str(config["loop_count"]) + "  ", grid=[1,1], size=18, font="Arial", color="white", bg="black", align="left")
            self.loop_count_label.text_color = "white"
            self.loop_count_plus_btn = PushButton(
                self.loop_box, text="+", grid=[1, 2], width="fill", command=self.increase_loop_count, align="left")
            self.loop_count_plus_btn.text_color = "black"
            self.loop_count_plus_btn.bg = "white"

    def framerate_fnc(self):
        self.update_button_styles(self.framerate_btn)
        self.update_settings_box_styles(self.framerate_box)
        if hasattr(self, 'framerate_text_box'):
            self.framerate_box.show()
            self.framerate_text_box.show()
            self.framerate_minus_btn.show()
            self.framerate_label.show()
            self.framerate_plus_btn.show()
        else:
            # Framerate Settings
            self.framerate_text_box = Text(self.framerate_box, text="Framerate:", grid=[0,0], size=20, font="Arial", color="white", bg="black", align="top")
            self.framerate_text_box.text_color = "white"
            # Minus and Plus buttons for framerate
            self.framerate_minus_btn = PushButton(
                self.framerate_box, text="-", grid=[0, 1], width="fill", command=self.decrease_framerate, align="left")
            self.framerate_minus_btn.text_color = "black"
            self.framerate_minus_btn.bg = "white"
            self.framerate_label = Text(self.framerate_box, text="  "+str(config["gif_framerate"]) + "  ", grid=[
                                        1, 1], size=18, font="Arial", color="white", bg="black", align="left")
            self.framerate_label.text_color = "white"
            self.framerate_plus_btn = PushButton(
                self.framerate_box, text="+", grid=[1, 2], width="fill", command=self.increase_framerate, align="left")
            self.framerate_plus_btn.text_color = "black"
            self.framerate_plus_btn.bg = "white"

    def format_fnc(self):
        self.update_button_styles(self.format_btn)
        self.update_settings_box_styles(self.format_box)
        if hasattr(self, 'format_text'):
            self.format_box.show()
            self.format_text.show()
            self.format_options.show()
        else:
            # Format Title
            self.format_text = Text(self.format_box, text="Auto Upload", grid=[
                0, 0], size=20, font="Arial", color="white", bg="black")
            self.format_text.text_color = "white"
            # Resolution ButtonGroup Options
            if config["format"] == "gif":
                self.format_option = "gif"
            elif config["format"] == "mp4":
                self.format_option = "mp4"
            else:
                self.format_option = "gif"
            self.format_options = ButtonGroup(self.format_box, options=["gif", "mp4"], grid=[
                1, 9], selected=self.format_option, horizontal=True, command=self.format_settings)
            self.format_options.text_size = 16
            self.format_options.text_color = "white"
            self.format_text.value = f"Auto Upload: {self.format_options.value_text}"
            self.format_text.text_color = "white"
            
    def close_image_config_window(self):
        self.image_config_title.hide()
        self.hide_clearbtn()
        self.parralax_strength_btn.hide()
        self.resolution_btn.hide()
        self.loop_btn.hide()
        self.framerate_btn.hide()
        self.format_btn.hide()
        self.close_image_config_btn.hide()
        self.format_box.hide()
        self.parralax_strength_box.hide()
        self.resolution_box.hide()
        self.framerate_box.hide()
        self.format_box.hide()
        if hasattr(self, 'framerate_label'):
            self.framerate_label.hide()
            self.framerate_text_box.hide()
            self.framerate_minus_btn.hide()
            self.framerate_plus_btn.hide()
        if hasattr(self, 'resolution_options'):
            self.resolution_options.hide()
            self.resolution_text.hide()
        if hasattr(self, 'loop_count_label'):
            self.loop_count_label.hide()
            self.loop_text.hide()
            self.loop_count_minus_btn.hide()
            self.loop_count_plus_btn.hide()
        if hasattr(self, 'format_options'):
            self.format_text.hide()
            self.format_options.hide()
        if hasattr(self, 'parralax_strength_text'):
            self.parralax_strength_text.hide()
            self.parralax_strength_options.hide()
        self.update_button_styles(self.image_config_title)

        self.show_buttons()
        self.photo_button.show()
        self.video_button.show()
        self.analog_gain_button.show()
        self.brightness_button.show()
        self.wifi_status_button.show()
        self.interrupt = False
        self.image_config = True

        save_file(PIMSLO_CONFIG_FILE, config)
        
    def confirm_delete(self):
        if yesno("Confirm Delete", "Are you sure you want to delete all files?"):
            self.delete_all_files()
            
    def delete_all_files(self):
        rm_command = "rm -rf " + self.video_final_dir + "/*"
        subprocess.run(rm_command, shell=True, check=True)
        print("(delete_all_files) All files deletes")
        self.files = []
        if self.file_listbox:
            self.file_listbox.hide()
        if hasattr(self, 'preview_picture') and self.preview_picture:
            self.preview_picture.hide()
        self.app.update()

    def delete_file(self):
        if not yesno("Confirm Delete", "Are you sure you want to delete this file?"):
            return
        # Delete the selected file and update the list
        if self.file_listbox and self.file_listbox.value:
            try:
                # Assumes file is a gif
                file_path = os.path.join(self.video_final_dir, self.file_listbox.value)
                
                # Also delete the preview PNG if it exists
                preview_path = os.path.splitext(file_path)[0] + ".png"
                if os.path.exists(preview_path):
                    print(f"(delete_file) deleting PREVIEW PNG file: {preview_path}")
                    os.remove(preview_path)

                # delete the mp4 version if it exists
                mp4_path = os.path.splitext(file_path)[0] + ".mp4"
                if os.path.exists(mp4_path):
                    print(f"(delete_file) deleting MP4 file: {mp4_path}")
                    os.remove(mp4_path)
                

                # clean up the folder with the filename in /home/pi/Pictures/raw/ 
                filename = os.path.splitext(self.file_listbox.value)[0]
                print(f"(delete_file) file folder name: {filename}")

                raw_folder = os.path.join("/home/pi/Pictures/raw", filename)
                if os.path.exists(raw_folder):
                    print(f"(delete_file) deleting PICTURE raw folder: {raw_folder}")
                    shutil.rmtree(raw_folder)

                # clean up the folder with the filename in /home/pi/Pictures/originals/
                originals_folder = os.path.join("/home/pi/Pictures/originals", filename)
                if os.path.exists(originals_folder):
                    print(f"(delete_file) deleting PICTURE originals folder: {originals_folder}")
                    shutil.rmtree(originals_folder)

                # clean up the folder with the filename in /home/pi/Videos/raw/
                video_raw_folder = os.path.join("/home/pi/Videos/raw", filename)
                if os.path.exists(video_raw_folder):
                    print(f"(delete_file) deleting VIDEO raw folder: {video_raw_folder}")
                    shutil.rmtree(video_raw_folder)

                # Delete the main file
                os.remove(file_path + ".gif")
                print(f"(delete_file) deleting GIF file: {file_path + '.gif'}")
                self.file_listbox.remove(self.file_listbox.value)
                
                if self.current_file_index > 0:
                    self.current_file_index -= 1
                    self.previous_file()
                    
                print(f"(delete_file) Successfully deleted {self.file_listbox.value}")
            except Exception as e:
                print(f"(delete_file) Error deleting file: {e}")

    def next_file(self, skip_count=1):
        # Navigate to the next file in the list, skipping 'skip_count' files
        if hasattr(self, 'file_listbox') and self.file_listbox and self.file_listbox.items:
            self.current_file_index = (self.current_file_index + skip_count) % len(self.file_listbox.items)
            if os.path.getsize(self.video_final_dir + "/" + self.file_listbox.items[self.current_file_index] + ".gif") == 0:
                print("(next_file)Skipping Empty File", self.file_listbox.items[self.current_file_index])
                self.next_file()
            else:
                self.file_listbox.value = self.file_listbox.items[self.current_file_index]
                self.scroll_listbox_to_current_index()
                self.show_preview(self.file_listbox.value)
            
    def previous_file(self, skip_count=1):
        # Navigate to the previous file in the list, skipping 'skip_count' files
        if hasattr(self, 'file_listbox') and self.file_listbox and self.file_listbox.items:
            self.current_file_index = (self.current_file_index - skip_count) % len(self.file_listbox.items)
            if os.path.getsize(self.video_final_dir + "/" + self.file_listbox.items[self.current_file_index] + ".gif") == 0:
                print("(previous_file)Skipping Empty File", self.file_listbox.items[self.current_file_index])
                self.previous_file(skip_count)
            else:
                self.file_listbox.value = self.file_listbox.items[self.current_file_index]
                self.scroll_listbox_to_current_index()
                self.show_preview(self.file_listbox.value)

    def scroll_listbox_to_current_index(self):
        if hasattr(self, 'file_listbox') and self.file_listbox and self.file_listbox.items:
            # Calculate the position to scroll to
            position = self.current_file_index / len(self.file_listbox.items)
            # Scroll the ListBox to the calculated position
            listbox_widget = self.file_listbox._listbox.tk
            # Scroll the ListBox to the calculated position
            listbox_widget.yview_moveto(position)
            
    def play_video(self, file_name):
        # Extract the file extension from the file_name
        _, file_extension = os.path.splitext(file_name)

        # Check if the file extension is '.mp4'
        if file_extension.lower() == '.mp4':
            try:
                # Play the video using an external player (vlc for Raspberry Pi)
                video_path = os.path.join(self.video_final_dir, file_name)
                
                # First check if the file is valid
                probe_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", video_path]
                result = subprocess.run(probe_cmd, capture_output=True, text=True)
                
                if result.returncode == 0:
                    subprocess.Popen(["vlc", "--play-and-exit", "--no-video-title-show", "--fullscreen", "--qt-minimal-view", video_path])
                else:
                    print(f"(play_video) File {file_name} is corrupted. Cannot play.")
            except Exception as e:
                print(f"(play_video) Error playing video {file_name}: {e}")
        else:
            print(f"(play_video) File {file_name} is not an MP4 video. Skipping.")
            return
    
    def show_preview(self, file_name):
        # base_name = os.path.splitext(file_name)[0]
        png_preview = os.path.join(self.video_final_dir, file_name + ".png")
        gif_preview = os.path.join(self.video_final_dir, file_name + ".gif")


        # Destroy existing preview, if it exists
        if hasattr(self, 'preview_picture'):
            try:
                self.preview_picture.destroy()
            except ValueError:
                pass
            except AttributeError:
                pass
            finally:
                self.preview_picture = None

        # Function to check if file exists and is not empty
        def file_exists_and_not_empty(file_path):
            return os.path.exists(file_path) and os.path.getsize(file_path) > 0

        # Determine which preview to use
        if file_exists_and_not_empty(gif_preview):
            preview_path = gif_preview
        elif file_exists_and_not_empty(png_preview):
            preview_path = png_preview
        else:
            print(f"(show_preview)ERROR: Preview file for {file_name} is missing or empty")
            preview_path = None

        if preview_path:
            try:
                self.preview_picture = PushButton(
                    self.preview_area, image=preview_path, width=450, height=300, grid=[2, 1])
                self.preview_picture.command = lambda: self.play_video(file_name)
            except utilities.GUIZeroException as e:
                # Handle the exception if the image cannot be loaded
                print(f"Error loading image: {e}")
                if hasattr(self, 'preview_picture'):
                    try:
                        self.preview_picture.destroy()
                    except ValueError:
                        pass
                    except AttributeError:
                        pass
                    finally:
                        self.preview_picture = None
        self.app.update()

    def start_wifi_window(self):
        self.wifi_window = Window(self.app, bg="black", height=300,
                width=350, layout="grid", title="WIFI SETTINGS")
        Text(self.wifi_window, color="white", grid=[
                0, 0], text="SETUP YOUR PIMSLO\n", size=15)
        Text(self.wifi_window, color="white", grid=[
            0, 2], text="1. Connect to PIMSLO in \n your wifi settings\n PW: pimslo123", size=15)
        Text(self.wifi_window, color="white", grid=[
            0, 3], text=f"2. Go to http://{self.hostname.lower()}.local \nin your browser", size=15)
        Text(self.wifi_window, color="white", grid=[
            0, 4], text="USER: admin", size=15)
        Text(self.wifi_window, color="white", grid=[
            0, 5], text="PW: pimslo", size=15)
        Text(self.wifi_window, color="white", grid=[
            0, 6], text="3.Plug in Wifi Adapter \nto Connect to the Internet", size=15)

    def wifi_settings(self):
        if hasattr(self, 'wifi_window'):
            if (self.wifi_window == None):
                self.start_wifi_window()
            else:
                self.wifi_window.hide()
                time.sleep(0.5)
                self.wifi_window.show()
                self.wifi_window.focus()
        else:
            self.start_wifi_window()

        
    def settings_btn_function(self):
        with interrupt_lock:
            self.interrupt = True
            self.settings = True
            
        self.hide_buttons()
        
        self.photo_button.hide()
        self.video_button.hide()
        self.analog_gain_button.hide()
        self.brightness_button.hide()
        self.wifi_status_button.hide()
        
        if hasattr(self, 'settings_title'):
            self.settings_title.show()
            self.about_btn.show()
            self.reset_btn.show()
            self.restart_btn.show()
            self.wifi_btn.show()
            self.close_settings_btn.show()
            self.clear_btn_1.show()
            self.clear_btn_2.show()
            self.clear_btn_3.show()
            self.clear_btn_4.show()
            self.box1.show()
            self.box2.show()
            self.box3.show()
            self.box4.show()
            self.about_text.show()
            self.reset_text.show()
            self.restart_text.show()
            self.wifi_text.show()
        else:
            self.clear_btn_1 = PushButton(self.top_menu, text="", grid=[
                                  1, 1], width=10, height=2)
            self.clear_btn_2 = PushButton(self.top_menu, text="", grid=[
                                    2, 1], width=10, height=2)
            self.clear_btn_3 = PushButton(self.top_menu, text="", grid=[
                                    3, 1], width=15, height=2)
            self.clear_btn_4 = PushButton(self.top_menu, text="", grid=[
                4, 1], width=15, height=2)
            self.settings_title = PushButton(self.side_buttons, text="Settings", grid=[
                                    1, 0], width=10, height=2)
            self.settings_title.text_color = "white"
            self.about_btn = PushButton(self.side_buttons, text="About", grid=[
                1, 1], width=10, height=2)
            self.about_btn.text_color = "white"
            self.reset_btn = PushButton(self.side_buttons, text="Reset", grid=[
                1, 2], width=10, height=2, command=self.reset_config)
            self.reset_btn.text_color = "white"
            self.restart_btn = PushButton(self.side_buttons, text="Restart", grid=[
                1, 3], width=10, height=2, command=self.restart_app)
            self.restart_btn.text_color = "white"
            self.wifi_btn = PushButton(self.side_buttons, text="Wi-Fi", grid=[
                                    1, 4], width=10, height=2, command=self.wifi_settings)
            self.wifi_btn.text_color = "white"
            self.close_settings_btn = PushButton(self.side_buttons, text=" X ", grid=[
                1, 5], width=10, height=3, command=self.close_settings)
            self.close_settings_btn.text_color = "white"
            
            self.box1 = Box(self.side_buttons, layout="grid", 
                            grid=[0, 1])
            self.box2 = Box(self.side_buttons, layout="grid",
                            grid=[0, 2])
            self.box3 = Box(self.side_buttons, layout="grid",
                            grid=[0, 3])
            self.box4 = Box(self.side_buttons, layout="grid",
                            grid=[0, 4])
            
            self.about_text = Text(self.box1, text="NIMSLO, but a Pi, aka PIMSLO", grid=[
                0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.about_text.text_color = "black"
            
            self.reset_text = Text(self.box2, text="Reset The Config", grid=[
                                 0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.reset_text.text_color = "black"
            
            self.restart_text = Text(self.box3, text="Restart PIMSLO", grid=[
                                 0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.restart_text.text_color = "black"
            
            self.wifi_text = Text(self.box4, text="Click for Wifi Settings", grid=[
                                 0, 0], size=13, align="right", font="Arial", color="black", bg="white", width=40, height=2)
            self.wifi_text.text_color = "black"

    def close_settings(self):
        self.settings_title.hide()
        self.about_btn.hide()
        self.reset_btn.hide()
        self.restart_btn.hide()
        self.wifi_btn.hide()
        self.close_settings_btn.hide()
        self.clear_btn_1.hide()
        self.clear_btn_2.hide()
        self.clear_btn_3.hide()
        self.clear_btn_4.hide()
        self.box1.hide()
        self.box2.hide()
        self.box3.hide()
        self.box4.hide()
        self.about_text.hide()
        self.reset_text.hide()
        self.restart_text.hide()
        self.wifi_text.hide()
        if hasattr(self, 'wifi_window'):
            self.wifi_window = None
        
        # Destroy the gallery window
        self.show_buttons()
        self.photo_button.show()
        self.video_button.show()
        self.analog_gain_button.show()
        self.brightness_button.show()
        self.wifi_status_button.show()
        self.interrupt = False
        self.settings = False
        
    # This can be outside of the main function
    def decrease_framerate(self):
        if config["gif_framerate"] > 1:  # Ensuring it doesn't go below 1 or whatever minimum you like
            config["gif_framerate"] -= 1
            self.framerate_label.value = "  " + str(config["gif_framerate"]) + "  "

    def increase_framerate(self):
        config["gif_framerate"] += 1
        self.framerate_label.value = "  " + str(config["gif_framerate"]) + "  "

    def decrease_loop_count(self):
        if config["loop_count"] > 1:  # Ensuring it doesn't go below 1 or whatever minimum you like
            config["loop_count"] -= 1
            self.loop_count_label.value = "  " + str(config["loop_count"]) + "  "

    def increase_loop_count(self):
        config["loop_count"] += 1
        self.loop_count_label.value = "  " + str(config["loop_count"])+ "  "
    
    def start_wifi_details_window(self):
        self.wifi_details_window = Window(self.app, bg="black", height=300,
                width=250, layout="grid", title="WIFI DETAILS")
        Text(self.wifi_details_window, color="white", grid=[
            0, 1], text=f"SSID:{self.ssid}\n", size=15)
        Text(self.wifi_details_window, color="white", grid=[
            0, 2], text=f"HOST:{self.host}\n", size=15)
        Text(self.wifi_details_window, color="white", grid=[
            0, 3], text=f"IP:{self.ip_address}\n", size=15)
        
    def show_wifi_details(self):
        if hasattr(self, 'wifi_details_window'):
            if (self.wifi_details_window == None):
                self.start_wifi_details_window()
                
            else:
                self.wifi_details_window.hide()
                time.sleep(0.5)
                self.wifi_details_window.show()
                self.wifi_details_window.focus()
        else:
            self.start_wifi_details_window()

    def wifi_check(self):
        if SIMULATE:
            self.wifi_status = True
            self.internet_status = False
            self.host = "PIMSLO-SIM"
            self.ip_address = "127.0.0.1"
            self.ssid = "Simulation"
            self.app.after(0, lambda: setattr(self.wifi_status_button, 'text', 'Wifi: SIM'))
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
                    self.wifi_status_button = PushButton(self.top_menu, text="Wifi: ON", grid=[5, 1], width=12, height=2, command=None)
                    self.wifi_status_button.text_color = "white"
                except IndexError:
                    self.wifi_status = False
                    print(
                    f'(wifi_check) HOTSPOT DISABLED ❌')
                    self.wifi_status_button = PushButton(self.top_menu, text="Wifi: OFF", grid=[5, 1], width=12, height=2, command=None)
                    self.wifi_status_button.text_color = "white"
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
                # Check the state of the switch
                if (not interrupted):
                    previous_photo = self.photo
                    self.photo = GPIO.input(17)
                    if (previous_photo != self.photo):
                        if (not self.photo):
                            self.photo_button = PushButton(self.top_menu, text="Photo", grid=[
                                1, 1], width=10, height=2)
                            self.photo_button.text_color = "black"
                            self.photo_button.bg = "white"
                            self.video_button = PushButton(self.top_menu, text="Video", grid=[
                                2, 1], width=10, height=2)
                            self.video_button.text_color = "white"
                            self.video_button.bg = "black"
                        else:
                            self.photo_button = PushButton(self.top_menu, text="Photo", grid=[
                                1, 1], width=10, height=2)
                            self.photo_button.text_color = "white"
                            self.photo_button.bg = "black"
                            self.video_button = PushButton(self.top_menu, text="Video", grid=[
                                2, 1], width=10, height=2)
                            self.video_button.text_color = "black"
                            self.video_button.bg = "white"
                time.sleep(1.25)
        except KeyboardInterrupt:
            if(bool(self.config["raws"]) == False):
                GPIO.cleanup()
            
    def usb_settings(self):
        self.format_options.value = self.format_option
        self._usb_option = self.usb_options.value
        return

    def format_settings(self):
        if self.format_options.value == "gif":
            self.config["format"] = "gif"
        elif self.format_options.value == "mp4":
            self.config["format"] = "mp4"
        else:
            # Handle invalid option here
            pass
        # Update resolution settings in GUI
        self.format_text.value = f"Auto Upload: {self.format_options.value}"
        
    def resolution_settings(self):
        self.resolution_options.value = self.res_option
        if self.resolution_options.value == "1080p":
            self.config["resolution"] = [1920, 1080]
        elif self.resolution_options.value == "720p":
            self.config["resolution"] = [1280, 720]
        else:
            # Handle invalid option here
            pass
        
        # Update resolution settings in GUI
        self.resolution_text.value = f"Resolution: {self.resolution_options.value}"
        #TODO: Someway to trigger the preview to restart with new resolution settings
    
    def format_exports(self):
        current_count = 0
        detail_text_backup = self.detail_text.value
        usb_text_backup = self.usb_text.value
        rclone_text_backup = self.rclone_text.value
        format_text_backup = self.format_text.value
        self.detail_text.value = ""
        self.usb_text.value = ""
        self.rclone_text.value = ""
        self.format_text.value = ""
        self.detail_text.value = "GIF+MP4 SYNC"
        self.usb_text.value = "Please Wait..."
        self.app.update()
        self.clear_btn_1.bg = "white"
        time.sleep(1)
        # List all files in the directory
        files = os.listdir(self.video_final_dir)

        # Create sets for existing gif and mp4 files
        gif_files = set(f for f in files if f.endswith('.gif'))
        mp4_files = set(f for f in files if f.endswith('.mp4'))
        print(f"(format_exports) GIF Files:{len(gif_files)}")
        print(f"(format_exports) MP4 Files:{len(mp4_files)}")
        total_files = len(gif_files) + len(mp4_files)
        self.usb_text.value = "Syncing..."
        self.clear_btn_2.bg = "white"
        self.app.update()

        quit_format_exports = False

        # Iterate over gif files to ensure mp4 version exists
        for gif in gif_files:
            if quit_format_exports:
                break

            base_name = os.path.splitext(gif)[0]
            mp4_version = base_name + ".mp4"
            self.clear_btn_3.bg = "white"
            current_count += 1
            self.usb_text.value = f"{current_count}/{total_files}:{mp4_version}"
            self.app.update()

            if mp4_version not in mp4_files:
                input_path = os.path.join(self.video_final_dir, gif)
                output_path = os.path.join(self.video_final_dir, mp4_version)

                retry_count = 0
                max_retries = 3
                skip_file = False

                while retry_count < max_retries and not skip_file:
                    try:
                        # Convert gif to mp4
                        result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-stream_loop", "9", "-i", input_path,
                                                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", output_path], capture_output=True, text=True)

                        if result.returncode != 0:
                            raise Exception(f"Error converting {gif} to MP4: {result.stderr}")

                        mp4_files.add(mp4_version)
                        self.clear_btn_3.bg = "black"
                        self.app.update()
                        break

                    except Exception as e:
                        retry_count += 1
                        print(f"(format_exports) Error: {str(e)}")
                        error_window = Window(
                            self.app, title="Error", height=200, width=400)
                        error_text = Text(error_window, text=f"Error converting {gif} to MP4: {str(e)}\nRetrying {retry_count}/{max_retries}", size=14)
                        quit_button = PushButton(error_window, text="QUIT", command=lambda: setattr(self, 'quit_format_exports', True))
                        skip_button = PushButton(
                            error_window, text="SKIP", command=lambda: setattr(self, 'skip_file', True))
                        error_window.show()
                        time.sleep(1.5)
                        error_window.destroy()

                if quit_format_exports or (retry_count >= max_retries and not skip_file):
                    print(
                        "(format_exports) Maximum retries reached for " + input_path, " Moving onto the next file")
                    continue

        self.clear_btn_3.bg = "white"

        if not quit_format_exports:
            # Iterate over mp4 files to ensure gif version exists
            for mp4 in mp4_files:
                if quit_format_exports:
                    break

                base_name = os.path.splitext(mp4)[0]
                gif_version = base_name + ".gif"
                self.clear_btn_4.bg = "white"
                current_count += 1
                self.usb_text.value = f"{current_count}/{total_files}:{mp4_version}"
                self.app.update()

                if gif_version not in gif_files:
                    input_path = os.path.join(self.video_final_dir, mp4)
                    output_path = os.path.join(self.video_final_dir, gif_version)

                    retry_count = 0
                    max_retries = 3
                    skip_file = False

                    while retry_count < max_retries and not skip_file:
                        try:
                            # Convert mp4 to gif
                            result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error",
                                                    "-i", input_path, output_path], capture_output=True, text=True)

                            if result.returncode != 0:
                                raise Exception(f"Error converting {mp4} to GIF: {result.stderr}")

                            gif_files.add(gif_version)
                            self.clear_btn_4.bg = "black"
                            self.app.update()
                            break

                        except Exception as e:
                            retry_count += 1
                            print(f"(format_exports) Error: {str(e)}")
                            error_window = Window(
                                self.app, title="Error", height=200, width=400)
                            error_text = Text(error_window, text=f"Error converting {mp4} to GIF: {str(e)}\nRetrying {retry_count}/{max_retries}", size=14)
                            quit_button = PushButton(error_window, text="QUIT", command=lambda: setattr(self, 'quit_format_exports', True))
                            skip_button = PushButton(error_window, text="SKIP", command=lambda: setattr(self, 'skip_file', True))
                            error_window.show()
                            time.sleep(1.5)
                            error_window.destroy()

                    if quit_format_exports or (retry_count >= max_retries and not skip_file):
                        print(
                            "(format_exports) Maximum retries reached for " + input_path, " Moving onto the next file")
                        continue

        # Update the file count and detail text
        gif_count = len(glob.glob(os.path.join(self.video_final_dir, "**", "*.gif"), recursive=True))
        mp4_count = len(glob.glob(os.path.join(self.video_final_dir, "**", "*.mp4"), recursive=True))
        self.file_count = str(gif_count + mp4_count)
        
        self.clear_btn_4.bg = "white"
        self.clear_btn_5.bg = "white"
        self.usb_text.value = "Success!"
        self.app.update()
        time.sleep(2)
        self.detail_text.value = self.file_count + " total items to Sync"
        self.usb_text.value = usb_text_backup
        self.rclone_text.value = rclone_text_backup
        self.format_text.value = format_text_backup
        self.reset_clearbtn()
        self.app.update()
        time.sleep(0.25)
        return
        

    def sync_usb(self):
        current_count = 0
        detail_text_backup = self.detail_text.value
        usb_text_backup = self.usb_text.value
        rclone_text_backup = self.rclone_text.value
        format_text_backup = self.format_text.value

        self.detail_text.value = ""
        self.usb_text.value = ""
        self.rclone_text.value = ""
        self.format_text.value = ""
        self.detail_text.value = "Syncing USB Images"
        self.usb_text.value = "Please Wait"
        self.app.update()
        time.sleep(1)
        self.clear_btn_1.bg = "white"
        self.usb_path = check_usb_drives()
        if (self.usb_path):
            self.detail_text.value = "USB Drive Found"
            self.app.update()
            os.makedirs(self.usb_path + "/PIMSLO", exist_ok=True)
            self.clear_btn_2.bg = "white"
            self.usb_text.value = "Syncing..."
            self.app.update()
            time.sleep(1)
            # Modified to only sync gif and mp4 files
            sync_usb_func = Popen(['rsync', '-avzP', '--update', '--append',
                                '--include=*.gif', '--include=*.mp4', '--exclude=*',
                                self.video_final_dir+"/",  self.usb_path + "/PIMSLO/"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

            # Process output in real-time
            for line in iter(sync_usb_func.stdout.readline, ""):
                print(line, end='')  # Optionally print rsync output to console
                match_current_file = re.search(r'final/[A-Za-z0-9]+\.(gif|mp4)', line)

                if match_current_file:
                    current_count += 1
                    current_file = match_current_file.group().replace("final/", "")
                    print(f"Processing:{current_file}")
                    self.usb_text.value = f"{current_count}/{self.file_count}:{current_file}"
                    self.clear_btn_4.bg = "white"
                    self.app.update()
                    time.sleep(1)
                self.clear_btn_4.bg = "black"
                self.app.update()

            # should run over all folders in /home/pi/Pictures/raw
            for folder_name in os.listdir(self.pic_dir_path):
                folder_path = os.path.join(self.pic_dir_path, folder_name)
                if os.path.exists(folder_path):
                    files_in_current_folder = os.listdir(folder_path)
                    found_old_convention = -1
                    try:
                        found_old_convention = files_in_current_folder.index("0001.png")
                    except ValueError:
                        pass

                    if found_old_convention > 0:
                        for i in range(1, 5):
                            # rename the file to {folder_name}-{i:04}.png
                            print(f"Renaming {os.path.join(folder_path, f'{i:04}.png')} to {os.path.join(folder_path, f'{folder_name}-{i:04}.png')}")
                            os.rename(os.path.join(folder_path, f"{i:04}.png"), os.path.join(folder_path, f"{folder_name}-{i:04}.png"))
                    # then copy the files to /home/pi/USB/PIMSLO
                    for i in range(1, 5):
                        if os.path.exists(os.path.join(folder_path, f"{folder_name}-{i:04}.png")):
                            print(f"Copying {os.path.join(folder_path, f'{folder_name}-{i:04}.png')} to {self.usb_path + '/PIMSLO'}")
                            shutil.copy2(os.path.join(folder_path, f"{folder_name}-{i:04}.png"), self.usb_path + "/PIMSLO")

            # Handle errors
            error_message = sync_usb_func.stderr.read()
            if error_message:
                print("Error:", error_message)
                self.rclone_text.value = f"{error_message}"
                self.app.update()
            sync_usb_func.wait()
            time.sleep(1)

            self.clear_btn_4.bg = "white"
            self.clear_btn_5.bg = "white"
            self.usb_text.value = "Success!"
            self.app.update()
            time.sleep(2)
        else:
            print("Hiding USB Window")
            self.usb_text.value = "No USB Drive Found"
            self.error_clearbtn()
            self.app.update()
            time.sleep(1)
            print("No USB Drive Found")

        self.detail_text.value = detail_text_backup
        self.usb_text.value = usb_text_backup
        self.rclone_text.value = rclone_text_backup
        self.format_text.value = format_text_backup
        self.reset_clearbtn()
        self.app.update()
        time.sleep(0.25)
        return


    def sync_rclone(self):
        print("(upload_images) Sync Images Button Pressed")
        current_count = 0
        detail_text_backup = self.detail_text.value
        usb_text_backup = self.usb_text.value
        rclone_text_backup = self.rclone_text.value
        format_text_backup = self.format_text.value
        self.detail_text.value = ""
        self.usb_text.value = ""
        self.rclone_text.value = ""
        self.format_text.value = ""
        self.detail_text.value = "RClone Sync"
        self.usb_text.value = "Please Wait"
        self.rclone_text.text_color = "red"
        self.app.update()
        time.sleep(1)
        
        self.clear_btn_1.bg = "white"
        print("(sync_rclone)Checking for Internet Connection")
        if self.internet_status == True:
            print("(sync_rclone)Internet Connection Found")
            self.wifi_error = False
            self.clear_btn_1.bg = "white"
            self.app.update()
        else:
            self.error_clearbtn()
            self.app.update()
            print("(sync_rclone)No Internet Connection Found")
            self.rclone_text.value = "ERROR:No Internet Connection"
            self.wifi_error = True
            self.app.update()
            time.sleep(1)
            self.rclone_text.value = "Connect via config server & try again"
            self.app.update()
            time.sleep(2)
            self.rclone_text.value = "Returning to Main Window"
            self.app.update()
            time.sleep(2)
            print("(sync_rclone)Hiding Upload Window")
            self.detail_text.value = detail_text_backup
            self.usb_text.value = usb_text_backup
            self.rclone_text.value = rclone_text_backup
            self.rclone_text.text_color = "black"
            self.format_text.value = format_text_backup
            self.reset_clearbtn()
            self.app.update()
            return

        time.sleep(1)

        self.detail_text.value = "Uploading, please wait..."
        self.app.update()

        # Check to see if drive is mounted
        if path.ismount(self.drive_location):
            date_str = datetime.datetime.now().strftime('%Y%m%d')
            # Check if the directory exists
            if not path.exists(str(self.drive_location) + date_str):
                # If it doesn't exist, create it using POpen
                Popen(['mkdir', str(self.drive_location) + date_str])

            # Modified to only sync gif and mp4 files
            upload_recording_command = ['rsync', '-avzP', '--update', '--append',
                                        '--include=*.gif', '--include=*.mp4', '--exclude=*',
                                        self.video_final_dir,  str(self.drive_location) + "/"]

            print("Upload Image(s) Command: " + ' '.join(upload_recording_command))
            self.clear_btn_2.bg = "white"
            self.clear_btn_3.bg = "white"
            self.app.update()

            upload_recording_func = Popen(
                upload_recording_command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

            # Process output in real-time
            for line in iter(upload_recording_func.stdout.readline, ""):
                print(line, end='')  # Optionally print rsync output to console

                match_current_file = re.search(
                    r'final/[A-Za-z0-9]+\.(gif|mp4)', line)

                if match_current_file:
                    current_count += 1
                    current_file = match_current_file.group().replace("final/", "")
                    print(f"Processing:{current_file}")
                    self.usb_text.value = f"{current_count}/{self.file_count}:{current_file}"
                    self.clear_btn_4.bg = "white"
                    self.app.update()
                    time.sleep(0.5)
                self.clear_btn_4.bg = "black"
                self.app.update()

            # Handle errors
            error_message = upload_recording_func.stderr.read()
            if error_message:
                print("Error:", error_message)
                self.rclone_text.value = f"{error_message}"
                self.app.update()
            upload_recording_func.wait()
            time.sleep(2)
            current_count = 0
        else:
            print("No Drive Mounted, Please Mount Drive")
            self.error_clearbtn()
            self.rclone_text.value = "ERROR:No Drive Mounted"
            self.app.update()
            time.sleep(1)
            self.rclone_text.value = "Fix via config server and try again"
            self.app.update()
            time.sleep(1)
            self.rclone_text.value = "Returning to Main Window"
            self.app.update()
            time.sleep(2)
            print("Hiding Upload Window")
            self.detail_text.value = detail_text_backup
            self.usb_text.value = usb_text_backup
            self.rclone_text.value = rclone_text_backup
            self.rclone_text.text_color = "black"
            self.format_text.value = format_text_backup
            self.reset_clearbtn()
            self.app.update()
            return
        self.clear_btn_4.bg = "white"
        self.clear_btn_5.bg = "white"
        self.usb_text.value = "Upload Finished!"
        self.app.update()
        time.sleep(1)
        self.usb_text.value = "Returning to Main Window"
        self.app.update()
        time.sleep(2)
        self.detail_text.value = detail_text_backup
        self.usb_text.value = usb_text_backup
        self.rclone_text.value = rclone_text_backup
        self.rclone_text.text_color = "black"
        self.format_text.value = format_text_backup
        self.reset_clearbtn()
        self.app.update()
        return

    def update_battery_text(self):
        time.sleep(5)
        while True:
            if SIMULATE:
                self.battery.text = "BAT: 75% SIM"
            else:
                self.battery.text = get_battery()
            time.sleep(5)

    def check_wifi(self):
        print("Checking Wifi Connectivity...")
        self.interrupt = False
        global IP_ADDR
        # Pull all the Network Information
        gw = popen("ip -4 route show default").read().split()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((gw[2], 0))
            IP_ADDR = str(s.getsockname()[0])
            self.gateway = gw[2]
            self.host = socket.gethostname()
            self.ssid = popen("iwgetid -r").read()
            self.wifi_error = False
            print("Wifi Connected!")
        except IndexError:
            self.wifi_error = True
            print("Wifi Issues, Reset WIFI with Access Point")

    def run_with_timeout(self, func, timeout):
        p = Process(target=func)
        p.start()
        p.join(timeout)
        if p.is_alive():
            p.terminate()  # Terminate the process
            p.join()       # Wait for the process to terminate
            return False   # Indicate that the process was terminated
        return True        # Indicate successful completion
    
    def autofocus_wrapper(self):
        return self.picam2.autofocus_cycle()
    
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
        self.picam2 = Picamera2()
        print("(pic_preview) Picam2 Initialized")
        print("(pic_preview) Picam2 Configuration:")
        # print(json.dumps(self.picam2.sensor_modes, indent=4))
        window_height = 350
        window_width = 630
        preview_config = self.picam2.create_preview_configuration(
            main={"size": (1920, 1080), "format": "YUV420"},
            queue=False
        )
        preview_config["transform"] = libcamera.Transform(hflip=1, vflip=1)
        self.picam2.configure(preview_config)

        self.picam2.start_preview(Preview.QTGL, x=30, y=120,
                                width=window_width, height=window_height)
        self.picam2.start()

        while(True):
            print("(pic_preview) Preview Loop")
            self.red_led_on()
            ctrls = Controls(self.picam2)
            time.sleep(1)
            # Command to get the window ID
            get_window_id_command = ['xdotool', 'search', '--name', 'QtGlPreview']
            self.window_id = get_window_id(get_window_id_command)
            print("(pic_preview) WindowID", self.window_id)
            # Check if window ID was found
            with interrupt_lock:
                    interrupted = self.interrupt
            if self.window_id and not interrupted:
                # Move the window
                subprocess.Popen(
                    ['xdotool', 'windowmove', self.window_id, '30', '120'])
                # Activate the window
                subprocess.Popen(['xdotool', 'windowactivate', self.window_id])
            else:
                print("(pic_preview) Window ID not found")
            
            while(1):
                time.sleep(0.25)
                self.create_filename()
                self.setup_directories()
                self.button_1.image = "./assets/imgs/red-0.png"
                self.button_1.command = lambda: self.shutter_enable
                self.shutter = False
                self.allow_capture = True
                error = False
                time.sleep(0.25)
                self.pic_path = os.path.join(self.pic_dir, "captured.png")
                print("(pic_preview):", self.pic_path)
                self.count = 0
                count_limit = 8
                self.minimized = False
                if self.has_rotary_encoder:
                    self.current_value = (int(self.encoder.position))
                    self.previous_value = self.current_value
                else:
                    self.current_value = 0
                    self.previous_value = 0

                # holds here until rotary is rotated or button on screen is pressed
                while(self.rotary_encoder_full_revolution() == False):
                    # Check if window ID was found
                    with interrupt_lock:
                        interrupted = self.interrupt
                    if self.window_id:
                        if not interrupted:
                            self.count += 1
                            if (self.count >= count_limit):
                                self.count = 0
                            if(self.count % 2 == 1):
                                # Adjust the Size, Move the WIndow, and Activate the Window
                                subprocess.Popen(
                                    ['xdotool', 'windowsize', self.window_id, str(window_width), str(window_height)])
                                time.sleep(0.25)
                                subprocess.Popen(
                                    ['xdotool', 'windowmove', self.window_id, '30', '120'])
                                time.sleep(0.25)
                                subprocess.Popen(
                                    ['xdotool', 'windowactivate', self.window_id])
                                self.minimized = False
                        elif self.color_window:
                            self.count = self.count + 1
                            if (self.count >= 3):
                                # Adjust the Size
                                subprocess.Popen(
                                    ['xdotool', 'windowsize', self.window_id, str((2*window_width)/3), str((2*window_height)/2)])
                                # Move the window
                                subprocess.Popen(
                                    ['xdotool', 'windowmove', self.window_id, '30', '120'])
                                # Activate the window
                                subprocess.Popen(
                                    ['xdotool', 'windowactivate', self.window_id])
                                self.count = 0
                        elif interrupted:
                            if(self.minimized == False):
                                self.count = 0
                                subprocess.Popen(
                                    ['xdotool', 'windowminimize', self.window_id])
                                self.minimized = True
                        if(self.analog_ctrl_state and self.has_adc):
                            analogue_gain = convert_exposure(self.chan0.voltage)
                            ctrls.AnalogueGain = analogue_gain
                            self.analog_gain_button.text = "Analog Gain:" + \
                                str(analogue_gain)
                        else:
                            ctrls.AnalogueGain = 5
                        if(self.brightness_ctrl_state and self.has_adc):
                            brightness = convert_brightness(self.chan1.voltage)
                            ctrls.Brightness = brightness
                            self.brightness_button.text = "Brightness:" + str(brightness)
                        else:
                            ctrls.Brightness = 0
                        if(self.saturation_state):
                            ctrls.Saturation = self.saturation_slider.value
                        else:
                            if hasattr(ctrls, 'Saturation'):
                                ctrls.Saturation = 1
                        if(self.contrast_state):
                            ctrls.Contrast = self.contrast_slider.value
                        else:
                            if hasattr(ctrls, 'Contrast'):
                                ctrls.Contrast = 1
                        if(self.sharpness_state):
                            ctrls.Sharpness = self.sharpness_slider.value
                        else:
                            if hasattr(ctrls, 'Sharpness'):
                                ctrls.Sharpness = 1
                        if 'AfMode' not in self.picam2.camera_controls:
                            print("SKIPPED (no AF available)")
                        else:
                            ctrls.AfMode = libcamera.controls.AfModeEnum.Continuous
                            ctrls.AfSpeed = libcamera.controls.AfSpeedEnum.Fast
                        controls_thread = threading.Thread(
                            target=self.controls_wrapper, args=(ctrls,))
                        controls_thread.start()
                        controls_thread.join(timeout=3)
                        if controls_thread.is_alive():
                            print(f"(pic_preview):Controls did not complete in time")
                        error = False
                    elif error == False:
                        print("(pic_preview) Cannot find Window ID or Window is not valid or in an Interrupt")
                        error = True
                self.button_1.command = lambda: None
                print("(pic_preview) Rotary encoder triggered. Sending input to subprocess...")
                start_time = time.time()
                captured_image = self.capture_wrapper()
                end_time = time.time()
                capture_time = end_time - start_time
               # format capture time to 2 decimal places
                capture_time = round(capture_time, 2)
                print(f"(pic_preview) Capture time: {capture_time} seconds")
                subprocess.Popen(
                    ['xdotool', 'windowminimize', self.window_id])
                self.process_picture(captured_image)
                time.sleep(1.5)

    def _sim_pic_preview(self):
        """Simulation mode: show viewfinder image, wait for shutter, generate test image."""
        from guizero import Picture as GuiPicture

        preview_path = os.path.join(os.path.dirname(__file__), 'assets', 'sim_preview.png')
        self.sim_preview_pic = GuiPicture(self.preview_area, image=preview_path,
                                          width=630, height=350, grid=[1, 1])

        while True:
            time.sleep(0.5)
            self.create_filename()
            self.setup_directories()
            self.app.after(0, lambda: self._sim_set_shutter_ready())
            self.shutter = False
            self.allow_capture = True
            self.current_value = 0
            self.previous_value = 0

            while not self.shutter:
                time.sleep(0.25)
                # Hide preview when panels are open, show when back to main
                with interrupt_lock:
                    interrupted = self.interrupt
                if hasattr(self, 'sim_preview_pic'):
                    if interrupted and not self.shutter:
                        self.app.after(0, lambda: self.sim_preview_pic.hide())
                    else:
                        self.app.after(0, lambda: self.sim_preview_pic.show())

            self.allow_capture = False
            self.app.after(0, lambda: self._sim_set_shutter_active())
            self.app.after(0, lambda: self.sim_preview_pic.hide())
            test_image = generate_test_image()
            self.process_picture(test_image)
            # After processing, show the preview again
            if hasattr(self, 'sim_preview_pic'):
                self.app.after(0, lambda: self.sim_preview_pic.show())
            time.sleep(1)

    def _sim_set_shutter_ready(self):
        """Set shutter button to ready state (thread-safe)."""
        self.button_1.image = "./assets/imgs/red-0.png"
        self.button_1.command = lambda: self.shutter_enable()

    def _sim_set_shutter_active(self):
        """Set shutter button to active state (thread-safe)."""
        self.button_1.image = "./assets/imgs/red-100.png"
        self.button_1.command = lambda: None

    def run(self):
        self.initialize_main_menu()
        self.battery_thread = threading.Thread(target=self.update_battery_text, daemon=True)
        self.battery_thread.start()
        self.preview_picture_thread = threading.Thread(target=self.pic_preview, daemon=True)
        self.preview_picture_thread.start()
        self.gpio_thread = threading.Thread(target=self.gpio_switch, daemon=True)
        self.gpio_thread.start()
        self.wifi_thread = threading.Thread(target=self.wifi_check, daemon=True)
        self.wifi_thread.start()
        self.app.display()
                
    def kill_recording(self):
        print("Killing Recording...")
        if self.video_process:
            print("Video Process Found...")
            self.video_process.terminate()  # Send a termination signal to the process
            self.video_process.wait()       # Wait for the process to finish
        subprocess.Popen(['pkill', 'libcamera-vid']).wait()
        self.led_off()
        return

    def kill_still(self):
        print("Killing Pictures...")
        if self.video_process:
            print("Picture Process Found...")
            self.video_process.terminate()  # Send a termination signal to the process
            self.video_process.wait()       # Wait for the process to finish
        subprocess.Popen(['pkill', 'libcamera-still']).wait()
        self.led_off()
        return
            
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
                    self.app.after(0, self.update_adc_buttons)
                except Exception as e:
                    print(f"(retry_i2c_devices) ADC still not available: {e}")
    
    def update_adc_buttons(self):
        """Update the ADC-related buttons when ADC becomes available"""
        if self.has_adc:
            self.analog_gain_button.text = "Analog Gain:OFF"
            self.analog_gain_button.text_color = "white"
            self.analog_gain_button.command = self.analog_ctrl
            
            self.brightness_button.text = "Brightness:OFF"
            self.brightness_button.text_color = "white"
            self.brightness_button.command = self.brightness_ctrl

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


    def record_video(self):
        print("(record_video) Starting Recording")

        self.video_process = subprocess.Popen(
            'libcamera-vid -t 0 --inline --intra ' + str(config["vid_framerate"]) + " --framerate " + str(config["vid_framerate"]) + ' --vflip --width ' + str(config["resolution"][0]) +' --height ' + str(config["resolution"][1]) +' -o' + self.video_combined_path + ' --qt-preview',
            shell=True)
        self.red_led_on()
        self.recording = True
        time.sleep(3)
        subprocess.Popen(['xdotool', 'key', 'alt+F11'])


    def crop_video(self):
        print("(crop_video) Cropping Video")
        video_names = ["top_left", "top_right", "bottom_left", "bottom_right"]
        crop_commands = [
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=in_w/2:in_h/2:0:0" -c:v libx264 {os.path.join(self.video_raw_dir, "top_left.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=in_w/2:in_h/2:in_w/2:0" -c:v libx264 {os.path.join(self.video_raw_dir, "top_right.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=in_w/2:in_h/2:0:in_h/2" -c:v libx264 {os.path.join(self.video_raw_dir, "bottom_left.mp4")}',
                f'ffmpeg -hide_banner -loglevel error -i {self.video_combined_path} -vf "crop=in_w/2:in_h/2:in_w/2:in_h/2" -c:v libx264 {os.path.join(self.video_raw_dir, "bottom_right.mp4")}'
        ]

        print("Cropping Video")
        for command in crop_commands:
            subprocess.run(command, shell=True)
            time.sleep(0.25)

        return video_names
    
    def extract_frames(self, video_names):
        for video_name in video_names:
            video_path = os.path.join(self.video_raw_dir, f"{video_name}.mp4")
            frame_dir = os.path.join(self.pic_dir, f"{video_name}_frames")
            os.makedirs(frame_dir, exist_ok=True)
            print("extracting frames")
            subprocess.run(f'ffmpeg -hide_banner -loglevel error -i {video_path} -vf "fps={config["vid_framerate"]}" {os.path.join(frame_dir, "frame%04d.png")}', shell=True)
            time.sleep(1)

    def reorder_and_combine_frames(self, video_names):
        frames = []
        frame_dirs = [os.path.join(self.pic_dir, f"{video_name}_frames") for video_name in video_names]
        frame_count = len(os.listdir(frame_dirs[0]))

        print('(reorder_and_combine_frames)Reordering Frames')
        for i in range(1, frame_count + 1):
            for frame_dir in frame_dirs:
                frames.append(os.path.join(frame_dir, f"frame{i:04d}.png"))

        # Save the list of ordered frames to a text file
        print("(reorder_and_combine_frames)Writing Frame Order to Text File")
        frame_list_path = os.path.join(self.video_raw_dir, "frame_list.txt")
        if(frame_list_path):
            with open(frame_list_path, "w") as f:
                for frame in frames:
                    f.write(f"file '{frame}'\n")
            print("(reorder_and_combine_frames)Making Final Video")
            final_video_path = os.path.join(self.video_final_dir, f"{self.filename}.mp4")
            subprocess.run(f'ffmpeg -hide_banner -loglevel error -safe 0 -f concat -i {frame_list_path} -c:v libx264 -vf "fps={str(config["vid_framerate"])}" -y {final_video_path}', shell=True)
            # TODO: Create a Low Quality Preview GIF using the MP4
            # Return that, so the user can see what they did
            self.usb_path = check_usb_drives()
            if(self.usb_path):
                # Copy the gif to the USB drive/PIMSLO
                os.makedirs(self.usb_path + "/PIMSLO", exist_ok=True)
                shutil.copy2(final_video_path, self.usb_path + "/PIMSLO")
                print("(create_gif) Copied GIF to USB drive")
        else:
            print("(reorder_and_combine_frames): ERROR, no Frames List Path!")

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

    def process_video(self):
        with interrupt_lock:
            self.interrupt = True
        self.setup_directories()
        time.sleep(0.5)
        self.recorder_thread = threading.Thread(target=self.record_video)
        self.recorder_thread.start()
        if self.has_rotary_encoder:
            previous_value = self.encoder.position
            print(f"(process_video) previous_value: {previous_value}")
        else:
            previous_value = 0
            print("(process_video) Rotary encoder not available, using timer only")
        print("(process_video) Recording Video")
        time.sleep(3)
        while True:
            time.sleep(1)
            if self.has_rotary_encoder:
                current_value = self.encoder.position
                print(f"(process_video) current_value: {current_value}, previous_value: {previous_value}")
                if int(current_value) != int(previous_value):
                    previous_value = current_value
                else:
                    print("(process_video) Value hasn't changed, stopping recording")
                    self.kill_recording()
                    self.recorder_thread.join()
                    time.sleep(3)
                    self.video_process = None
                    print("(process_video) Allow time for video to finish encoding")
                    break
            else:
                # Without encoder, use a fixed recording duration or wait for interrupt
                if self.interrupt:
                    print("(process_video) Recording interrupted")
                    self.kill_recording()
                    self.recorder_thread.join()
                    time.sleep(3)
                    self.video_process = None
                    break
        # Create the main camera preview area
        self.processing_window = Box(self.app, layout="grid",
                                width="fill", height="fill", align="left")
        # self.processing_window = Window(self.app, bg="black", width=800, height=480, layout="grid", title="Processing")
        # self.processing_window.tk.attributes("-fullscreen", True)
        self.title_text = Text(self.processing_window, color="white", text="Processing...", size=30, grid=[0,0])
        step_text = Text(self.processing_window, color="white", text="", size=18, grid=[0,1])
        self.green_led_on(0.1)
        step_text.value = "Cropping video..."
        self.processing_window.update()
        self.processing_window.show()
        video_names = self.crop_video()
        self.green_led_on(0.2)
        step_text.value = "Extracting frames..."
        self.processing_window.update()
        self.processing_window.show()
        self.extract_frames(video_names)
        self.green_led_on(0.3)
        step_text.value = "Reordering and combining frames..."
        self.processing_window.update()
        self.processing_window.show()
        self.reorder_and_combine_frames(video_names)
        self.green_led_on(0.5)
        # cleanup old files and setup new directories
        step_text.value = "Cleaning up..."
        self.processing_window.update()
        self.processing_window.show()
        if(bool(config["raws"]) == False):
            self.cleanup()
        time.sleep(1)
        self.led_off()
        self.processing_window.destroy()
        print("(process_video)Cleanup and return to main menu")
        self.interrupt = False
        
    def bulk_process(self):
        # Iterate through each subfolder in the originals folder
        for folder_name in os.listdir(self.originals_folder):
            folder_path = os.path.join(self.originals_folder, folder_name)

            # Check if it's a directory
            if os.path.isdir(folder_path):
                pic_path = os.path.join(folder_path, "captured.png")

                # Check if the captured.png file exists in this folder
                if os.path.exists(pic_path):
                    # Check if the file is empty
                    if os.path.getsize(pic_path) == 0:
                        print(f"Empty file found and deleted: {pic_path}")
                        os.remove(pic_path)
                    else:
                        print(f"(bulk_process): captured.png found in {folder_path}")
                        # recreate folder structure
                        self.filename = folder_name
                        self.pic_dir = f"/home/pi/Pictures/raw/{self.filename}"
                        self.video_raw_dir = f"/home/pi/Videos/raw/{self.filename}"
                        self.originals_folder = "/home/pi/Pictures/originals"
                        self.originals_dir = f"{self.originals_folder}/{self.filename}"
                        os.makedirs(self.originals_dir, exist_ok=True)
                        os.makedirs(self.pic_dir, exist_ok=True)
                        os.makedirs(self.video_raw_dir, exist_ok=True)
                        os.makedirs(self.video_final_dir, exist_ok=True)
                        self.video_combined_path = os.path.join(self.video_raw_dir, "combined_video.h264")
                        # Process the image
                        self.crop_picture(pic_path)
                        self.create_gif()

                    shutil.rmtree(folder_path)
                    print(f"(bulk_process) Deleted folder: {folder_path}")

                else:
                    print(f"(bulk_process) No captured.png found in {folder_path}")
                    shutil.rmtree(folder_path)
                    print(f"(bulk_process) Deleted folder: {folder_path}")
                    
        
        
    def update_image(self, current_value, previous_value):
        # Calculate the change in the encoder value
        change_in_value = current_value - previous_value
        
        # Normalize the change to a full rotation of 16 notches
        # If change_in_value is negative, it means rotation in the opposite direction
        rotation_percentage = (abs(change_in_value) / 15) * 100
        
        # Ensure the rotation percentage is within the bounds of 0 to 100
        rotation_percentage = max(0, min(100, rotation_percentage))
        
        # Calculate the corresponding image number, rounding to the nearest 10
        image_number = int(round(rotation_percentage, -1))
        
        # Create the file path for the image
        image_path = f"./assets/imgs/red-{image_number}.png"
        
        # Update the image displayed by the button
        if(self.button_1.image != image_path):
            subprocess.Popen("DISPLAY=:0 xset dpms force on", shell=True)
            self.button_1.image = image_path
            self.count = 0
        
    def rotary_encoder_full_revolution(self):
        if not self.has_rotary_encoder:
            return False
        try:
            time.sleep(0.25)
            self.current_value = (int(self.encoder.position))
            with interrupt_lock:
                interrupted = self.interrupt
            if interrupted:
                if self.current_value != self.previous_value:
                    if(self.gallery):
                        pass
                    #     if(self.previous_value + 14 < self.current_value):
                    #         # go back 5 files
                    #         print("(rotary_encoder_full_revolution)previous_file(5)")
                    #         self.previous_file(5)
                    #     elif(self.previous_value - 14 > self.current_value):
                    #         # skip 5 files
                    #         print("(rotary_encoder_full_revolution)next_file(5)")
                    #         self.next_file(5)
                    #     elif(self.previous_value + 10 < self.current_value):
                    #         # go back 4 files
                    #         print("(rotary_encoder_full_revolution)previous_file(4)")
                    #         self.previous_file(4)
                    #     elif(self.previous_value - 10 > self.current_value):
                    #         # skip 4 files
                    #         print("(rotary_encoder_full_revolution)next_file(4)")
                    #         self.next_file(4)
                    #     elif(self.previous_value + 6 < self.current_value):
                    #         # go back 2 files
                    #         print("(rotary_encoder_full_revolution)previous(2)")
                    #         self.previous_file(2)
                    #     elif(self.previous_value - 6 > self.current_value):
                    #         # skip 2 files
                    #         print("(rotary_encoder_full_revolution)next_file(2)")
                    #         self.next_file(2)
                    #     elif(self.previous_value + 2 < self.current_value):
                    #         print("(rotary_encoder_full_revolution)previous(1)")
                    #         self.previous_file(1)
                    #     elif(self.previous_value - 2 > self.current_value):
                    #         print("(rotary_encoder_full_revolution)next_file(1)")
                    #         self.next_file(1)
                    elif hasattr(self, 'framerate_label'):
                        if(self.framerate_label.visible):
                            if(self.previous_value < self.current_value):
                                print("(rotary_encoder_full_revolution)decreased framerate")
                                self.decrease_framerate()
                            else:
                                print(
                                    "(rotary_encoder_full_revolution)increased framerate")
                                self.increase_framerate()
                    elif hasattr(self, 'loop_count_label'):
                        if(self.loop_count_label.visible):
                            if(self.previous_value < self.current_value):
                                print("(rotary_encoder_full_revolution)decreased loop count")
                                self.decrease_loop_count()
                            else:
                                print("(rotary_encoder_full_revolution)increased framerate")
                                self.increase_loop_count()       
                    elif hasattr(self, 'resolution_options'):
                        if(self.resolution_options.visible):
                            print(
                                "(rotary_encoder_full_revolution)Changing Resolution")
                            if self.res_option  == "1080p":
                                self.res_option = "720p"
                            elif self.res_option == "1080p":
                                self.res_option = "720p"
                            else:
                                self.res_option = "1080p"
                            self.resolution_settings()
                    elif hasattr(self, 'format_options'):
                        if (self.format_options.visible):
                            print(
                                "(rotary_encoder_full_revolution)Changing Resolution")
                            if self.format_option == "gif":
                                self.format_option = "mp4"
                            elif self.format_option == "mp4":
                                self.format_option = "gif"
                            else:
                                self.format_option = "mp4"
                            self.format_settings()
                    self.previous_value = self.current_value
                    if(self.button_1.image != "./assets/imgs/red-0.png"):
                        self.button_1.image = "./assets/imgs/red-0.png"
                return False
            if((self.shutter or self.is_button_pressed()) and self.allow_capture):
                self.allow_capture = False
                print(f"\n(rotary_encoder_full_revolution-1): Current_Value:{self.current_value}, Previous Value:{self.previous_value}, Shutter:{self.shutter}, Rotary Encoder Button:{self.is_button_pressed()}\n")
                self.current_value = (int(self.encoder.position))
                self.previous_value = self.current_value
                self.shutter = False
                if(self.button_1.image != "./assets/imgs/red-100.png"):
                    self.button_1.image = "./assets/imgs/red-100.png"
                return True
            elif(self.current_value > self.previous_value + 34) or (self.current_value < self.previous_value - 34 ):
                print(f"\n(rotary_encoder_full_revolution): Current_Value:{self.current_value}, Previous Value:{self.previous_value}, Shutter:{self.shutter}, Rotary Encoder Button:{self.is_button_pressed()}\n")
                print("(rotary_encoder_full_revolution):[ERROR] IN DETERMINING VALUE, rotary encoder moved too fast")
                self.current_value = (int(self.encoder.position))
                self.previous_value = self.current_value
                if(self.button_1.image != "./assets/imgs/red-0.png"):
                    self.button_1.image = "./assets/imgs/red-0.png"
                return False
            elif (((self.current_value > self.previous_value + 15 ) or (self.current_value < self.previous_value - 15 )) and self.allow_capture):
                self.allow_capture = False
                print(
                    f"\n(rotary_encoder_full_revolution-2): Current_Value:{self.current_value}, Previous Value:{self.previous_value}, Shutter:{self.shutter}, Rotary Encoder Button:{self.is_button_pressed()}\n")
                self.current_value = (int(self.encoder.position))
                self.previous_value = self.current_value
                self.shutter = False
                if(self.button_1.image != "./assets/imgs/red-100.png"):
                    self.button_1.image = "./assets/imgs/red-100.png"
                return True
            else:
                self.update_image(self.current_value, self.previous_value)
                return False
        except OSError as e:
            print(f"(rotary_encoder_full_revolution)Warning: An OSError occurred. Details: {e}")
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

        with Pool(4) as pool:
            pool.map(preform_crop, args)


        return False
   
    def format_fnc(self):
        self.update_button_styles(self.format_btn)
        self.update_settings_box_styles(self.format_box)
        if hasattr(self, 'format_text'):
            self.format_box.show()
            self.format_text.show()
            self.format_options.show()
        else:
            # Auto-upload Title
            self.format_text = Text(self.format_box, text="Auto-upload", grid=[
                0, 0], size=20, font="Arial", color="white", bg="black")
            self.format_text.text_color = "white"
            # Auto-upload ButtonGroup Options
            self.format_option = config["auto_upload"]
            self.format_options = ButtonGroup(self.format_box, options=["ON", "OFF"], grid=[
                1, 9], selected=self.format_option, horizontal=True, command=self.format_settings)
            self.format_options.text_size = 16
            self.format_options.text_color = "white"
            self.format_text.value = f"Auto-upload: {self.format_options.value}"
            self.format_text.text_color = "white"
    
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
    
    def skip_mp4_upload(self):
        """Skip MP4 creation and upload"""
        print("(skip_mp4_upload) User skipped MP4 upload")
        self.waiting_for_mp4_decision = False
        # Set flag to skip GIF upload too
        self.skip_all_uploads = True
        # Don't destroy here - let the main cleanup handle it
    
    def mp4_upload_process(self):
        """Create MP4 and upload both GIF and MP4 to Google Drive, then show QR code"""
        print("(mp4_upload_process) Starting MP4 creation and upload process")
        
        # Hide the button box and prevent further clicks
        if hasattr(self, 'button_box'):
            self.button_box.hide()
        
        # Create a container for loading elements (to the right of the GIF)
        self.loading_container = Box(self.preview_area, grid=[3, 1])
        
        # Show loading text
        self.loading_text = Text(self.loading_container, 
                                text="Creating MP4...", 
                                color="white", 
                                size=14, 
                                grid=[0, 0])
        
        # Add cancel button
        self.upload_cancelled = False
        self.cancel_button = PushButton(self.loading_container,
                                      text="Cancel",
                                      command=self.cancel_upload,
                                      grid=[0, 1],
                                      width=6,
                                      height=1)
        self.cancel_button.bg = "#ff4444"
        self.cancel_button.text_color = "white"
        
        self.app.update()
        
        # Start the upload in a separate thread
        self.upload_thread = threading.Thread(target=self._mp4_upload_worker)
        self.upload_thread.start()
    
    def cancel_upload(self):
        """Cancel the ongoing upload process"""
        print("(cancel_upload) User cancelled upload")
        self.upload_cancelled = True
        if hasattr(self, 'loading_text'):
            self.loading_text.value = "Cancelling..."
        if hasattr(self, 'cancel_button'):
            self.cancel_button.disable()
    
    def _mp4_upload_worker(self):
        """Worker thread for MP4 creation and upload"""
        try:
            # Create MP4 using the same pattern as GIF
            self.mp4_path = os.path.join(self.video_final_dir, f"{self.filename}.mp4")
            
            # Create a longer pattern for MP4 (6 seconds minimum)
            mp4_input_txt_path = os.path.join(self.pic_dir, "mp4_input.txt")
            target_seconds = 6
            fps = config["gif_framerate"]
            frames_per_loop = 6  # 1->2->3->4->3->2
            loops_needed = max(1, (target_seconds * fps) // frames_per_loop)
            
            print(f"(mp4_upload_process) Creating MP4 with {loops_needed} loops ({loops_needed * frames_per_loop} frames) at {fps} fps for ~{(loops_needed * frames_per_loop) / fps:.1f} seconds")
            
            with open(mp4_input_txt_path, "w") as f:
                for _ in range(loops_needed):
                    # Forward: 1->2->3->4
                    for i in range(1, 5):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{i:04}.png')}'\n")
                    # Backward: 3->2
                    for i in range(3, 0, -1):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{i:04}.png')}'\n")
            
            # Build ffmpeg command - simpler version that should work
            mp4_command = f'ffmpeg -hide_banner -loglevel error -y -r {config["gif_framerate"]} -f concat -safe 0 -i "{mp4_input_txt_path}" -c:v libx264 -pix_fmt yuv420p -vf "fps={config["gif_framerate"]}" "{self.mp4_path}"'
            
            print(f"(mp4_upload_process) MP4 command: {mp4_command}")
            
            # Check if cancelled before starting
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            result = subprocess.run(mp4_command, shell=True, capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"(mp4_upload_process) ffmpeg stderr: {result.stderr}")
                raise subprocess.CalledProcessError(result.returncode, mp4_command, result.stdout, result.stderr)
                
            print(f"(mp4_upload_process) MP4 created: {self.mp4_path}")
            
            # Check if cancelled
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            # Update loading text safely
            self.app.after(0, lambda: self._update_loading_text("📤 Uploading to Google Drive..."))
            
            # Use the same filename as the GIF/MP4
            folder_name = self.filename
            drive_folder = f"{self.drive_location}/{folder_name}"
            
            # Check if cancelled
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            # Upload both GIF and MP4 to the folder
            subprocess.run(["rclone", "mkdir", drive_folder], check=True)
            
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            subprocess.run(["rclone", "copy", self.gif_path, drive_folder], check=True)
            
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            subprocess.run(["rclone", "copy", self.mp4_path, drive_folder], check=True)
            
            print(f"(mp4_upload_process) Files uploaded to {folder_name}")
            
            # Set flag to indicate MP4 was uploaded (to skip auto GIF upload)
            self.mp4_was_uploaded = True
            
            # Check if cancelled
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            # Update loading text for link generation
            self.app.after(0, lambda: self._update_loading_text("🔗 Generating link...\n(10-20 seconds)"))
            
            # Get the shareable link for the folder using rclone
            folder_url = None
            try:
                # Generate shareable link using rclone link command
                # Use the remote path (MemoryDevice:Garage_Videos/PIMSLO/folder_name/) not the local mount path
                remote_folder = f"{self.drive_remote}Garage_Videos/PIMSLO/{folder_name}/"
                
                print(f"(mp4_upload_process) Generating shareable link for: {remote_folder}")
                
                # Run rclone link with timeout
                link_process = subprocess.Popen(
                    ["rclone", "link", remote_folder],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                
                # Wait for process with timeout and check for cancellation
                timeout = 30  # 30 seconds timeout
                start_time = time.time()
                while link_process.poll() is None:
                    if self.upload_cancelled or (time.time() - start_time) > timeout:
                        link_process.terminate()
                        link_process.wait()
                        if self.upload_cancelled:
                            self._cleanup_upload()
                            return
                        else:
                            raise TimeoutError("rclone link command timed out after 30 seconds")
                    time.sleep(0.1)
                
                stdout, stderr = link_process.communicate()
                link_result = link_process
                
                if link_result.returncode == 0 and stdout:
                    # rclone link returns the URL in the last line of output
                    output_lines = stdout.strip().split('\n')
                    for line in reversed(output_lines):
                        if line.startswith('http'):
                            folder_url = line.strip()
                            print(f"(mp4_upload_process) Generated shareable link: {folder_url}")
                            break
                    
                    if not folder_url:
                        print(f"(mp4_upload_process) Could not find URL in rclone output: {stdout}")
                else:
                    print(f"(mp4_upload_process) rclone link failed: {stderr}")
                    
            except Exception as e:
                print(f"(mp4_upload_process) Error generating shareable link: {e}")
                
            # If we couldn't get a proper link, show an error instead of a search URL
            if not folder_url:
                print(f"(mp4_upload_process) Failed to generate shareable link for {folder_name}")
                folder_url = "Error: Could not generate link"
            
            # Check if cancelled one more time
            if self.upload_cancelled:
                self._cleanup_upload()
                return
                
            # Clean up loading UI
            self.app.after(0, lambda: self._destroy_loading_elements())
            
            # Generate QR code on main thread
            self.app.after(0, lambda: self.show_qr_code(folder_url, folder_name))
            
            # Now we're done - let the main process continue
            self.waiting_for_mp4_decision = False
            
        except Exception as e:
            print(f"(mp4_upload_process) Error: {str(e)}")
            # Update loading text with error message on main thread
            if not self.upload_cancelled:
                error_msg = str(e)[:50] if len(str(e)) > 50 else str(e)
                self.app.after(0, lambda: self._update_loading_text(f"❌ Error: {error_msg}"))
                
                # Show error button on main thread
                self.app.after(0, lambda: self._show_error_button())
            
            self.waiting_for_mp4_decision = False
    
    def _show_error_button(self):
        """Show error button on main thread"""
        try:
            self.error_button = PushButton(
                self.loading_container,
                text="OK",
                command=self.close_error_display,
                grid=[0, 2],
                width=8,
                height=2
            )
            self.error_button.text_color = "white"
            self.error_button.bg = "#ff0000"
        except:
            pass
    
    def _update_loading_text(self, text):
        """Update loading text on main thread"""
        if hasattr(self, 'loading_text') and self.loading_text:
            try:
                self.loading_text.value = text
            except:
                pass
    
    def _cleanup_upload(self):
        """Clean up after cancelled upload"""
        print("(cleanup_upload) Cleaning up cancelled upload")
        # Destroy loading elements on main thread
        self.app.after(0, lambda: self._destroy_loading_elements())
        # Return to main menu
        self.app.after(100, lambda: self.process_picture())
        
    def _destroy_loading_elements(self):
        """Destroy loading UI elements on main thread"""
        if hasattr(self, 'loading_container'):
            try:
                self.loading_container.destroy()
            except:
                pass
        if hasattr(self, 'loading_text'):
            try:
                self.loading_text.destroy()
            except:
                pass
        if hasattr(self, 'cancel_button'):
            try:
                self.cancel_button.destroy()
            except:
                pass
    
    def show_qr_code(self, url, folder_name):
        """Display QR code with the Google Drive folder link"""
        print(f"(show_qr_code) Showing QR code for {folder_name} with URL: {url}")
        
        # Loading text/container already destroyed by _destroy_loading_elements
        
        # Hide the preview picture temporarily
        if hasattr(self, 'preview_picture'):
            self.preview_picture.hide()
        
        # Check if we have a valid URL
        if not url.startswith('http'):
            # Show error message instead of QR code
            self.error_text = Text(self.preview_area,
                                 text=f"❌ Failed to generate shareable link\n\nFiles uploaded to:\n{folder_name}\n\nPlease check Google Drive manually",
                                 color="white",
                                 size=14,
                                 grid=[2, 1])
            
            self.error_button = PushButton(self.preview_area,
                                         text="OK",
                                         command=self.close_qr_display,
                                         grid=[2, 2],
                                         width=10,
                                         height=2)
            self.error_button.text_color = "white"
            self.error_button.bg = "#ff0000"
            
            self.app.update()
            return
        
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)
        
        # Create QR code image
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_path = os.path.join(self.pic_dir, "qrcode.png")
        qr_img.save(qr_path)
        
        # Create a container for the QR code and info side by side
        self.qr_container = Box(self.preview_area, layout="grid", grid=[2, 1])
        
        # Display QR code on the left
        self.qr_picture = Picture(self.qr_container, 
                                 image=qr_path, 
                                 width=250, 
                                 height=250, 
                                 grid=[0, 0])
        
        # Create a box for text and button in the middle
        self.qr_info_box = Box(self.qr_container, layout="grid", grid=[1, 0])
        
        # Add informative text with countdown
        self.qr_info_text = Text(self.qr_info_box,
                                text=f"📱 Scan to download\nyour GIF & MP4\n\nFolder:\n{folder_name}\n\nContains:\n{self.filename}.gif\n{self.filename}.mp4\n\nAuto-closing in\n60 seconds...",
                                color="white",
                                size=12,
                                grid=[0, 0])
        
        # Display the GIF on the right
        if hasattr(self, 'gif_path') and os.path.exists(self.gif_path):
            self.qr_gif_picture = Picture(self.qr_container, 
                                         image=self.gif_path, 
                                         width=200, 
                                         height=200, 
                                         grid=[2, 0])
        
        # Add some spacing
        spacer = Text(self.qr_info_box, text="", grid=[0, 1], height=1)
        
        # Add escape button
        self.qr_escape_button = PushButton(self.qr_info_box,
                                          text="Close Now",
                                          command=self.close_qr_display,
                                          grid=[0, 2],
                                          width=15,
                                          height=2)
        self.qr_escape_button.text_color = "white"
        self.qr_escape_button.bg = "#00b4aa"
        
        self.app.update()
        
        # Wait for user to close QR display or timeout after 60 seconds
        self.showing_qr = True
        self.qr_start_time = time.time()
        self.qr_timeout = 60  # seconds
        
        while self.showing_qr:
            elapsed = time.time() - self.qr_start_time
            remaining = self.qr_timeout - elapsed
            
            if remaining <= 0:
                # Auto close after timeout
                self.close_qr_display()
                print("Closing due to no more remaining time")
                break
                
            # Update countdown
            try:
                if hasattr(self, 'qr_info_text') and self.qr_info_text:
                    self.qr_info_text.value = f"📱 Scan to download\nyour GIF & MP4\n\nFolder:\n{folder_name}\n\nContains:\n{self.filename}.gif\n{self.filename}.mp4\n\nAuto-closing in\n{int(remaining)} seconds..."
                    self.app.update()
            except Exception as e:
                print(f"(show_qr_code) Error updating countdown: {e}")
                
            time.sleep(0.5)  # Update every half second
    
    def close_error_display(self):
        """Close error display and clean up"""
        if hasattr(self, 'loading_container'):
            try:
                self.loading_container.destroy()
            except:
                pass
        elif hasattr(self, 'loading_text'):
            try:
                self.loading_text.destroy()
            except:
                pass
        if hasattr(self, 'error_button'):
            try:
                self.error_button.destroy()
            except:
                pass
    
    def close_qr_display(self):
        """Close QR code display and return to normal flow"""
        print("(close_qr_display) Closing QR code display")
        
        self.showing_qr = False
        
        # Clean up QR display elements
        if hasattr(self, 'qr_container'):
            try:
                self.qr_container.destroy()
            except:
                pass
        if hasattr(self, 'qr_picture'):
            try:
                self.qr_picture.destroy()
            except:
                pass
        if hasattr(self, 'qr_info_box'):
            try:
                self.qr_info_box.destroy()
            except:
                pass
        if hasattr(self, 'qr_info_text'):
            try:
                self.qr_info_text.destroy()
            except:
                pass
        if hasattr(self, 'qr_escape_button'):
            try:
                self.qr_escape_button.destroy()
            except:
                pass
        if hasattr(self, 'qr_gif_picture'):
            try:
                self.qr_gif_picture.destroy()
            except:
                pass
        
        # Clean up error display elements if they exist
        if hasattr(self, 'error_text'):
            try:
                self.error_text.destroy()
            except:
                pass
        if hasattr(self, 'error_button'):
            try:
                self.error_button.destroy()
            except:
                pass
        
        # Show preview picture again
        if hasattr(self, 'preview_picture'):
            self.preview_picture.show()
        
        # Clean up MP4 upload elements
        try:
            if hasattr(self, 'button_box') and self.button_box:
                self.button_box.destroy()
                self.button_box = None
        except Exception as e:
            print(f"(close_qr_display) Error destroying button_box: {e}")
            
        self.waiting_for_mp4_decision = False
        
        # Restore camera preview now that QR is closed
        self.interrupt = False
    
    def process_picture(self, image_buffer):
        if not SIMULATE:
            subprocess.Popen("DISPLAY=:0 xset dpms force on", shell=True)
        # check to see if self.pic_path exists. If not, return
        # if not self.pic_path or not os.path.exists(self.pic_path):
        #     return
        with interrupt_lock:
            self.interrupt = True

        self.hide_buttons()
        self.photo_button.hide()
        self.video_button.hide()
        self.analog_gain_button.hide()
        self.brightness_button.hide()
        self.wifi_status_button.hide()

        self.clear_btn_1 = PushButton(self.top_menu, text="", grid=[
            1, 1], width=10, height=2)
        self.clear_btn_2 = PushButton(self.top_menu, text="", grid=[
            2, 1], width=10, height=2)
        self.clear_btn_3 = PushButton(self.top_menu, text="", grid=[
            3, 1], width=15, height=2)
        self.clear_btn_4 = PushButton(self.top_menu, text="", grid=[
            4, 1], width=15, height=2)
        self.clear_btn_5 = PushButton(self.top_menu, text="", grid=[
            5, 1], width=12, height=2)
        self.reset_clearbtn()
        step_text = Text(self.preview_area, color="white",
                         text="GIF:", size=18, grid=[1, 1])
        step_text.text_color = "white"
        self.green_led_on(0.1)

        retry_count = 0
        max_retries = 2
        quit_retrying = False

        while retry_count < max_retries and not quit_retrying:
            try:
                self.clear_btn_1.bg = "white"
                print("(crop_picture) Copied original picture to originals directory")
                self.preview_picture = Picture(
                    self.preview_area, image=image_buffer, width=450, height=300, grid=[2, 1])
                print("(process_picture) Cropping Picture And Extracting Frames")
                # Crop the picture
                start_time = time.time()
                quit_retrying = self.crop_picture(image_buffer)
                end_time = time.time()
                crop_time = end_time - start_time
                print(f"(process_picture) CROPPING PICTURE: {crop_time} seconds")

                if quit_retrying:
                    break

                self.clear_btn_2.bg = "white"
                self.clear_btn_3.bg = "white"

                start_time = time.time()
                print("(process_picture) Creating GIF")
                quit_retrying = self.create_gif()
                end_time = time.time()
                gif_time = end_time - start_time
                print(f"(process_picture) CREATING GIF: {gif_time} seconds")

                if quit_retrying:
                    break

                # Check if the GIF file was created and is not empty
                if not os.path.exists(self.gif_path) or os.path.getsize(self.gif_path) == 0:
                    raise Exception("GIF file was not created or is empty")

                self.clear_btn_5.bg = "white"
                self.green_led_on(0.8)
                # show the newly created GIF on the screen
                self.preview_picture.image = self.gif_path

                # Add MP4 + Upload button if WiFi is available
                if self.internet_status is True and self.wifi_status is True:
                    # Create a box to hold the buttons to the left of the GIF
                    self.button_box = Box(self.preview_area, layout="grid", grid=[1, 1])
                    
                    # Add informative text
                    self.info_text = Text(self.button_box, 
                                         text="Share?", 
                                         color="white", 
                                         size=12, 
                                         grid=[0, 0])
                    
                    self.mp4_upload_button = PushButton(
                        self.button_box, 
                        text="📤 MP4\n+ Upload", 
                        command=self.mp4_upload_process,
                        grid=[0, 1],
                        width=12,
                        height=3
                    )
                    self.mp4_upload_button.text_color = "white"
                    self.mp4_upload_button.bg = "#00b4aa"
                    self.mp4_upload_button.text_size = 14
                    
                    # Add Skip button to continue without MP4 upload
                    self.skip_button = PushButton(
                        self.button_box,
                        text="Skip →",
                        command=self.skip_mp4_upload,
                        grid=[0, 2],
                        width=12,
                        height=2
                    )
                    self.skip_button.text_color = "black"
                    self.skip_button.bg = "#f0f0f0"
                    self.skip_button.text_size = 12
                    
                    # Wait for user interaction
                    self.waiting_for_mp4_decision = True
                    while self.waiting_for_mp4_decision:
                        time.sleep(0.1)
                        self.app.update()
                else:
                    # Original behavior for no WiFi
                    start_time = time.time()
                    print("(process_picture) No WiFi, showing the GIF for 4 seconds")
                    while time.time() - start_time < 4:
                        time.sleep(0.15)

                break  # Exit the loop if the task is successful

            except Exception as e:
                retry_count += 1
                print(f"(process_picture) Error: {str(e)}")
                error_window = Window(self.app, title="Error",
                                      height=200, width=400)
                error_text = Text(error_window, text=f"Error processing picture: {str(e)}\nRetrying {retry_count}/{max_retries}", size=14)
                quit_button = PushButton(
                    error_window, text="QUIT", command=lambda: setattr(self, 'quit_retrying', True))
                error_window.show()
                time.sleep(3)
                error_window.destroy()

        if quit_retrying or retry_count >= max_retries:
            print("(process_picture) Quitting or maximum retries reached. Returning to main window.")
            self.interrupt = False
            self.return_to_main_window()
            return

        # Clean up any MP4 upload UI elements that might still exist
        try:
            if hasattr(self, 'button_box') and self.button_box:
                self.button_box.destroy()
                self.button_box = None
        except Exception as e:
            print(f"(process_picture) Error destroying button_box: {e}")
            
        if hasattr(self, 'mp4_upload_button'):
            try:
                self.mp4_upload_button.destroy()
            except:
                pass
        if hasattr(self, 'skip_button'):
            try:
                self.skip_button.destroy()
            except:
                pass
        if hasattr(self, 'info_text'):
            try:
                self.info_text.destroy()
            except:
                pass
        if hasattr(self, 'loading_text'):
            try:
                self.loading_text.destroy()
            except:
                pass

        # Check if auto-upload is enabled (original GIF upload behavior)
        # Also check if user clicked Skip button
        if config["auto_upload"] == "ON" and self.internet_status is True and not hasattr(self, 'mp4_was_uploaded') and not hasattr(self, 'skip_all_uploads'):
            # Create a new thread for uploading the GIF
            upload_thread = threading.Thread(
                target=self.upload_to_google_drive)
            upload_thread.start()
            # Wait for the upload thread to complete
            upload_thread.join()

        # cleanup old files and setup new directories before waiting
        print("(process_picture)Cleanup files")
        if (bool(config["raws"]) == False):
            self.cleanup()
        self.led_off()
        step_text.hide()
        
        # Wait for QR code display to finish if it's showing
        if hasattr(self, 'showing_qr') and self.showing_qr:
            print("(process_picture) Waiting for QR code display to finish...")
            while self.showing_qr:
                time.sleep(0.1)
                self.app.update()  # Keep GUI responsive
        
        # Only hide preview and return to main window after QR code is done
        print("(process_picture) Returning to main menu")
        self.preview_picture.hide()
        self.return_to_main_window()
        
        # Reset the mp4_was_uploaded flag
        if hasattr(self, 'mp4_was_uploaded'):
            delattr(self, 'mp4_was_uploaded')

    def crop_and_save_image(self, image_path, image_index, total_images=4):
        parralax_strength_mapping = {
            'None': 0.0,
            'Low': 0.1,
            'Normal': 0.2,
            'High': 0.3,
        }

        parralax_effect_strength = parralax_strength_mapping.get(config["parralax_strength"], 0.0)
        print("(crop_and_save_image)Parralax Effect Strength", parralax_effect_strength)
        image = Image.open(image_path)
        original_width, original_height = image.size

        crop_ratio = (image_index - 1) / (total_images - 1)
        left_crop = crop_ratio * (original_width * parralax_effect_strength)
        right_crop = (1 - crop_ratio) * (original_width *
                                         parralax_effect_strength)

        cropped_image = image.crop(
            (left_crop, 0, original_width - right_crop, original_height))
        new_name = f'{os.path.basename(image_path)}'
        output_path = os.path.join(self.pic_dir, new_name)
        cropped_image.save(output_path)

    def create_gif(self):
        retry_count = 0
        max_retries = 3
        quit_retrying = False

        while retry_count < max_retries and not quit_retrying:
            try:
                # create a file with the following text inside it
                with open(os.path.join(self.pic_dir, "input.txt"), "w") as f:
                    for i in range(1, 5):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{self.filename}-{i:04}.png')}'\n")
                    for i in range(3, 0, -1):
                        f.write(f"file '{os.path.join(self.pic_dir, f'{self.filename}-{i:04}.png')}'\n")

                # Create a gif from the pictures
                self.gif_path = os.path.join(self.video_final_dir, f"{self.filename}.gif")

                gif_command = f'ffmpeg -hide_banner -loglevel error -r {config["gif_framerate"]} -f concat -safe 0 -i {os.path.join(self.pic_dir, "input.txt")} -vf "fps={config["gif_framerate"]}" -y -c:v gif -loop {config["loop_count"]} {self.gif_path}'
                print("(create_gif)", gif_command)
                subprocess.run(gif_command, shell=True, check=True)
                time.sleep(0.1)
                self.clear_btn_4.bg = "white"

                # Check if the GIF file was created and is not empty
                if not os.path.exists(self.gif_path) or os.path.getsize(self.gif_path) == 0:
                    raise Exception("GIF file was not created or is empty")

                self.usb_path = check_usb_drives()
                if (self.usb_path):
                    # Copy the gif to the USB drive/PIMSLO
                    os.makedirs(self.usb_path + "/PIMSLO", exist_ok=True)
                    shutil.copy2(self.gif_path, self.usb_path + "/PIMSLO")

                    # copy .pngs from /home/pi/Pictures/raw/{self.filename} to /home/pi/USB/PIMSLO
                    for i in range(1, 5):
                        shutil.copy2(os.path.join(self.pic_dir, f"{self.filename}-{i:04}.png"), self.usb_path + "/PIMSLO")

                    print("(create_gif): Copied GIF to USB drive")
                break  # Exit the loop if the task is successful

            except Exception as e:
                retry_count += 1
                print(f"(create_gif) Error: {str(e)}")
                error_window = Window(self.app, title="Error",
                                    height=200, width=400)
                error_text = Text(error_window, text=f"Error creating GIF: {(e)}\nRetrying {retry_count}/{max_retries}", size=14)
                quit_button = PushButton(
                    error_window, text="QUIT", command=lambda: setattr(self, 'quit_retrying', True))
                error_window.show()
                time.sleep(3)
                error_window.destroy()

        return quit_retrying


    def return_to_main_window(self):
        self.photo_button.show()
        self.video_button.show()
        self.analog_gain_button.show()
        self.brightness_button.show()
        self.wifi_status_button.show()
        self.hide_clearbtn()
        self.show_buttons()
        # Only restore camera preview if we're not showing QR code
        if not (hasattr(self, 'showing_qr') and self.showing_qr):
            self.interrupt = False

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
    