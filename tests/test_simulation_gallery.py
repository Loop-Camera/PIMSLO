"""Tests for simulation.py sample gallery generation.

These tests verify that the generate_sample_gallery function creates
valid animated GIFs and PNG previews for simulation mode.
"""
import os
import sys
import tempfile
import pytest
from unittest.mock import patch, MagicMock

# Import simulation module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

pytestmark = pytest.mark.mock


class TestGenerateSampleGallery:
    """Tests for the generate_sample_gallery function."""

    def test_generates_files(self):
        """Test that sample gallery generates files in the specified directory."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = generate_sample_gallery(tmp_dir, count=5)

            # Should generate 5 GIFs and 5 PNGs
            assert len(result) == 10

            # Verify files exist
            for i in range(1, 6):
                gif_path = os.path.join(tmp_dir, f"PIMSLO{i:06d}.gif")
                png_path = os.path.join(tmp_dir, f"PIMSLO{i:06d}.png")
                assert os.path.exists(gif_path)
                assert os.path.exists(png_path)

    def test_creates_animated_gifs(self):
        """Test that generated GIFs are valid animated GIFs."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=3)

            for i in range(1, 4):
                gif_path = os.path.join(tmp_dir, f"PIMSLO{i:06d}.gif")
                img = Image.open(gif_path)

                # Verify it's a valid GIF
                assert img.format == 'GIF'

                # Check it has multiple frames (animated)
                frame_count = getattr(img, 'n_frames', 1)
                assert frame_count > 1, f"GIF {i} should be animated"

    def test_skips_existing_files(self):
        """Test that existing files are not overwritten."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_dir:
            # First call
            result1 = generate_sample_gallery(tmp_dir, count=2)

            # Second call should not regenerate (files already exist)
            result2 = generate_sample_gallery(tmp_dir, count=2)

            # Only files from first call should be generated
            assert len(result2) == 0

    def test_respects_count_parameter(self):
        """Test that count parameter limits number of files generated."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = generate_sample_gallery(tmp_dir, count=3)

            # Should generate 3 GIFs and 3 PNGs
            assert len(result) == 6

            # Verify only 3 GIFs exist
            gif_count = len([f for f in os.listdir(tmp_dir) if f.endswith('.gif')])
            assert gif_count == 3

    def test_directory_created(self):
        """Test that directory is created if it doesn't exist."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_parent:
            tmp_dir = os.path.join(tmp_parent, "new", "gallery")
            assert not os.path.exists(tmp_dir)

            result = generate_sample_gallery(tmp_dir, count=2)

            assert os.path.exists(tmp_dir)
            assert len(result) == 4

    def test_gif_duration(self):
        """Test that GIF frames have correct duration."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=1)

            gif_path = os.path.join(tmp_dir, "PIMSLO000001.gif")
            img = Image.open(gif_path)

            # Get duration of first frame
            duration = img.info.get('duration', 0)
            # Our implementation uses 200ms duration
            assert duration == 200

    def test_returns_file_paths(self):
        """Test that function returns list of generated file paths."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_dir:
            result = generate_sample_gallery(tmp_dir, count=2)

            # Should return list of paths
            assert isinstance(result, list)

            # All returned items should be strings
            for item in result:
                assert isinstance(item, str)

            # All items should be valid paths
            for path in result:
                assert os.path.exists(path)

    def test_gif_loop_count(self):
        """Test that GIFs loop infinitely (loop=0)."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=1)

            gif_path = os.path.join(tmp_dir, "PIMSLO000001.gif")
            img = Image.open(gif_path)

            # Check loop count (0 = infinite loop)
            loop_info = img.info.get('loop', -1)
            assert loop_info == 0

    def test_png_quality(self):
        """Test that PNG previews are saved with specified quality."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=1, quality=95)

            png_path = os.path.join(tmp_dir, "PIMSLO000001.png")
            img = Image.open(png_path)

            # Verify it's a valid PNG
            assert img.format == 'PNG'
            assert img.size == (480, 360)

    def test_multiple_schemes(self):
        """Test that different color schemes are used for each sample."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=5)

            images = []
            for i in range(1, 6):
                gif_path = os.path.join(tmp_dir, f"PIMSLO{i:06d}.gif")
                img = Image.open(gif_path)
                # Get first frame center pixel color
                img.load()
                width, height = img.size
                center_color = img.getpixel((width // 2, height // 2))
                images.append(center_color)

            # Verify different samples have different colors
            unique_colors = set(images)
            assert len(unique_colors) > 1, "All samples should have different colors"

    def test_parallax_effect_frames(self):
        """Test that GIFs have frames with parallax-like offset effect."""
        from simulation import generate_sample_gallery
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            generate_sample_gallery(tmp_dir, count=1)

            gif_path = os.path.join(tmp_dir, "PIMSLO000001.gif")
            img = Image.open(gif_path)

            # Count frames - our implementation creates 9 frames
            frame_count = getattr(img, 'n_frames', 1)
            assert frame_count >= 9, "Should have at least 9 frames for parallax effect"

    def test_empty_directory(self):
        """Test that function handles empty directory correctly."""
        from simulation import generate_sample_gallery

        with tempfile.TemporaryDirectory() as tmp_dir:
            # Directory is empty
            result = generate_sample_gallery(tmp_dir, count=0)

            # Should return empty list
            assert len(result) == 0

            # But directory should still exist
            assert os.path.exists(tmp_dir)
