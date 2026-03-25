"""Test configuration validation logic from pimslo.py.

Instead of instantiating the full PIMSLO class (which sleeps, starts threads, etc.),
we test the validation logic directly by replicating the validation steps from __init__.
"""
import os
import json
import pytest
import tempfile
from copy import deepcopy

pytestmark = pytest.mark.mock

DEFAULT_CONFIG = {
    "gif_framerate": 6, "loop_count": 0,
    "resolution": [1920, 1080], "vid_framerate": 15,
    "format": "gif", "parralax_strength": "Normal",
    "photo_number": 1, "raws": True, "auto_upload": "ON"
}


def validate_config(pimslo_config, default_config=None):
    """Replicate the config validation logic from PIMSLO.__init__ (lines 199-298).

    Returns the validated config dict.
    """
    if default_config is None:
        default_config = deepcopy(DEFAULT_CONFIG)

    config = deepcopy(default_config)

    if pimslo_config is None or len(pimslo_config.keys()) < 2:
        return config

    # Merge: fill missing keys from defaults
    for key in default_config:
        if key not in pimslo_config:
            pimslo_config[key] = default_config[key]

    config = deepcopy(pimslo_config)

    # Validate parralax_strength
    if pimslo_config.get("parralax_strength") and pimslo_config["parralax_strength"] in ['None', 'Low', 'Normal', 'High']:
        config["parralax_strength"] = pimslo_config["parralax_strength"]
    else:
        config["parralax_strength"] = default_config["parralax_strength"]

    # Validate format
    if pimslo_config.get("format") and pimslo_config["format"] in ['gif', 'mp4']:
        config["format"] = pimslo_config["format"]
    else:
        config["format"] = default_config["format"]

    # Validate resolution
    if pimslo_config.get("resolution") and pimslo_config["resolution"] in [[1920, 1080], [1280, 720]]:
        config["resolution"] = pimslo_config["resolution"]
    else:
        config["resolution"] = default_config["resolution"]

    # Validate gif_framerate
    try:
        gif_fps = int(pimslo_config.get('gif_framerate', 0))
        if 0 < gif_fps <= 30:
            config["gif_framerate"] = gif_fps
        else:
            config["gif_framerate"] = default_config["gif_framerate"]
    except (TypeError, ValueError):
        config["gif_framerate"] = default_config["gif_framerate"]

    # Validate vid_framerate
    try:
        vid_fps = int(pimslo_config.get('vid_framerate', 0))
        if 0 < vid_fps <= 30:
            config["vid_framerate"] = vid_fps
        else:
            config["vid_framerate"] = default_config["vid_framerate"]
    except (TypeError, ValueError):
        config["vid_framerate"] = default_config["vid_framerate"]

    # Validate loop_count
    try:
        loop_cnt = int(pimslo_config.get('loop_count', -1))
        if 0 <= loop_cnt <= 30:
            config["loop_count"] = loop_cnt
        else:
            config["loop_count"] = default_config["loop_count"]
    except (TypeError, ValueError):
        config["loop_count"] = default_config["loop_count"]

    # Validate raws
    if isinstance(pimslo_config.get('raws'), bool):
        config["raws"] = pimslo_config["raws"]
    else:
        config["raws"] = default_config["raws"]

    # Validate auto_upload
    if pimslo_config.get("auto_upload") and pimslo_config["auto_upload"] in ['ON', 'OFF']:
        config["auto_upload"] = pimslo_config["auto_upload"]
    else:
        config["auto_upload"] = default_config["auto_upload"]

    return config


# --- Parallax Strength ---

class TestParallaxStrength:
    @pytest.mark.parametrize("value", ["None", "Low", "Normal", "High"])
    def test_valid_values(self, value):
        config = validate_config({"parralax_strength": value, "photo_number": 1})
        assert config["parralax_strength"] == value

    def test_invalid_uses_default(self):
        config = validate_config({"parralax_strength": "INVALID", "photo_number": 1})
        assert config["parralax_strength"] == "Normal"

    def test_empty_string_uses_default(self):
        config = validate_config({"parralax_strength": "", "photo_number": 1})
        assert config["parralax_strength"] == "Normal"


# --- Format ---

class TestFormat:
    @pytest.mark.parametrize("value", ["gif", "mp4"])
    def test_valid_values(self, value):
        config = validate_config({"format": value, "photo_number": 1})
        assert config["format"] == value

    def test_invalid_uses_default(self):
        config = validate_config({"format": "avi", "photo_number": 1})
        assert config["format"] == "gif"


# --- Resolution ---

class TestResolution:
    @pytest.mark.parametrize("value", [[1920, 1080], [1280, 720]])
    def test_valid_values(self, value):
        config = validate_config({"resolution": value, "photo_number": 1})
        assert config["resolution"] == value

    def test_invalid_uses_default(self):
        config = validate_config({"resolution": [800, 600], "photo_number": 1})
        assert config["resolution"] == [1920, 1080]


# --- GIF Framerate ---

class TestGifFramerate:
    @pytest.mark.parametrize("value", [1, 10, 30])
    def test_valid_range(self, value):
        config = validate_config({"gif_framerate": value, "photo_number": 1})
        assert config["gif_framerate"] == value

    def test_zero_rejected(self):
        config = validate_config({"gif_framerate": 0, "photo_number": 1})
        assert config["gif_framerate"] == 6

    def test_negative_rejected(self):
        config = validate_config({"gif_framerate": -1, "photo_number": 1})
        assert config["gif_framerate"] == 6

    def test_over_30_rejected(self):
        config = validate_config({"gif_framerate": 31, "photo_number": 1})
        assert config["gif_framerate"] == 6

    def test_string_rejected(self):
        config = validate_config({"gif_framerate": "abc", "photo_number": 1})
        assert config["gif_framerate"] == 6


# --- Vid Framerate ---

class TestVidFramerate:
    @pytest.mark.parametrize("value", [1, 15, 30])
    def test_valid_range(self, value):
        config = validate_config({"vid_framerate": value, "photo_number": 1})
        assert config["vid_framerate"] == value

    def test_zero_rejected(self):
        config = validate_config({"vid_framerate": 0, "photo_number": 1})
        assert config["vid_framerate"] == 15


# --- Loop Count ---

class TestLoopCount:
    @pytest.mark.parametrize("value", [0, 1, 15, 30])
    def test_valid_range(self, value):
        config = validate_config({"loop_count": value, "photo_number": 1})
        assert config["loop_count"] == value

    def test_negative_rejected(self):
        config = validate_config({"loop_count": -1, "photo_number": 1})
        assert config["loop_count"] == 0

    def test_over_30_rejected(self):
        config = validate_config({"loop_count": 31, "photo_number": 1})
        assert config["loop_count"] == 0


# --- Raws ---

class TestRaws:
    def test_true(self):
        config = validate_config({"raws": True, "photo_number": 1})
        assert config["raws"] is True

    def test_false(self):
        config = validate_config({"raws": False, "photo_number": 1})
        assert config["raws"] is False

    def test_string_rejected(self):
        config = validate_config({"raws": "yes", "photo_number": 1})
        assert config["raws"] is True  # default


# --- Auto Upload ---

class TestAutoUpload:
    @pytest.mark.parametrize("value", ["ON", "OFF"])
    def test_valid_values(self, value):
        config = validate_config({"auto_upload": value, "photo_number": 1})
        assert config["auto_upload"] == value

    def test_lowercase_rejected(self):
        config = validate_config({"auto_upload": "on", "photo_number": 1})
        assert config["auto_upload"] == "ON"


# --- Edge Cases ---

class TestConfigEdgeCases:
    def test_empty_config_uses_defaults(self):
        config = validate_config({})
        assert config == DEFAULT_CONFIG

    def test_none_config_uses_defaults(self):
        config = validate_config(None)
        assert config == DEFAULT_CONFIG

    def test_single_key_uses_defaults(self):
        config = validate_config({"photo_number": 5})
        assert config == DEFAULT_CONFIG

    def test_missing_keys_filled_from_defaults(self):
        config = validate_config({"photo_number": 1, "format": "mp4"})
        assert config["format"] == "mp4"
        assert config["gif_framerate"] == 6  # from default
        assert config["resolution"] == [1920, 1080]  # from default

    def test_all_valid_overrides(self):
        overrides = {
            "gif_framerate": 10, "loop_count": 5,
            "resolution": [1280, 720], "vid_framerate": 24,
            "format": "mp4", "parralax_strength": "High",
            "photo_number": 100, "raws": False, "auto_upload": "OFF"
        }
        config = validate_config(overrides)
        for key, value in overrides.items():
            assert config[key] == value

    def test_config_roundtrip_through_file(self, tmp_path):
        """Config saved to file and read back should be identical."""
        data = deepcopy(DEFAULT_CONFIG)
        data["format"] = "mp4"
        data["gif_framerate"] = 12
        path = str(tmp_path / "test.json")
        with open(path, 'w') as f:
            json.dump(data, f)
        with open(path) as f:
            loaded = json.load(f)
        config = validate_config(loaded)
        assert config["format"] == "mp4"
        assert config["gif_framerate"] == 12
