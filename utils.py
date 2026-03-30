"""PIMSLO utility functions — config I/O, hostname, USB detection, conversions.

This module provides shared utility functions used across the PIMSLO application.
Functions include file I/O, system info retrieval, hardware conversions, and
battery monitoring via PiSugar daemon.
"""
import os
import json
import socket
import re
import random
import logging
from typing import Any, Optional, Dict, Union, Tuple

# Import psutil here to avoid circular dependencies
import psutil

# Configure logging
logger = logging.getLogger(__name__)

# Global battery state (used by get_battery)
BATTERY: Optional[list] = None


def read_file(path: str) -> Dict[str, Any]:
    """Read a JSON file and return the parsed dict. Returns {} on any error.
    
    Args:
        path: Path to the JSON file to read.
        
    Returns:
        Parsed JSON dict, or empty dict on error.
    """
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error("File not found: %s", path)
        return {}
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in file %s: %s", path, e)
        return {}
    except PermissionError:
        logger.error("Permission denied reading file: %s", path)
        return {}
    except Exception as e:
        logger.error("Error reading file %s: %s", path, e)
        return {}


def save_file(path: str, data: Dict[str, Any]) -> bool:
    """Save a dict to a JSON file.
    
    Args:
        path: Path to the JSON file to write.
        data: Dictionary to serialize to JSON.
        
    Returns:
        True if successful, False otherwise.
    """
    logger.info("Saving config to: %s", path)
    try:
        with open(path, 'w') as f:
            json.dump(data, f, indent=4)
        return True
    except PermissionError:
        logger.error("Permission denied writing to: %s", path)
        return False
    except OSError as e:
        logger.error("OS error saving file %s: %s", path, e)
        return False
    except Exception as e:
        logger.error("Error saving file %s: %s", path, e)
        return False


def get_hostname() -> str:
    """Return the capitalized system hostname.
    
    Returns:
        Upper-case hostname string.
    """
    try:
        return socket.gethostname().upper()
    except Exception as e:
        logger.error("Error getting hostname: %s", e)
        return "UNKNOWN"


def extract_number(file: str) -> int:
    """Extract the first number from a filename string.
    
    Args:
        file: Filename string to extract number from.
        
    Returns:
        First number found, or 0 if no digits present.
    """
    if not file:
        return 0
    match = re.search(r'\d+', file)
    return int(match.group()) if match else 0


def read_and_increment_photo_number(
    config: Dict[str, Any], 
    config_path: str
) -> int:
    """Read the current photo number, increment it, save, and return the old value.
    
    Args:
        config: Configuration dictionary containing photo_number.
        config_path: Path to the config file for saving.
        
    Returns:
        The photo number before incrementing, or random number on error.
    """
    try:
        photo_number = config.get("photo_number")
        if photo_number is None:
            logger.warning("photo_number not found in config, generating random")
            return random.randint(1, 999999)
        
        config["photo_number"] = photo_number + 1
        if not save_file(config_path, config):
            # Rollback on save failure
            config["photo_number"] = photo_number
            return photo_number
        
        return photo_number
    except Exception as e:
        logger.error("Error in read_and_increment_photo_number: %s", e)
        return random.randint(1, 999999)


def is_usb_drive(partition: Any) -> bool:
    """Check if a disk partition is a USB drive.
    
    Args:
        partition: psutil.disk_partitions() partition object.
        
    Returns:
        True if partition appears to be USB/media, False otherwise.
    """
    try:
        device = getattr(partition, 'device', '')
        mountpoint = getattr(partition, 'mountpoint', '')
        if 'usb' in device.lower() or '/media/' in mountpoint:
            return True
    except AttributeError as e:
        logger.debug("AttributeError checking partition: %s", e)
    return False


def is_drive_writeable(mountpoint: str) -> bool:
    """Check if a mountpoint is writable by creating and removing a test file.
    
    Args:
        mountpoint: Path to the mountpoint to test.
        
    Returns:
        True if writable, False if not or on error.
    """
    if not mountpoint:
        return False
    
    test_file = os.path.join(mountpoint, "write_test.txt")
    try:
        with open(test_file, 'w') as f:
            f.write('test')
        os.remove(test_file)
        return True
    except PermissionError:
        logger.debug("Mountpoint not writable (permission denied): %s", mountpoint)
        return False
    except OSError as e:
        logger.debug("OS error checking writeable mountpoint %s: %s", mountpoint, e)
        return False
    except Exception as e:
        logger.error("Unexpected error checking mountpoint %s: %s", mountpoint, e)
        return False


def check_usb_drives() -> Optional[str]:
    """Find a writable USB drive and return its mountpoint.
    
    Returns:
        Mountpoint path if found, None otherwise.
    """
    try:
        partitions = psutil.disk_partitions()
        for partition in partitions:
            if is_usb_drive(partition):
                if is_drive_writeable(partition.mountpoint):
                    logger.info("Found writable USB drive at: %s", partition.mountpoint)
                    return partition.mountpoint
    except Exception as e:
        logger.error("Error scanning for USB drives: %s", e)
    return None


def convert_brightness(value: float) -> float:
    """Convert an ADC voltage (0-3.3V) to a brightness value (-1.0 to 1.0).
    
    Args:
        value: ADC voltage reading in volts.
        
    Returns:
        Normalized brightness value between -1.0 and 1.0.
    """
    if value < 0.2:
        return -1.0
    elif value > 3.1:
        return 1.0
    else:
        scaled_value = (value / 3.1) * 2 - 1
        rounded_value = round(scaled_value, 1)
        return round(rounded_value * 5) / 5


def convert_exposure(value: float) -> int:
    """Convert an ADC voltage (0-3.3V) to an exposure value (0-100).
    
    Args:
        value: ADC voltage reading in volts.
        
    Returns:
        Exposure value between 0 and 100.
    """
    if value < 0.2:
        return 0
    elif value > 3.1:
        return 100
    else:
        return int((value / 3.1) * 100)


def get_battery() -> str:
    """Query the PiSugar battery daemon and return a formatted string.
    
    Connects to the PiSugar TCP socket on port 8423 and queries battery status.
    Uses socket directly instead of popen/nc for better error handling.
    
    Returns:
        Formatted battery string like "BATTERY: 85%", or empty string on error.
    """
    global BATTERY
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(2.0)
            sock.connect(('127.0.0.1', 8423))
            sock.sendall(b'get battery\n')
            output = sock.recv(1024).decode().strip()
        
        if output:
            # Parse output format: "Battery: 85.0" -> split by space, join rest
            parts = output.split()
            if len(parts) >= 2:
                BATTERY = parts
                try:
                    battery_value = int(float(parts[1]))
                    logger.debug("Battery status: %s", output)
                    return f"BATTERY: {battery_value}%"
                except (ValueError, IndexError) as e:
                    logger.warning("Invalid battery response format: %s", e)
                    return "Invalid Battery Value"
            logger.warning("Unexpected battery response format: %s", output)
            return ""
        return ""
    except socket.timeout:
        logger.warning("PiSugar battery daemon timeout (port 8423)")
        return ""
    except ConnectionRefusedError:
        logger.warning("PiSugar battery daemon not running (port 8423)")
        return ""
    except Exception as e:
        logger.error("Error querying battery: %s", e)
        return ""


def get_charging() -> bool:
    """Check if the battery is currently charging.
    
    Returns:
        True if charging, False otherwise.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(2.0)
            sock.connect(('127.0.0.1', 8423))
            sock.sendall(b'get battery\n')
            output = sock.recv(1024).decode()
        
        return 'battery_charging: true' in output.lower() if output else False
    except socket.timeout:
        logger.debug("PiSugar battery daemon timeout")
        return False
    except ConnectionRefusedError:
        logger.debug("PiSugar battery daemon not running")
        return False
    except Exception as e:
        logger.debug("Error checking charging status: %s", e)
        return False


def perform_crop(args: Tuple[Any, Tuple[int, int, int, int], str]) -> None:
    """Crop a region from an image and save it. Used with multiprocessing Pool.
    
    Args:
        args: Tuple of (image_buffer, region, output_path) where:
            - image_buffer: PIL Image object
            - region: Tuple of (left, top, right, bottom) crop coordinates
            - output_path: File path to save cropped image
    """
    from PIL import Image
    
    image_buffer, region, output_path = args
    try:
        cropped = image_buffer.crop(region)
        cropped.save(output_path, quality=100, subsampling=0)
        logger.debug("Cropped image saved to: %s", output_path)
    except Exception as e:
        logger.error("Error in perform_crop: %s", e)
