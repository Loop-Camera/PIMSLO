import pytest
import os
import json
import tempfile
import shutil
from unittest.mock import patch, MagicMock

# NOTE: Use the source_module fixture to import project source files:
# def test_some_function(source_module):
#     result = source_module.some_function(args)
#     assert result == expected


class TestReadFile:
    """Test read_file function."""
    
    def test_read_valid_json_file(self, source_module, tmp_path):
        """Test reading a valid JSON file."""
        test_file = tmp_path / "test.json"
        test_data = {"key": "value", "number": 42}
        test_file.write_text(json.dumps(test_data))
        
        result = source_module.read_file(str(test_file))
        assert result == test_data
    
    def test_read_nonexistent_file(self, source_module, tmp_path):
        """Test reading a nonexistent file returns empty dict."""
        result = source_module.read_file(str(tmp_path / "nonexistent.json"))
        assert result == {}
    
    def test_read_corrupted_json_file(self, source_module, tmp_path):
        """Test reading a corrupted JSON file returns empty dict."""
        test_file = tmp_path / "corrupted.json"
        test_file.write_text("{invalid json content}")
        
        result = source_module.read_file(str(test_file))
        assert result == {}


class TestSaveFile:
    """Test save_file function."""
    
    def test_save_valid_data(self, source_module, tmp_path):
        """Test saving valid data to a file."""
        test_file = tmp_path / "saved.json"
        test_data = {"key": "value", "number": 42}
        
        source_module.save_file(str(test_file), test_data)
        
        assert test_file.exists()
        with open(test_file) as f:
            loaded_data = json.load(f)
        assert loaded_data == test_data
    
    def test_save_empty_data(self, source_module, tmp_path):
        """Test saving empty dict."""
        test_file = tmp_path / "empty.json"
        
        source_module.save_file(str(test_file), {})
        
        assert test_file.exists()
        with open(test_file) as f:
            loaded_data = json.load(f)
        assert loaded_data == {}


class TestGetHostname:
    """Test get_hostname function."""
    
    def test_get_hostname(self, source_module):
        """Test hostname retrieval."""
        hostname = source_module.get_hostname()
        assert isinstance(hostname, str)
        assert len(hostname) > 0


class TestExtractNumber:
    """Test extract_number function."""
    
    def test_extract_number_with_digits(self, source_module):
        """Test extracting number from filename with digits."""
        assert source_module.extract_number("image_123.jpg") == 123
        assert source_module.extract_number("test456file.png") == 456
        assert source_module.extract_number("001.gif") == 1
    
    def test_extract_number_no_digits(self, source_module):
        """Test extracting number from filename without digits."""
        assert source_module.extract_number("image.jpg") == 0
        assert source_module.extract_number("test.png") == 0


class TestIsUsbDrive:
    """Test is_usb_drive function."""
    
    def test_is_usb_drive_with_usb_device(self, source_module):
        """Test USB drive detection with USB device."""
        mock_partition = MagicMock()
        mock_partition.device = "/dev/sdb1"
        mock_partition.mountpoint = "/media/pi/USB"
        
        assert source_module.is_usb_drive(mock_partition) is True
    
    def test_is_usb_drive_with_media_mount(self, source_module):
        """Test USB drive detection with /media/ mountpoint."""
        mock_partition = MagicMock()
        mock_partition.device = "/dev/sda1"
        mock_partition.mountpoint = "/media/usb"
        
        assert source_module.is_usb_drive(mock_partition) is True
    
    def test_is_usb_drive_not_usb(self, source_module):
        """Test non-USB drive detection."""
        mock_partition = MagicMock()
        mock_partition.device = "/dev/mmcblk0p1"
        mock_partition.mountpoint = "/"
        
        assert source_module.is_usb_drive(mock_partition) is False
    
    def test_is_usb_drive_with_attribute_error(self, source_module):
        """Test is_usb_drive handles AttributeError."""
        mock_partition = object()  # Object without required attributes
        
        assert source_module.is_usb_drive(mock_partition) is False


class TestIsDriveWriteable:
    """Test is_drive_writeable function."""
    
    def test_is_drive_writeable_true(self, source_module, tmp_path):
        """Test writeable drive."""
        assert source_module.is_drive_writeable(str(tmp_path)) is True
    
    def test_is_drive_writeable_false(self, source_module):
        """Test non-writeable drive."""
        # Test with a path that should not be writeable
        assert source_module.is_drive_writeable("/root/nonexistent") is False


class TestConvertBrightness:
    """Test convert_brightness function."""
    
    def test_convert_brightness_low(self, source_module):
        """Test brightness conversion for low values."""
        assert source_module.convert_brightness(0.0) == -1.0
        assert source_module.convert_brightness(0.1) == -1.0
        assert source_module.convert_brightness(0.2) == -1.0
    
    def test_convert_brightness_high(self, source_module):
        """Test brightness conversion for high values."""
        assert source_module.convert_brightness(3.1) == 1.0
        assert source_module.convert_brightness(5.0) == 1.0
    
    def test_convert_brightness_middle(self, source_module):
        """Test brightness conversion for middle values."""
        # Values between 0.2 and 3.1 should be scaled to -1 to 1
        result = source_module.convert_brightness(1.65)  # Middle of range
        assert -1.0 <= result <= 1.0


class TestConvertExposure:
    """Test convert_exposure function."""
    
    def test_convert_exposure_low(self, source_module):
        """Test exposure conversion for low values."""
        assert source_module.convert_exposure(0.0) == 0
        assert source_module.convert_exposure(0.2) == 0
    
    def test_convert_exposure_high(self, source_module):
        """Test exposure conversion for high values."""
        assert source_module.convert_exposure(3.1) == 100
        assert source_module.convert_exposure(5.0) == 100
    
    def test_convert_exposure_middle(self, source_module):
        """Test exposure conversion for middle values."""
        # Values between 0.2 and 3.1 should be scaled to 0-100
        result = source_module.convert_exposure(1.65)
        assert 0 <= result <= 100


class TestPreformCrop:
    """Test preform_crop function."""
    
    def test_preform_crop(self, source_module, tmp_path):
        """Test image cropping."""
        from PIL import Image
        
        # Create a test image
        test_image = Image.new('RGB', (100, 100), color='red')
        region = (10, 10, 50, 50)  # x1, y1, x2, y2
        output_path = str(tmp_path / "cropped.jpg")
        
        args = (test_image, region, output_path)
        result = source_module.preform_crop(args)
        
        assert result is not None
        assert os.path.exists(output_path)


class TestGetWindowId:
    """Test get_window_id function."""
    
    def test_get_window_id(self, source_module):
        """Test window ID retrieval."""
        # This function uses subprocess, so we need to mock it
        with patch('subprocess.Popen') as mock_popen:
            mock_process = MagicMock()
            mock_process.communicate.return_value = ('12345', None)
            mock_popen.return_value = mock_process
            
            result = source_module.get_window_id("test_command")
            assert result == "12345"


class TestReadAndIncrementPhotoNumber:
    """Test read_and_increment_photo_number function."""
    
    def test_read_and_increment_valid(self, source_module, tmp_path):
        """Test incrementing photo number."""
        config_file = tmp_path / "config.json"
        test_config = {"photo_number": 5}
        
        # Save initial config
        source_module.save_file(str(config_file), test_config)
        
        # Patch the config file path
        with patch.object(source_module, 'PIMSLO_CONFIG_FILE', str(config_file)):
            result = source_module.read_and_increment_photo_number(test_config.copy())
            assert result == 5
            
            # Verify photo number was incremented
            with open(config_file) as f:
                updated_config = json.load(f)
            assert updated_config["photo_number"] == 6
    
    def test_read_and_increment_missing_photo_number(self, source_module, tmp_path):
        """Test incrementing with missing photo number."""
        config_file = tmp_path / "config.json"
        test_config = {"other_key": "value"}
        
        source_module.save_file(str(config_file), test_config)
        
        with patch.object(source_module, 'PIMSLO_CONFIG_FILE', str(config_file)):
            result = source_module.read_and_increment_photo_number(test_config.copy())
            # Should return random number when photo_number is missing
            assert 1 <= result <= 999999


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
