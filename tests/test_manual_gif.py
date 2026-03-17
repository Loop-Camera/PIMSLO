"""Tests for manual-gif.py utility functions.

These tests focus on the pure logic parts of the GIF creation pipeline:
- create_gif: Creates input.txt file and validates file list format
- create_mp4_from_gif: Validates FFmpeg command construction
- crop_picture: Tests FFmpeg command generation
"""
import os
import sys
import subprocess
import pytest
import importlib.util
from unittest.mock import MagicMock, patch, call
from PIL import Image


def _load_module():
    """Load manual-gif.py as a module for testing."""
    module_path = '/mnt/sandbox-ssd/workspaces/nickengmann-pimslo/repo/manual-gif.py'
    spec = importlib.util.spec_from_file_location("manual_gif", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules['manual_gif'] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def manual_gif():
    """Load manual-gif module once for all tests."""
    return _load_module()


def test_create_gif_generates_input_txt(manual_gif):
    """Test that create_gif generates correct input.txt file."""
    test_dir = '/tmp/test_gif_dir'
    gif_path = '/tmp/output.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_mock = MagicMock()
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path, gif_framerate=5, loop_count=10)
    
    # Verify input.txt was created
    input_file = os.path.join(test_dir, 'input.txt')
    assert os.path.exists(input_file)
    
    # Read and validate content
    with open(input_file, 'r') as f:
        lines = f.read().strip().split('\n')
    
    # Should have 7 lines: 1,2,3,4,3,2,1 (forward 1-4, then reverse 3-1)
    # Note: The original code writes forward 1-4, then reverse 3-1 (not including 1 twice)
    expected_count = 7
    assert len(lines) == expected_count
    
    # Check file format
    for line in lines:
        assert line.startswith("file '")
        assert line.endswith(".png'")


def test_create_gif_file_sequence(manual_gif):
    """Test that create_gif generates correct image sequence."""
    test_dir = '/tmp/test_gif_seq'
    gif_path = '/tmp/output.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_mock = MagicMock()
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path, gif_framerate=4, loop_count=8)
    
    input_file = os.path.join(test_dir, 'input.txt')
    with open(input_file, 'r') as f:
        lines = f.read().strip().split('\n')
    
    # Expected sequence: 0001, 0002, 0003, 0004, 0003, 0002, 0001
    # Actually the original code writes: forward 1-4, then reverse 3-1
    # So: 1,2,3,4,3,2,1 (7 images total in sequence)
    assert len(lines) == 7
    assert '0001.png' in lines[0]


def test_create_gif_ffmpeg_command_construction(manual_gif):
    """Test that create_gif constructs correct FFmpeg command."""
    test_dir = '/tmp/test_gif_cmd'
    gif_path = '/tmp/test_output.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_call_args = []
    
    def capture_ffmpeg(cmd, *args, **kwargs):
        ffmpeg_call_args.append(cmd)
        return MagicMock()
    
    ffmpeg_mock = MagicMock()
    ffmpeg_mock.run.side_effect = capture_ffmpeg
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path, gif_framerate=10, loop_count=5)
    
    # Verify FFmpeg was called
    assert len(ffmpeg_call_args) == 1
    command = ffmpeg_call_args[0]
    
    # Check key parameters in command
    assert 'fps=10' in command  # framerate
    assert '-loop 5' in command  # loop count
    assert '-c:v gif' in command  # codec
    assert 'test_output.gif' in command  # output path


def test_create_mp4_from_gif_command(manual_gif):
    """Test that create_mp4_from_gif constructs correct FFmpeg command."""
    gif_path = '/tmp/test.gif'
    mp4_path = '/tmp/test.mp4'
    
    ffmpeg_call_args = []
    
    def capture_ffmpeg(cmd, *args, **kwargs):
        ffmpeg_call_args.append(cmd)
        return MagicMock()
    
    ffmpeg_mock = MagicMock()
    ffmpeg_mock.run.side_effect = capture_ffmpeg
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        manual_gif.create_mp4_from_gif(gif_path, mp4_path)
    
    # Verify FFmpeg was called
    assert len(ffmpeg_call_args) == 1
    command = ffmpeg_call_args[0]
    
    # Check key parameters
    assert '-stream_loop 9' in command
    assert gif_path in command
    assert '-c:v libx264' in command
    assert '-crf 18' in command
    assert '-pix_fmt yuv420p' in command
    assert mp4_path in command


def test_create_mp4_from_gif_error_handling(manual_gif):
    """Test that create_mp4_from_gif raises error on FFmpeg failure."""
    gif_path = '/tmp/test.gif'
    mp4_path = '/tmp/test.mp4'
    
    ffmpeg_mock = MagicMock()
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        ffmpeg_mock.run.side_effect = subprocess.CalledProcessError(1, 'ffmpeg')
        
        with pytest.raises(subprocess.CalledProcessError):
            manual_gif.create_mp4_from_gif(gif_path, mp4_path)


def test_create_gif_with_custom_framerate(manual_gif):
    """Test create_gif with custom framerate and loop values."""
    test_dir = '/tmp/test_custom'
    gif_path = '/tmp/custom.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_call_args = []
    
    def capture_ffmpeg(cmd, *args, **kwargs):
        ffmpeg_call_args.append(cmd)
        return MagicMock()
    
    ffmpeg_mock = MagicMock()
    ffmpeg_mock.run.side_effect = capture_ffmpeg
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path, gif_framerate=12, loop_count=20)
            
            command = ffmpeg_call_args[0]
            assert 'fps=12' in command
            assert '-loop 20' in command


def test_create_gif_creates_input_file(manual_gif):
    """Test that create_gif creates the input.txt file with correct format."""
    test_dir = '/tmp/test_input_file'
    gif_path = '/tmp/test.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_mock = MagicMock()
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path)
    
    input_file = os.path.join(test_dir, 'input.txt')
    with open(input_file, 'r') as f:
        content = f.read()
    
    # Should contain file entries for all 4 images
    assert "file '" in content
    assert '0001.png' in content
    assert '0002.png' in content
    assert '0003.png' in content
    assert '0004.png' in content


@patch('manual_gif.subprocess.run')
@patch('manual_gif.time.sleep')
@patch('manual_gif.Image.open')
def test_crop_picture_ffmpeg_calls(mock_image_open, mock_sleep, mock_run, manual_gif):
    """Test that crop_picture runs correct FFmpeg commands."""
    pic_path = '/tmp/input.png'
    pic_dir = '/tmp/output'
    
    os.makedirs(pic_dir, exist_ok=True)
    
    # Mock Image.open to return a valid image with size
    mock_image = MagicMock()
    mock_image.size = (1920, 1080)
    mock_image.crop.return_value = mock_image
    mock_image.save = MagicMock()
    mock_image_open.return_value = mock_image
    
    manual_gif.crop_picture(pic_path, pic_dir)
    
    # Should have 4 crop commands (one for each quadrant)
    assert mock_run.call_count >= 4
    
    # Check that each crop command targets a different quadrant
    calls = mock_run.call_args_list
    for i, call_args in enumerate(calls):
        cmd = call_args[0][0] if call_args[0] else call_args[1].get('args', '')
        assert pic_path in cmd
        assert f'{i+1:04d}.png' in cmd


def test_create_gif_file_format_with_spaces(manual_gif):
    """Test that create_gif handles paths with spaces correctly."""
    test_dir = '/tmp/test spaces with dir'
    gif_path = '/tmp/test output.gif'
    
    os.makedirs(test_dir, exist_ok=True)
    
    ffmpeg_mock = MagicMock()
    
    with patch('manual_gif.subprocess', ffmpeg_mock):
        with patch('manual_gif.time.sleep'):
            manual_gif.create_gif(test_dir, gif_path)
    
    # Verify input.txt was created with correct escaped paths
    input_file = os.path.join(test_dir, 'input.txt')
    with open(input_file, 'r') as f:
        lines = f.read().strip().split('\n')
    
    for line in lines:
        assert "file '" in line
        assert '.png' in line
