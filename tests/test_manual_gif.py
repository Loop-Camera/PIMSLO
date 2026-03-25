"""test_manual_gif.py — Tests for manual-gif.py image processing functions.

These tests verify:
1. Parallax effect calculation in crop_and_save_image
2. GIF creation logic (input.txt generation, FFmpeg command)
3. MP4 conversion from GIF
4. Image cropping into 4 sections
5. Error handling and validation
6. New API functions (create_stereoscopic_gif)
"""
import os
import sys
import importlib.util
import pytest
import tempfile
import shutil
from unittest.mock import patch, MagicMock, mock_open


# Import the manual-gif.py module (has hyphen in filename)
_module_path = os.path.join(os.path.dirname(__file__), '..', 'manual-gif.py')
spec = importlib.util.spec_from_file_location(
    "manual_gif",
    os.path.abspath(_module_path)
)
manual_gif = importlib.util.module_from_spec(spec)
sys.modules["manual_gif"] = manual_gif
spec.loader.exec_module(manual_gif)


def test_validate_input_file_not_found():
    """Test that validate_input_file raises error for non-existent file."""
    with pytest.raises(manual_gif.GIFConversionError) as exc_info:
        manual_gif.validate_input_file('/nonexistent/file.png')
    assert 'not found' in str(exc_info.value).lower()


def test_validate_input_file_invalid():
    """Test validation of valid file."""
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(b'dummy content')
        tmp_path = tmp.name
    try:
        result = manual_gif.validate_input_file(tmp_path)
        assert result is True
    finally:
        os.unlink(tmp_path)


def test_validate_directory_not_found():
    """Test that validate_directory raises error for non-existent directory."""
    with pytest.raises(manual_gif.GIFConversionError) as exc_info:
        manual_gif.validate_directory('/nonexistent/dir')
    assert 'not found' in str(exc_info.value).lower()


def test_validate_directory_invalid():
    """Test validation of valid directory."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        result = manual_gif.validate_directory(tmp_dir)
        # validate_directory returns None on success, doesn't raise
        assert result is None


def test_crop_and_save_image_parallax_calculations():
    """Test parallax effect calculations for each of the 4 cropped sections.

    The parallax effect varies based on image_index:
    - Image 1 (leftmost): crop_ratio=0.0, left_crop=0, right_crop=max
    - Image 2: crop_ratio=0.33, left_crop=33% of strength, right_crop=67%
    - Image 3: crop_ratio=0.67, left_crop=67% of strength, right_crop=33%
    - Image 4 (rightmost): crop_ratio=1.0, left_crop=max, right_crop=0
    """
    crop_and_save_image = manual_gif.crop_and_save_image

    # Create a mock image with known dimensions
    mock_image = MagicMock()
    mock_image.size = (1000, 500)  # width=1000, height=500
    mock_image.crop.return_value = mock_image
    mock_image.save = MagicMock()

    with patch('manual_gif.Image.open', return_value=mock_image):
        with patch('manual_gif.os.path.dirname', return_value='/test/output'):
            with patch('manual_gif.os.path.basename', return_value='test.png'):
                # Test each of the 4 images
                for image_index in [1, 2, 3, 4]:
                    crop_ratio = (image_index - 1) / 3.0
                    left_crop = crop_ratio * (1000 * 0.2)
                    right_crop = (1 - crop_ratio) * (1000 * 0.2)

                    crop_and_save_image('/test/image.png', image_index, total_images=4)

                    # Verify crop was called with expected parameters
                    assert mock_image.crop.called
                    call_args = mock_image.crop.call_args[0][0]

                    # Check the crop box is reasonable (left < right based on parallax)
                    assert call_args[0] == pytest.approx(left_crop, rel=0.01)
                    assert call_args[2] == pytest.approx(1000 - right_crop, rel=0.01)


def test_parallax_strength_validation():
    """Test that invalid parallax strength raises error."""
    with pytest.raises(manual_gif.GIFConversionError):
        manual_gif.crop_and_save_image('/test/img.png', 1, parallax_strength=-0.1)
    
    with pytest.raises(manual_gif.GIFConversionError):
        manual_gif.crop_and_save_image('/test/img.png', 1, parallax_strength=1.5)


def test_image_index_validation():
    """Test that invalid image index raises error."""
    with pytest.raises(manual_gif.GIFConversionError):
        manual_gif.crop_and_save_image('/test/img.png', 0, parallax_strength=0.2)
    
    with pytest.raises(manual_gif.GIFConversionError):
        manual_gif.crop_and_save_image('/test/img.png', 5, parallax_strength=0.2)


def test_create_gif_input_txt_format():
    """Test that create_gif generates correct input.txt format for FFmpeg."""
    create_gif = manual_gif.create_gif

    with tempfile.TemporaryDirectory() as temp_dir:
        # Create dummy PNG files
        for i in range(1, 5):
            path = os.path.join(temp_dir, f'{i:04d}.png')
            with open(path, 'w') as f:
                f.write('dummy')

        gif_path = os.path.join(temp_dir, 'output.gif')

        with patch('manual_gif.subprocess.run') as mock_run:
            mock_run.return_value = MagicMock()
            
            # Mock os.path.exists to return True for gif_path
            with patch('manual_gif.os.path.exists', return_value=True):
                create_gif(temp_dir, gif_path, gif_framerate=10, loop_count=5)

                # Verify subprocess was called
                assert mock_run.called
                call_args = mock_run.call_args[0][0]
                assert 'input.txt' in call_args
                assert 'ffmpeg' in call_args
                assert '-r 10' in call_args  # framerate
                assert '-loop 5' in call_args  # loop count


def test_create_gif_input_txt_content():
    """Test that input.txt has correct forward and backward order."""
    create_gif = manual_gif.create_gif

    with tempfile.TemporaryDirectory() as temp_dir:
        # Create dummy PNG files
        for i in range(1, 5):
            path = os.path.join(temp_dir, f'{i:04d}.png')
            with open(path, 'w') as f:
                f.write('dummy')

        gif_path = os.path.join(temp_dir, 'output.gif')

        # Use a mutable container to capture content across nested scopes
        content_capture = {'lines': []}

        def create_mock_file(content_container):
            """Factory function to create mock file objects that capture content."""
            def mock_file_obj(*args, **kwargs):
                mock = MagicMock()
                mock.__enter__ = MagicMock(return_value=mock)
                mock.__exit__ = MagicMock(return_value=False)
                mock.write = lambda x: content_container['lines'].append(x)
                return mock
            return mock_file_obj

        with patch('manual_gif.open', side_effect=create_mock_file(content_capture)):
            with patch('manual_gif.subprocess.run') as mock_run:
                mock_run.return_value = MagicMock()
                # Mock os.path.exists to return True
                with patch('manual_gif.os.path.exists', return_value=True):
                    create_gif(temp_dir, gif_path)

        input_content = ''.join(content_capture['lines'])

        # Verify forward order (0001, 0002, 0003, 0004)
        assert '0001.png' in input_content
        assert '0002.png' in input_content
        assert '0003.png' in input_content
        assert '0004.png' in input_content

        # Verify backward order (0003, 0002, 0001) - last 3 lines
        lines = input_content.strip().split('\n')
        # Last 3 lines should be backward order
        assert '0003' in lines[-3]
        assert '0002' in lines[-2]
        assert '0001' in lines[-1]


def test_create_concat_list_function():
    """Test the standalone create_concat_list function."""
    create_concat_list = manual_gif.create_concat_list

    with tempfile.TemporaryDirectory() as temp_dir:
        # Create dummy PNG files
        for i in range(1, 5):
            path = os.path.join(temp_dir, f'{i:04d}.png')
            with open(path, 'w') as f:
                f.write('dummy')

        output_file = os.path.join(temp_dir, 'concat.txt')
        
        create_concat_list(temp_dir, output_file)
        
        with open(output_file, 'r') as f:
            content = f.read()
        
        lines = content.strip().split('\n')
        assert len(lines) == 7  # 4 forward + 3 backward
        assert '0001' in lines[0]
        assert '0004' in lines[3]
        assert '0001' in lines[-1]


def test_create_mp4_from_gif_command():
    """Test that MP4 conversion command is properly formatted."""
    create_mp4_from_gif = manual_gif.create_mp4_from_gif

    with tempfile.NamedTemporaryFile(delete=False, suffix='.gif') as tmp:
        tmp.write(b'dummy gif')
        tmp_path = tmp.name
    
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp:
        tmp_path2 = tmp.name
    
    try:
        with patch('manual_gif.subprocess.run') as mock_run:
            mock_run.return_value = MagicMock()
            create_mp4_from_gif(tmp_path, tmp_path2)

            assert mock_run.called
            call_args = mock_run.call_args[0][0]
            assert 'ffmpeg' in call_args
            assert tmp_path in call_args
            assert tmp_path2 in call_args
            assert '-c:v libx264' in call_args
            assert '-crf 18' in call_args
    finally:
        os.unlink(tmp_path)
        os.unlink(tmp_path2)


def test_mp4_validation_error():
    """Test that MP4 conversion raises error for non-existent GIF."""
    with pytest.raises(manual_gif.GIFConversionError) as exc_info:
        manual_gif.create_mp4_from_gif('nonexistent.gif', 'output.mp4')
    assert 'not found' in str(exc_info.value).lower()


def test_crop_picture_structure():
    """Test that crop_picture generates correct FFmpeg crop commands."""
    crop_picture = manual_gif.crop_picture

    with tempfile.TemporaryDirectory() as temp_dir:
        # Create a dummy input image
        pic_path = os.path.join(temp_dir, 'input.png')
        with open(pic_path, 'w') as f:
            f.write('dummy image')

        # Create dummy cropped output images
        cropped_paths = []
        for i in range(1, 5):
            path = os.path.join(temp_dir, f'{i:04d}.png')
            with open(path, 'w') as f:
                f.write('cropped')
            cropped_paths.append(path)

        # Mock subprocess.run to succeed
        with patch('manual_gif.subprocess.run') as mock_run:
            mock_run.return_value = MagicMock()

            # Mock Image.open to prevent crop_and_save_image from trying to open files
            mock_image = MagicMock()
            mock_image.size = (1000, 500)
            mock_image.crop.return_value = mock_image
            mock_image.save = MagicMock()

            with patch('manual_gif.Image.open', return_value=mock_image):
                # Mock os.path.exists to return True for cropped files
                with patch('manual_gif.os.path.exists', return_value=True):
                    result = crop_picture(pic_path, temp_dir)

                    # Should call subprocess 4 times (once for each crop)
                    assert mock_run.call_count == 4

                    # Verify crop dimensions (half width, half height)
                    for call in mock_run.call_args_list:
                        cmd = call[0][0]
                        assert 'crop=in_w/2:in_h/2' in cmd

                    # Should return 4 cropped image paths
                    assert len(result) == 4


def test_crop_picture_validation_error():
    """Test that crop_picture raises error for non-existent input."""
    with pytest.raises(manual_gif.GIFConversionError) as exc_info:
        manual_gif.crop_picture('/nonexistent/input.png', '/tmp/output')
    assert 'not found' in str(exc_info.value).lower()


def test_parallax_effect_strength_zero():
    """Test that parallax of 0 results in no horizontal cropping."""
    crop_and_save_image = manual_gif.crop_and_save_image

    mock_image = MagicMock()
    mock_image.size = (1000, 500)
    mock_image.crop.return_value = mock_image
    mock_image.save = MagicMock()

    with patch('manual_gif.Image.open', return_value=mock_image):
        with patch('manual_gif.os.path.dirname', return_value='/test/output'):
            with patch('manual_gif.os.path.basename', return_value='test.png'):
                # Test with zero parallax
                crop_and_save_image('/test/image.png', 1, total_images=4, parallax_strength=0.0)

                # Crop should be called with no horizontal offset
                mock_image.crop.assert_called()
                call_args = mock_image.crop.call_args[0][0]
                assert call_args[0] == 0  # left_crop = 0
                assert call_args[2] == 1000  # right_crop = 0, so full width


def test_crop_and_save_image_output_path():
    """Test that cropped images save to correct path."""
    crop_and_save_image = manual_gif.crop_and_save_image

    mock_image = MagicMock()
    mock_image.size = (1000, 500)
    mock_image.crop.return_value = mock_image
    mock_image.save = MagicMock()

    output_dir = '/test/cropped'

    with patch('manual_gif.Image.open', return_value=mock_image):
        with patch('manual_gif.os.path.dirname', return_value=output_dir):
            with patch('manual_gif.os.path.basename', return_value='test.png'):
                crop_and_save_image('/test/input.png', 1)

                # Verify save was called
                mock_image.save.assert_called()

                # Get the path passed to save
                save_path = mock_image.save.call_args[0][0]
                assert output_dir in save_path
                assert 'test.png' in save_path


def test_validate_ffmpeg_available_true():
    """Test validate_ffmpeg_available when FFmpeg is present."""
    with patch('subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = manual_gif.validate_ffmpeg_available()
        assert result is True


def test_validate_ffmpeg_available_false():
    """Test validate_ffmpeg_available when FFmpeg is not present."""
    with patch('subprocess.run') as mock_run:
        mock_run.side_effect = FileNotFoundError('ffmpeg not found')
        result = manual_gif.validate_ffmpeg_available()
        assert result is False


def test_get_image_dimensions():
    """Test get_image_dimensions function."""
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        tmp_path = tmp.name
    
    try:
        with patch('manual_gif.Image.open') as mock_open:
            mock_img = MagicMock()
            mock_img.size = (1920, 1080)
            mock_open.return_value.__enter__ = MagicMock(return_value=mock_img)
            mock_open.return_value.__exit__ = MagicMock(return_value=False)
            
            dimensions = manual_gif.get_image_dimensions(tmp_path)
            assert dimensions == (1920, 1080)
    finally:
        os.unlink(tmp_path)


def test_get_image_dimensions_error():
    """Test get_image_dimensions raises error for invalid file."""
    with pytest.raises(manual_gif.GIFConversionError):
        manual_gif.get_image_dimensions('/nonexistent/image.png')


def test_create_stereoscopic_gif_api():
    """Test the main API function create_stereoscopic_gif."""
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create a dummy input image
        input_image = os.path.join(temp_dir, 'test_input.png')
        with open(input_image, 'w') as f:
            f.write('dummy image')
        
        output_gif = os.path.join(temp_dir, 'output.gif')
        
        # Mock all the subprocess and image operations
        with patch('manual_gif.validate_ffmpeg_available', return_value=True):
            with patch('manual_gif.crop_picture') as mock_crop:
                with patch('manual_gif.create_gif') as mock_create_gif:
                    with patch('manual_gif.subprocess.run') as mock_run:
                        mock_run.return_value = MagicMock()
                        
                        # Setup mock to return cropped paths
                        mock_crop.return_value = [
                            os.path.join(temp_dir, '0001.png'),
                            os.path.join(temp_dir, '0002.png'),
                            os.path.join(temp_dir, '0003.png'),
                            os.path.join(temp_dir, '0004.png')
                        ]
                        
                        result = manual_gif.create_stereoscopic_gif(
                            input_image=input_image,
                            output_gif=output_gif,
                            parallax_strength=0.2,
                            gif_framerate=4,
                            gif_loop_count=8
                        )
                        
                        # Verify function was called with correct parameters
                        assert result['gif_path'] == output_gif
                        assert result['mp4_path'] is None
                        assert 'cropped_images' in result
                        assert len(result['cropped_images']) == 4


def test_create_stereoscopic_gif_with_mp4():
    """Test create_stereoscopic_gif with MP4 output."""
    with tempfile.TemporaryDirectory() as temp_dir:
        input_image = os.path.join(temp_dir, 'test.png')
        with open(input_image, 'w') as f:
            f.write('dummy')
        
        output_mp4 = os.path.join(temp_dir, 'output.mp4')
        
        with patch('manual_gif.validate_ffmpeg_available', return_value=True):
            with patch('manual_gif.crop_picture', return_value=[]):
                with patch('manual_gif.create_gif'):
                    with patch('manual_gif.create_mp4_from_gif') as mock_mp4:
                        mock_mp4.return_value = None
                        
                        result = manual_gif.create_stereoscopic_gif(
                            input_image=input_image,
                            output_mp4=output_mp4
                        )
                        
                        assert result['mp4_path'] == output_mp4
                        assert mock_mp4.called


def test_full_pipeline_with_mocked_image():
    """Test the complete pipeline from crop to GIF to MP4."""
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create a dummy input image
        input_image = os.path.join(temp_dir, 'input.png')
        with open(input_image, 'w') as f:
            f.write('dummy image')

        # Mock validate_ffmpeg_available
        with patch('manual_gif.validate_ffmpeg_available', return_value=True):
            # Step 1: Crop images
            mock_paths = [
                os.path.join(temp_dir, f'{i:04d}.png') for i in range(1, 5)
            ]
            for path in mock_paths:
                with open(path, 'w') as f:
                    f.write('dummy')
            
            with patch('manual_gif.crop_picture', return_value=mock_paths):
                with patch('manual_gif.create_gif'):
                    with patch('manual_gif.create_mp4_from_gif'):
                        with patch('manual_gif.subprocess.run') as mock_run:
                            mock_run.return_value = MagicMock()
                            
                            result = manual_gif.create_stereoscopic_gif(
                                input_image=input_image,
                                output_gif=os.path.join(temp_dir, 'output.gif'),
                                output_mp4=os.path.join(temp_dir, 'output.mp4')
                            )
                            
                            assert result['gif_path'] is not None
                            assert result['mp4_path'] is not None
                            assert result['images_dir'] == temp_dir


def test_gif_conversion_error_exception():
    """Test that GIFConversionError can be caught and handled."""
    with pytest.raises(manual_gif.GIFConversionError):
        raise manual_gif.GIFConversionError("Test error message")


def test_ffmpeg_retry_logic():
    """Test that run_ffmpeg_command retries on failure."""
    from subprocess import CalledProcessError
    
    with patch('manual_gif.subprocess.run') as mock_run:
        # First 2 calls fail, third succeeds
        mock_run.side_effect = [
            CalledProcessError(1, 'ffmpeg', output='error', stderr='fail 1'),
            CalledProcessError(1, 'ffmpeg', output='error', stderr='fail 2'),
            MagicMock(returncode=0, output='', stderr='')
        ]

        result = manual_gif.run_ffmpeg_command('ffmpeg -test', max_retries=3, retry_delay=0)

        assert mock_run.call_count == 3
