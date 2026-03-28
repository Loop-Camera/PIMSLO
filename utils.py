"""PIMSLO utility functions — config I/O, hostname, USB detection, conversions."""
import os
from os import popen
import json
import socket
import re
import random


def read_file(path):
    """Read a JSON file and return the parsed dict. Returns {} on any error."""
    try:
        with open(path) as f:
            return json.load(f)
    except Exception as e:
        print(f"ERROR:(read_file) {e}")
        return {}


def save_file(path, data):
    """Save a dict to a JSON file."""
    print(f"(save_file) Saving: {path}")
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"ERROR:(save_file) {e}")


def get_hostname():
    """Return the capitalized system hostname."""
    return socket.gethostname().upper()


def extract_number(file):
    """Extract the first number from a filename string."""
    match = re.search(r'\d+', file)
    return int(match.group()) if match else 0


def read_and_increment_photo_number(config, config_path):
    """Read the current photo number, increment it, save, and return the old value."""
    try:
        photo_number = config["photo_number"]
        if photo_number is None:
            raise ValueError("Photo number not found in config")
        config["photo_number"] = photo_number + 1
        save_file(config_path, config)
        return photo_number
    except Exception as e:
        print(f"(read_and_increment_photo_number) Error: {e}")
        return random.randint(1, 999999)


def is_usb_drive(partition):
    """Check if a disk partition is a USB drive."""
    try:
        if 'usb' in partition.device or '/media/' in partition.mountpoint:
            return True
    except AttributeError:
        pass
    return False


def is_drive_writeable(mountpoint):
    """Check if a mountpoint is writable by creating and removing a test file."""
    test_file = os.path.join(mountpoint, "write_test.txt")
    try:
        with open(test_file, 'w') as f:
            f.write('test')
        os.remove(test_file)
        return True
    except Exception:
        return False


def check_usb_drives():
    """Find a writable USB drive and return its mountpoint, or None."""
    import psutil
    partitions = psutil.disk_partitions()
    for partition in partitions:
        if is_usb_drive(partition):
            if is_drive_writeable(partition.mountpoint):
                return partition.mountpoint
    return None


def convert_brightness(value):
    """Convert an ADC voltage (0-3.3V) to a brightness value (-1.0 to 1.0)."""
    if value < 0.2:
        return -1.0
    elif value > 3.1:
        return 1.0
    else:
        scaled_value = (value / 3.1) * 2 - 1
        rounded_value = round(scaled_value, 1)
        return round(rounded_value * 5) / 5


def convert_exposure(value):
    """Convert an ADC voltage (0-3.3V) to an exposure value (0-100)."""
    if value < 0.2:
        return 0
    elif value > 3.1:
        return 100
    else:
        return int((value / 3.1) * 100)


def get_battery():
    """Query the PiSugar battery daemon and return a formatted string.
    
    Returns formatted battery percentage (e.g., "BATTERY: 85%") or
    an empty string if the daemon is unavailable.
    """
    global BATTERY
    try:
        output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    except Exception:
        return ""
    if output:
        BATTERY = output.capitalize().strip("\n").split(" ")
        try:
            battery_value = int(float(BATTERY[1]))
        except (ValueError, IndexError):
            return "Invalid Battery Value"
        return f"BATTERY: {battery_value}%"
    return ""


def get_charging():
    """Check if the battery is currently charging."""
    output = popen('echo "get battery" | nc 127.0.0.1 8423 -q 1').read()
    if output:
        return 'battery_charging: true' in output
    return False


def preform_crop(args):
    """Crop a region from an image and save it. Used with multiprocessing Pool."""
    from PIL import Image
    image_buffer, region, output_path = args
    cropped = image_buffer.crop(region)
    cropped.save(output_path, quality=100, subsampling=0)
