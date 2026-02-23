"""test_pimslo_functions.py — Tests for standalone functions in pimslo.py."""
import pytest
import os
import json
import tempfile
import shutil
from unittest.mock import patch, MagicMock


def test_get_hostname(source_module):
    """Test hostname extraction."""
    hostname = source_module.get_hostname()
    assert isinstance(hostname, str)
    assert len(hostname) > 0


def test_read_file_existing(source_module, tmp_path):
    """Test reading an existing JSON file."""
    # Create a temporary JSON file
    test_file = tmp_path / "test.json"
    test_data = {"key": "value", "number": 42}
    test_file.write_text(json.dumps(test_data))
    
    result = source_module.read_file(str(test_file))
    assert result == test_data


def test_read_file_nonexistent(source_module, tmp_path):
    """Test reading a non-existent file returns empty dict."""
    nonexistent_file = tmp_path / "nonexistent.json"
    result = source_module.read_file(str(nonexistent_file))
    assert result == {}


def test_read_file_corrupt_json(source_module, tmp_path):
    """Test reading a file with invalid JSON returns empty dict."""
    test_file = tmp_path / "corrupt.json"
    test_file.write_text("{invalid json}")
    
    result = source_module.read_file(str(test_file))
    assert result == {}


def test_save_file(source_module, tmp_path):
    """Test saving data to a JSON file."""
    test_file = tmp_path / "saved.json"
    test_data = {"test": "data", "count": 123}
    
    source_module.save_file(str(test_file), test_data)
    
    # Verify file was created and contains correct data
    assert test_file.exists()
    content = test_file.read_text()
    saved_data = json.loads(content)
    assert saved_data == test_data


def test_extract_number_with_digits(source_module):
    """Test extracting numbers from filenames with digits."""
    assert source_module.extract_number("image123.jpg") == 123
    assert source_module.extract_number("file_456_test.png") == 456
    assert source_module.extract_number("001.gif") == 1


def test_extract_number_without_digits(source_module):
    """Test extracting numbers from filenames without digits returns 0."""
    assert source_module.extract_number("image.jpg") == 0
    assert source_module.extract_number("file.png") == 0


def test_is_usb_drive_with_usb_device(source_module):
    """Test USB drive detection with USB device."""
    partition = MagicMock()
    partition.device = "/dev/sdb1"
    partition.mountpoint = "/media/pi/USB"
    
    assert source_module.is_usb_drive(partition) == True


def test_is_usb_drive_with_media_path(source_module):
    """Test USB drive detection with /media/ path."""
    partition = MagicMock()
    partition.device = "/dev/mmcblk0p1"
    partition.mountpoint = "/media/pi/SDCARD"
    
    assert source_module.is_usb_drive(partition) == True


def test_is_usb_drive_without_usb(source_module):
    """Test USB drive detection for non-USB devices."""
    partition = MagicMock()
    partition.device = "/dev/mmcblk0p1"
    partition.mountpoint = "/"
    
    assert source_module.is_usb_drive(partition) == False


def test_is_usb_drive_no_attributes(source_module):
    """Test USB drive detection with missing attributes."""
    partition = object()  # Object without device/mountpoint attributes
    
    assert source_module.is_usb_drive(partition) == False


def test_is_drive_writeable(source_module, tmp_path):
    """Test drive writeability check."""
    assert source_module.is_drive_writeable(str(tmp_path)) == True


def test_is_drive_writeable_readonly(source_module, tmp_path):
    """Test drive writeability check on read-only directory."""
    # Create a read-only directory
    readonly_dir = tmp_path / "readonly"
    readonly_dir.mkdir()
    readonly_dir.chmod(0o444)
    
    assert source_module.is_drive_writeable(str(readonly_dir)) == False


@patch('pimslo.psutil.disk_partitions')
def test_check_usb_drives_with_writable_usb(mock_partitions, source_module, tmp_path):
    """Test USB drive detection with writable USB drive."""
    partition = MagicMock()
    partition.device = "/dev/sdb1"
    partition.mountpoint = str(tmp_path)
    mock_partitions.return_value = [partition]
    
    result = source_module.check_usb_drives()
    assert result == str(tmp_path)


@patch('pimslo.psutil.disk_partitions')
def test_check_usb_drives_with_usb_no_write(mock_partitions, source_module, tmp_path):
    """Test USB drive detection with non-writable USB drive."""
    readonly_dir = tmp_path / "readonly"
    readonly_dir.mkdir()
    readonly_dir.chmod(0o444)
    
    partition = MagicMock()
    partition.device = "/dev/sdb1"
    partition.mountpoint = str(readonly_dir)
    mock_partitions.return_value = [partition]
    
    result = source_module.check_usb_drives()
    assert result is None


def test_convert_brightness_low(source_module):
    """Test brightness conversion for low values."""
    assert source_module.convert_brightness(0.0) == -1.0
    assert source_module.convert_brightness(0.1) == -1.0
    assert source_module.convert_brightness(0.2) == -1.0


def test_convert_brightness_high(source_module):
    """Test brightness conversion for high values."""
    assert source_module.convert_brightness(3.2) == 1.0
    assert source_module.convert_brightness(5.0) == 1.0


def test_convert_brightness_middle(source_module):
    """Test brightness conversion for middle values."""
    # Test a few values in the middle range
    result = source_module.convert_brightness(1.55)
    assert -1.0 <= result <= 1.0


def test_convert_exposure_low(source_module):
    """Test exposure conversion for low values."""
    assert source_module.convert_exposure(0.0) == 0
    assert source_module.convert_exposure(0.1) == 0
    assert source_module.convert_exposure(0.2) == 0


def test_convert_exposure_high(source_module):
    """Test exposure conversion for high values."""
    assert source_module.convert_exposure(3.2) == 100
    assert source_module.convert_exposure(5.0) == 100


def test_convert_exposure_middle(source_module):
    """Test exposure conversion for middle values."""
    # Test a few values in the middle range
    assert source_module.convert_exposure(1.55) == 50
    assert source_module.convert_exposure(0.775) == 25


@patch('pimslo.popen')
def test_get_battery_success(mock_popen, source_module):
    """Test battery reading with valid response."""
    mock_process = MagicMock()
    mock_process.read.return_value = "battery: 85\n"
    mock_popen.return_value = mock_process
    
    result = source_module.get_battery()
    assert "BATTERY: 85%" in result


@patch('pimslo.popen')
def test_get_battery_empty(mock_popen, source_module):
    """Test battery reading with empty response."""
    mock_process = MagicMock()
    mock_process.read.return_value = ""
    mock_popen.return_value = mock_process
    
    result = source_module.get_battery()
    assert result == ""


def test_read_and_increment_photo_number(source_module, tmp_path):
    """Test photo number increment functionality."""
    config_file = tmp_path / "test-config.json"
    source_module.PIMSLO_CONFIG_FILE = str(config_file)
    
    # Create initial config
    initial_config = {"photo_number": 5}
    source_module.save_file(str(config_file), initial_config)
    
    # Read and increment
    photo_num = source_module.read_and_increment_photo_number(initial_config)
    assert photo_num == 5
    
    # Verify file was updated
    updated_config = source_module.read_file(str(config_file))
    assert updated_config["photo_number"] == 6


def test_read_and_increment_photo_number_missing(source_module, tmp_path):
    """Test photo number increment with missing photo_number."""
    config_file = tmp_path / "test-config.json"
    source_module.PIMSLO_CONFIG_FILE = str(config_file)
    
    # Create config without photo_number
    initial_config = {"other_key": "value"}
    source_module.save_file(str(config_file), initial_config)
    
    # Read and increment should return random number
    photo_num = source_module.read_and_increment_photo_number(initial_config)
    assert isinstance(photo_num, int)
    assert 1 <= photo_num <= 999999
