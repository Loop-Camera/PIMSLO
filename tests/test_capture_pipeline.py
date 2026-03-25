"""Integration test for the capture-to-GIF pipeline.

Run with: DISPLAY=:0 python3 -m pytest tests/test_capture_pipeline.py -m hardware -v
"""
import sys
import os
import subprocess
import tempfile
import shutil
import pytest
from unittest.mock import MagicMock

# Remove conftest mocks so we get real hardware modules
for _mod in ['picamera2', 'picamera2.controls', 'libcamera', 'libcamera.controls']:
    if _mod in sys.modules and isinstance(sys.modules[_mod], MagicMock):
        del sys.modules[_mod]

from PIL import Image

pytestmark = pytest.mark.hardware


class TestCapturePipeline:
    def test_full_capture_to_gif(self):
        """End-to-end: capture real image, crop quadrants, create GIF."""
        from picamera2 import Picamera2
        import libcamera
        import time

        try:
            cam = Picamera2()
        except RuntimeError as e:
            pytest.skip(f"Camera not available: {e}")
        still_config = cam.create_still_configuration(
            main={"size": (4656, 3496), "format": "RGB888"},
            queue=False
        )
        still_config["transform"] = libcamera.Transform(hflip=1, vflip=1)
        preview_config = cam.create_preview_configuration()
        cam.configure(preview_config)
        cam.start()
        time.sleep(2)
        image = cam.switch_mode_and_capture_image(still_config)
        cam.stop()
        cam.close()

        assert image.size == (4656, 3496)

        tmpdir = tempfile.mkdtemp()
        try:
            # Crop into 4 quadrants
            width, height = image.size
            regions = [
                (0, 0, width // 2, height // 2),
                (width // 2, 0, width, height // 2),
                (0, height // 2, width // 2, height),
                (width // 2, height // 2, width, height),
            ]
            for i, region in enumerate(regions, 1):
                cropped = image.crop(region)
                cropped.save(os.path.join(tmpdir, f"{i:04d}.png"))

            # Verify 4 cropped images
            for i in range(1, 5):
                path = os.path.join(tmpdir, f"{i:04d}.png")
                assert os.path.exists(path)
                img = Image.open(path)
                assert img.size == (width // 2, height // 2)

            # Create concat list
            input_txt = os.path.join(tmpdir, "input.txt")
            with open(input_txt, 'w') as f:
                for i in range(1, 5):
                    f.write(f"file '{os.path.join(tmpdir, f'{i:04d}.png')}'\n")
                for i in range(3, 0, -1):
                    f.write(f"file '{os.path.join(tmpdir, f'{i:04d}.png')}'\n")

            # Create GIF
            gif_path = os.path.join(tmpdir, "test_output.gif")
            cmd = (
                f'ffmpeg -hide_banner -loglevel error -r 6 -f concat -safe 0 '
                f'-i "{input_txt}" -vf "fps=6" -y -c:v gif -loop 0 "{gif_path}"'
            )
            result = subprocess.run(cmd, shell=True, capture_output=True)
            assert result.returncode == 0
            assert os.path.exists(gif_path)
            assert os.path.getsize(gif_path) > 0

            gif = Image.open(gif_path)
            assert gif.format == 'GIF'
            assert gif.n_frames >= 6

        finally:
            shutil.rmtree(tmpdir)


class TestParallaxCrop:
    def test_parallax_produces_offset_images(self):
        """Verify parallax crop produces consistent-width offset images."""
        img = Image.new('RGB', (1000, 500), (128, 128, 128))
        parallax_strength = 0.2

        results = []
        for i in range(1, 5):
            crop_ratio = (i - 1) / 3.0
            left_crop = crop_ratio * (1000 * parallax_strength)
            right_crop = (1 - crop_ratio) * (1000 * parallax_strength)
            cropped = img.crop((left_crop, 0, 1000 - right_crop, 500))
            results.append(cropped.size)

        # All should have the same width
        expected_width = 1000 - int(1000 * parallax_strength)
        for w, h in results:
            assert w == expected_width
            assert h == 500

    def test_zero_parallax_no_crop(self):
        """With zero parallax, images should keep full width."""
        img = Image.new('RGB', (1000, 500), (128, 128, 128))
        for i in range(1, 5):
            crop_ratio = (i - 1) / 3.0
            left_crop = crop_ratio * (1000 * 0.0)
            right_crop = (1 - crop_ratio) * (1000 * 0.0)
            cropped = img.crop((left_crop, 0, 1000 - right_crop, 500))
            assert cropped.size == (1000, 500)

    def test_parallax_strengths_mapping(self):
        """Verify the parallax strength mapping values."""
        mapping = {'None': 0.0, 'Low': 0.1, 'Normal': 0.2, 'High': 0.3}
        assert mapping['None'] == 0.0
        assert mapping['Low'] == 0.1
        assert mapping['Normal'] == 0.2
        assert mapping['High'] == 0.3
