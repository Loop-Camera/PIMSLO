"""Test utility functions from pimslo.py."""
import os
import sys
import json
import pytest
import tempfile
import shutil
import importlib.util
from unittest.mock import patch, MagicMock

# Load pimslo module with side effects suppressed
_module_path = os.path.join(os.path.dirname(__file__), '..', 'pimslo.py')
spec = importlib.util.spec_from_file_location("pimslo", os.path.abspath(_module_path))
pimslo = importlib.util.module_from_spec(spec)

with patch('os.popen', return_value=MagicMock(read=MagicMock(return_value=''))):
    spec.loader.exec_module(pimslo)

pytestmark = pytest.mark.mock


# --- read_file ---

class TestReadFile:
    def test_valid_json(self, tmp_path):
        data = {"key": "value", "num": 42}
        f = tmp_path / "test.json"
        f.write_text(json.dumps(data))
        result = pimslo.read_file(str(f))
        assert result == data

    def test_missing_file(self):
        result = pimslo.read_file('/nonexistent/path/file.json')
        assert result == {}

    def test_invalid_json(self, tmp_path):
        f = tmp_path / "bad.json"
        f.write_text("not valid json {{{")
        result = pimslo.read_file(str(f))
        assert result == {}

    def test_empty_file(self, tmp_path):
        f = tmp_path / "empty.json"
        f.write_text("")
        result = pimslo.read_file(str(f))
        assert result == {}


# --- save_file ---

class TestSaveFile:
    def test_creates_json(self, tmp_path):
        data = {"hello": "world"}
        f = tmp_path / "out.json"
        pimslo.save_file(str(f), data)
        with open(str(f)) as fh:
            assert json.load(fh) == data

    def test_overwrites_existing(self, tmp_path):
        f = tmp_path / "out.json"
        pimslo.save_file(str(f), {"old": True})
        pimslo.save_file(str(f), {"new": True})
        with open(str(f)) as fh:
            result = json.load(fh)
        assert result == {"new": True}
        assert "old" not in result


# --- get_hostname ---

class TestGetHostname:
    def test_returns_uppercase(self):
        result = pimslo.get_hostname()
        assert result == result.upper()
        assert len(result) > 0

    def test_returns_string(self):
        assert isinstance(pimslo.get_hostname(), str)


# --- extract_number ---

class TestExtractNumber:
    def test_with_digits(self):
        assert pimslo.extract_number("PIMSLO000123.gif") == 123

    def test_no_digits(self):
        assert pimslo.extract_number("nodigits") == 0

    def test_multiple_numbers(self):
        assert pimslo.extract_number("test123abc456") == 123

    def test_leading_zeros(self):
        assert pimslo.extract_number("file007.png") == 7

    def test_empty_string(self):
        assert pimslo.extract_number("") == 0


# --- is_usb_drive ---

class TestIsUsbDrive:
    def test_usb_device(self):
        partition = MagicMock()
        partition.device = '/dev/sda1-usb'
        partition.mountpoint = '/mnt/sda1'
        assert pimslo.is_usb_drive(partition) is True

    def test_media_mount(self):
        partition = MagicMock()
        partition.device = '/dev/sdb1'
        partition.mountpoint = '/media/pi/USBDRIVE'
        assert pimslo.is_usb_drive(partition) is True

    def test_normal_partition(self):
        partition = MagicMock()
        partition.device = '/dev/mmcblk0p2'
        partition.mountpoint = '/'
        assert pimslo.is_usb_drive(partition) is False

    def test_no_attributes(self):
        assert pimslo.is_usb_drive(None) is False


# --- is_drive_writeable ---

class TestIsDriveWriteable:
    def test_writable_directory(self, tmp_path):
        assert pimslo.is_drive_writeable(str(tmp_path)) is True

    def test_nonexistent_directory(self):
        assert pimslo.is_drive_writeable('/nonexistent/dir/xyz') is False

    def test_cleans_up_test_file(self, tmp_path):
        pimslo.is_drive_writeable(str(tmp_path))
        assert not os.path.exists(os.path.join(str(tmp_path), "write_test.txt"))


# --- convert_brightness ---

class TestConvertBrightness:
    def test_below_min(self):
        assert pimslo.convert_brightness(0.0) == -1.0
        assert pimslo.convert_brightness(0.1) == -1.0
        assert pimslo.convert_brightness(0.19) == -1.0

    def test_above_max(self):
        assert pimslo.convert_brightness(3.2) == 1.0
        assert pimslo.convert_brightness(5.0) == 1.0

    def test_mid_range(self):
        result = pimslo.convert_brightness(1.55)
        assert -1.0 <= result <= 1.0

    def test_returns_float(self):
        assert isinstance(pimslo.convert_brightness(1.0), float)

    def test_boundary_low(self):
        result = pimslo.convert_brightness(0.2)
        assert -1.0 <= result <= 1.0

    def test_boundary_high(self):
        result = pimslo.convert_brightness(3.1)
        assert -1.0 <= result <= 1.0


# --- convert_exposure ---

class TestConvertExposure:
    def test_below_min(self):
        assert pimslo.convert_exposure(0.0) == 0
        assert pimslo.convert_exposure(0.1) == 0

    def test_above_max(self):
        assert pimslo.convert_exposure(3.2) == 100
        assert pimslo.convert_exposure(5.0) == 100

    def test_mid_range(self):
        result = pimslo.convert_exposure(1.55)
        assert 0 <= result <= 100
        assert result == int((1.55 / 3.1) * 100)

    def test_returns_int(self):
        assert isinstance(pimslo.convert_exposure(1.0), int)


# --- get_battery ---

class TestGetBattery:
    def test_valid_response(self):
        import utils
        mock_sock = MagicMock()
        mock_sock.__enter__.return_value.recv.return_value = b'battery: 85.0'
        mock_sock.__exit__.return_value = None
        with patch('utils.socket.socket', return_value=mock_sock):
            result = utils.get_battery()
            assert 'BATTERY' in result
            assert '85' in result

    def test_no_response(self):
        import utils
        mock_sock = MagicMock()
        mock_sock.__enter__.return_value.recv.return_value = b''
        mock_sock.__exit__.return_value = None
        with patch('utils.socket.socket', return_value=mock_sock):
            result = utils.get_battery()
            assert result == ""

    def test_invalid_value(self):
        import utils
        mock_sock = MagicMock()
        mock_sock.__enter__.return_value.recv.return_value = b'battery: abc'
        mock_sock.__exit__.return_value = None
        with patch('utils.socket.socket', return_value=mock_sock):
            result = utils.get_battery()
            assert result == "Invalid Battery Value"


# --- perform_crop ---

class TestPerformCrop:
    def test_crops_and_saves(self, tmp_path):
        import utils
        from PIL import Image
        img = Image.new('RGB', (200, 200), (128, 128, 128))
        region = (10, 10, 100, 100)
        output_path = str(tmp_path / "cropped.png")
        utils.perform_crop((img, region, output_path))
        assert os.path.exists(output_path)
        result = Image.open(output_path)
        assert result.size == (90, 90)

    def test_preserves_quality(self, tmp_path):
        import utils
        from PIL import Image
        img = Image.new('RGB', (400, 400), (255, 0, 0))
        region = (0, 0, 200, 200)
        output_path = str(tmp_path / "crop.png")
        utils.perform_crop((img, region, output_path))
        result = Image.open(output_path)
        pixel = result.getpixel((0, 0))
        assert pixel == (255, 0, 0)


# --- read_and_increment_photo_number ---

class TestReadAndIncrementPhotoNumber:
    def test_increments(self, tmp_path):
        import utils
        config_path = str(tmp_path / "config.json")
        config_data = {"photo_number": 5}
        with open(config_path, 'w') as f:
            json.dump(config_data, f)

        result = utils.read_and_increment_photo_number(config_data, config_path)
        assert result == 5
        assert config_data["photo_number"] == 6

    def test_missing_key_returns_random(self):
        import utils
        config_data = {}
        with patch('utils.save_file'):
            result = utils.read_and_increment_photo_number(config_data, '/tmp/dummy.json')
            assert 1 <= result <= 999999

    def test_none_value_returns_random(self):
        import utils
        config_data = {"photo_number": None}
        with patch('utils.save_file'):
            result = utils.read_and_increment_photo_number(config_data, '/tmp/dummy.json')
            assert 1 <= result <= 999999
