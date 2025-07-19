"""
Configuration management for PIMSLO
Handles configuration file loading, saving, and constants
"""

import json
import socket
import random
import os

# Configuration file paths
PIMSLO_CONFIG_FILE = '/home/pi/.config/PIMSLO/pimslo.conf'
DEFAULT_CONFIG_FILE = '/home/pi/.config/PIMSLO/default-pimslo.conf'

# Directory paths
PICTURES_DIR = '/home/pi/Pictures'
VIDEOS_DIR = '/home/pi/Videos'
ORIGINALS_DIR = '/home/pi/Pictures/originals'
DRIVE_DIR = '/home/pi/drive/PIMSLO'
FINAL_VIDEO_DIR = '/home/pi/Videos/final'
FINAL_PIC_DIR = '/home/pi/Pictures/PIMSLO'

# Default configuration values
DEFAULT_CONFIG = {
    "photo_number": 1,
    "parralax_strength": "Normal",
    "resolution": [1920, 1080],
    "format": "gif",
    "vid_framerate": 15,
    "gif_framerate": 10,
    "loop_count": 0,
    "raws": False,
    "auto_upload": "ON"
}

# Parallax strength values
PARALLAX_VALUES = {
    "None": 0.0,
    "Low": 0.1,
    "Normal": 0.2,
    "High": 0.3
}

def read_file(path):
    """Function to read a dictionary file"""
    try:
        with open(path) as f:
            data = json.load(f)
            f.close()
    except Exception as e:
        print("ERROR:(read_file) No Data", e)
        data = {}
    return data


def save_file(path, data):
    """Function to save data to a dictionary file"""
    print("(save_file) Saving the Following Path: " + path)
    print(data)
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
            f.close()
    except Exception as e:
        print("ERROR:(save_file) No Data", e)


def get_hostname():
    """Function to get the capitalized hostname"""
    hostname = socket.gethostname()
    return hostname.upper()


def read_and_increment_photo_number(config):
    """Function to read and increment the photo number"""
    try:
        photo_number = config["photo_number"]
        if photo_number is None:
            raise ValueError("Photo number not found in config")

        config["photo_number"] = photo_number + 1
        save_file(PIMSLO_CONFIG_FILE, config)
        return photo_number

    except Exception as e:
        print("Error:", e)
        # Return a random number within an appropriate range if there's an error
        return random.randint(1, 999999)


def load_config():
    """Load configuration from file, using defaults if not available"""
    # First load defaults
    default_config = read_file(DEFAULT_CONFIG_FILE)
    if not default_config:
        default_config = DEFAULT_CONFIG.copy()
    
    # Check if config file exists
    if os.path.exists(PIMSLO_CONFIG_FILE):
        # Load configuration variables
        print("Loading Config File")
        pimslo_config = read_file(PIMSLO_CONFIG_FILE)
        print("pimslo_config:", pimslo_config)
        
        # Validate and merge with defaults
        config = default_config.copy()
        
        if pimslo_config != default_config:
            print("Config File is different from default")
            
            # Validate parallax strength
            if pimslo_config.get('parralax_strength') in ['None', 'Low', 'Normal', 'High']:
                config["parralax_strength"] = pimslo_config["parralax_strength"]
            else:
                print("Config parralax_strength is not set to a valid value")
            
            # Validate format
            if pimslo_config.get('format') in ['gif', 'mp4']:
                config["format"] = pimslo_config["format"]
            else:
                print("Config format is not set to gif or mp4")
            
            # Validate resolution
            if pimslo_config.get("resolution") in [[1920, 1080], [1280, 720]]:
                config["resolution"] = pimslo_config["resolution"]
            else:
                print("Config Resolution is not set to valid values")
            
            # Validate framerates
            if 0 < pimslo_config.get('gif_framerate', 0) <= 30:
                config['gif_framerate'] = pimslo_config['gif_framerate']
            else:
                print("Config gif_framerate is not set to 1-30")
            
            if 0 < pimslo_config.get('vid_framerate', 0) <= 30:
                config['vid_framerate'] = pimslo_config['vid_framerate']
            else:
                print("Config vid_framerate is not set to 1-30")
            
            # Validate loop count
            if 0 <= pimslo_config.get('loop_count', -1) <= 30:
                config['loop_count'] = pimslo_config['loop_count']
            else:
                print("Config loop_count is not set to 0-30")
            
            # Copy other values
            config['photo_number'] = pimslo_config.get('photo_number', 1)
            config['raws'] = pimslo_config.get('raws', False)
            config['auto_upload'] = pimslo_config.get('auto_upload', 'ON')
        
        return config
    else:
        print("Config File doesn't exist")
        return default_config.copy()


def save_config(config):
    """Save configuration to file"""
    save_file(PIMSLO_CONFIG_FILE, config)