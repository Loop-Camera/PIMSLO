import pytest
import os
import sys
import json
import tempfile
from unittest.mock import patch, MagicMock, mock_open

# The source_module fixture from conftest.py will load pimslo.py automatically
# We just need to use it in our tests

class TestHelperFunctions:
    """Tests for helper functions in pimslo.py"""
    
    def test_read_file_with_valid_json(self, source_module, tmp_path):
        """Test read_file with valid JSON content"""
        test_file = tmp_path / "test_config.json"
        test_data = {"key": "value", "number": 42}
        test_file.write_text(json.dumps(test_data))
        
        result = source_module.read_file(str(test_file))
        assert result == test_data
    
    def test_read_file_with_empty_file(self, source_module, tmp_path):
        """Test read_file with empty file"""
        test_file = tmp_path / "empty.json"
        test_file.write_text("")
        
        result = source_module.read_file(str(test_file))
        assert result is None
    
    def test_read_file_with_invalid_json(self, source_module, tmp_path):
        """Test read_file with invalid JSON"""
        test_file = tmp_path / "invalid.json"
        test_file.write_text("not valid json")
        
        result = source_module.read_file(str(test_file))
        assert result is None
    
    def test_save_file(self, source_module, tmp_path):
        """Test save_file function"""
        test_file = tmp_path / "save_test.json"
        test_data = {"test": "data", "count": 123}
        
        result = source_module.save_file(str(test_file), test_data)
        assert result is True
        
        # Verify file was written
        assert test_file.exists()
        written_content = test_file.read_text()
        assert "test" in written_content
    
    def test_get_hostname(self, source_module):
        """Test get_hostname function"""
        hostname = source_module.get_hostname()
        assert isinstance(hostname, str)
        assert len(hostname) > 0
    
    def test_read_and_increment_photo_number(self, source_module, tmp_path):
        """Test read_and_increment_photo_number function"""
        config_file = tmp_path / "config.json"
        test_config = {"photo_number": 5}
        config_file.write_text(json.dumps(test_config))
        
        result = source_module.read_and_increment_photo_number(str(config_file))
        assert result == 6
        
        # Verify config was updated
        updated_config = json.loads(config_file.read_text())
        assert updated_config["photo_number"] == 6
    
    def test_extract_number(self, source_module):
        """Test extract_number function"""
        assert source_module.extract_number("img_001.jpg") == 1
        assert source_module.extract_number("test_123.png") == 123
        assert source_module.extract_number("no_number.txt") == 0
    
    def test_is_usb_drive_with_usb_path(self, source_module):
        """Test is_usb_drive with USB path"""
        partition = MagicMock()
        partition.device = "/dev/sdb1"
        partition.mountpoint = "/media/usb"
        
        result = source_module.is_usb_drive(partition)
        assert result is True
    
    def test_is_usb_drive_with_media_path(self, source_module):
        """Test is_usb_drive with /media/ path"""
        partition = MagicMock()
        partition.device = "/dev/sda1"
        partition.mountpoint = "/media/test"
        
        result = source_module.is_usb_drive(partition)
        assert result is True
    
    def test_is_drive_writeable_with_writeable_path(self, source_module, tmp_path):
        """Test is_drive_writeable with writeable path"""
        result = source_module.is_drive_writeable(str(tmp_path))
        assert result is True
    
    def test_is_drive_writeable_with_readonly_path(self, source_module):
        """Test is_drive_writeable with non-existent path"""
        result = source_module.is_drive_writeable("/nonexistent/path")
        assert result is False
    
    def test_check_usb_drives(self, source_module):
        """Test check_usb_drives function"""
        with patch('shutil.disk_usage') as mock_disk:
            mock_partition = MagicMock()
            mock_partition.device = "/dev/sdb1"
            mock_partition.mountpoint = "/media/usb"
            
            with patch('psutil.disk_partitions', return_value=[mock_partition]):
                result = source_module.check_usb_drives()
                assert isinstance(result, list)
    
    def test_get_charging(self, source_module):
        """Test get_charging function"""
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = MagicMock()
            mock_run.return_value.stdout = "Charging\n"
            
            result = source_module.get_charging()
            assert isinstance(result, bool)
    
    def test_convert_brightness(self, source_module):
        """Test convert_brightness function"""
        # Test with value in range 0-255
        result = source_module.convert_brightness(128)
        assert 0 <= result <= 15
    
    def test_convert_exposure(self, source_module):
        """Test convert_exposure function"""
        result = source_module.convert_exposure(100)
        assert isinstance(result, int)
    
    def test_get_battery(self, source_module):
        """Test get_battery function"""
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = MagicMock()
            mock_run.return_value.stdout = "85%\n"
            
            result = source_module.get_battery()
            assert isinstance(result, int)
    
    def test_preform_crop(self, source_module):
        """Test preform_crop function"""
        args = {
            'input_file': 'test.jpg',
            'output_file': 'output.jpg',
            'left': 10,
            'top': 20,
            'right': 100,
            'bottom': 200
        }
        
        with patch('PIL.Image.open') as mock_open:
            mock_img = MagicMock()
            mock_img.crop.return_value = mock_img
            mock_img.save = MagicMock()
            mock_open.return_value = mock_img
            
            result = source_module.preform_crop(args)
            assert result is True


class TestPIMSLOClass:
    """Tests for the PIMSLO class"""
    
    def test_init(self, source_module):
        """Test PIMSLO initialization"""
        pimslo = source_module.PIMSLO()
        assert pimslo.debug is True
        assert pimslo.config is not None
    
    def test_create_filename(self, source_module):
        """Test create_filename method"""
        pimslo = source_module.PIMSLO()
        pimslo.config = {
            'format': 'gif',
            'photo_number': 1,
            'parralax_strength': 'Normal'
        }
        
        filename = pimslo.create_filename()
        assert isinstance(filename, str)
        assert 'gif' in filename.lower() or 'jpg' in filename.lower()
    
    def test_record_gif(self, source_module):
        """Test record_gif method"""
        pimslo = source_module.PIMSLO()
        pimslo.config = {
            'format': 'gif',
            'gif_framerate': 15,
            'resolution': [1920, 1080]
        }
        
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            with patch('pimslo.glob.glob', return_value=[]):
                result = pimslo.record_gif()
                assert result is True
    
    def test_record_video(self, source_module):
        """Test record_video method"""
        pimslo = source_module.PIMSLO()
        pimslo.config = {
            'format': 'mp4',
            'vid_framerate': 30,
            'resolution': [1920, 1080]
        }
        
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            with patch('pimslo.glob.glob', return_value=[]):
                result = pimslo.record_video()
                assert result is True
    
    def test_crop_video(self, source_module):
        """Test crop_video method"""
        pimslo = source_module.PIMSLO()
        pimslo.config = {
            'video_crop_left': 0,
            'video_crop_top': 0,
            'video_crop_right': 0,
            'video_crop_bottom': 0
        }
        
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            result = pimslo.crop_video()
            assert result is True
    
    def test_extract_frames(self, source_module):
        """Test extract_frames method"""
        pimslo = source_module.PIMSLO()
        
        video_names = ['test.mp4']
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            with patch('pimslo.glob.glob', return_value=['frame_0001.jpg']):
                result = pimslo.extract_frames(video_names)
                assert result is True
    
    def test_reorder_and_combine_frames(self, source_module):
        """Test reorder_and_combine_frames method"""
        pimslo = source_module.PIMSLO()
        pimslo.config = {
            'format': 'gif',
            'gif_framerate': 15,
            'parralax_strength': 'Normal'
        }
        
        video_names = ['test.mp4']
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            result = pimslo.reorder_and_combine_frames(video_names)
            assert result is True
    
    def test_restart_app(self, source_module):
        """Test restart_app method"""
        pimslo = source_module.PIMSLO()
        
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            result = pimslo.restart_app()
            assert result is True
    
    def test_run_method(self, source_module):
        """Test run method (main loop)"""
        pimslo = source_module.PIMSLO()
        pimslo.stop_event = MagicMock()
        pimslo.stop_event.wait.side_effect = [False, True]  # Run once then stop
        
        # Test that run doesn't raise exceptions
        pimslo.run()


class TestConfigValidation:
    """Tests for config validation"""
    
    def test_config_with_valid_parralax_strength(self, source_module, tmp_path):
        """Test config validation with valid parralax_strength"""
        config_file = tmp_path / "config.json"
        test_config = {
            'parralax_strength': 'Normal',
            'format': 'gif',
            'resolution': [1920, 1080],
            'gif_framerate': 15,
            'vid_framerate': 30
        }
        config_file.write_text(json.dumps(test_config))
        
        pimslo = source_module.PIMSLO()
        assert pimslo.config['parralax_strength'] == 'Normal'
    
    def test_config_with_invalid_parralax_strength(self, source_module, tmp_path):
        """Test config validation with invalid parralax_strength"""
        config_file = tmp_path / "config.json"
        test_config = {
            'parralax_strength': 'Invalid',
            'format': 'gif',
            'resolution': [1920, 1080],
            'gif_framerate': 15,
            'vid_framerate': 30
        }
        config_file.write_text(json.dumps(test_config))
        
        pimslo = source_module.PIMSLO()
        # Should use default when invalid
        assert pimslo.config['parralax_strength'] in ['None', 'Low', 'Normal', 'High']
    
    def test_config_with_valid_format(self, source_module, tmp_path):
        """Test config validation with valid format"""
        config_file = tmp_path / "config.json"
        test_config = {
            'parralax_strength': 'Normal',
            'format': 'mp4',
            'resolution': [1280, 720],
            'gif_framerate': 15,
            'vid_framerate': 30
        }
        config_file.write_text(json.dumps(test_config))
        
        pimslo = source_module.PIMSLO()
        assert pimslo.config['format'] == 'mp4'
    
    def test_config_with_missing_keys(self, source_module, tmp_path):
        """Test config validation with missing keys"""
        config_file = tmp_path / "config.json"
        test_config = {
            'parralax_strength': 'Normal'
        }
        config_file.write_text(json.dumps(test_config))
        
        pimslo = source_module.PIMSLO()
        # Should have filled in missing keys
        assert 'format' in pimslo.config
        assert 'resolution' in pimslo.config


class TestEdgeCases:
    """Tests for edge cases and error handling"""
    
    def test_read_file_with_nonexistent_file(self, source_module):
        """Test read_file with nonexistent file"""
        result = source_module.read_file("/nonexistent/file.json")
        assert result is None
    
    def test_save_file_with_invalid_path(self, source_module):
        """Test save_file with invalid path"""
        result = source_module.save_file("/readonly/dir/file.json", {"test": "data"})
        assert result is False
    
    def test_extract_number_with_empty_string(self, source_module):
        """Test extract_number with empty string"""
        result = source_module.extract_number("")
        assert result == 0
    
    def test_get_window_id(self, source_module):
        """Test get_window_id function"""
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("12345", "")
            mock_proc.returncode = 0
            mock_popen.return_value = mock_proc
            
            result = source_module.get_window_id("test_command")
            assert result == "12345"
    
    def test_get_window_id_with_error(self, source_module):
        """Test get_window_id with error"""
        with patch('pimslo.subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.communicate.return_value = ("", "error")
            mock_proc.returncode = 1
            mock_popen.return_value = mock_proc
            
            result = source_module.get_window_id("test_command")
            assert result == ""
