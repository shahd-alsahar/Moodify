# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Test settings persistence in config.py.
# ========================================

"""Settings persistence: defaults, validation, round trip. Run: pytest"""
import json

import config
from config import DEFAULT_SETTINGS, load_settings, sanitize_settings, save_settings


def test_missing_file_gives_defaults(tmp_path):
    assert load_settings(tmp_path / "nope.json") == DEFAULT_SETTINGS


def test_corrupt_file_gives_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{ this is not json", encoding="utf-8")
    assert load_settings(path) == DEFAULT_SETTINGS
    path.write_text("[1, 2, 3]", encoding="utf-8")        # valid JSON, wrong shape
    assert load_settings(path) == DEFAULT_SETTINGS


def test_values_are_clamped_and_typed():
    clean = sanitize_settings({
        "camera_index": 99, "sampling_interval_ms": 1, "crossfade_seconds": 500,
        "theme_auto_switch": "yes", "last_mood": "ANGRY",
    })
    assert clean["camera_index"] == 9
    assert clean["sampling_interval_ms"] == 250
    assert clean["crossfade_seconds"] == 12.0
    assert clean["theme_auto_switch"] is DEFAULT_SETTINGS["theme_auto_switch"]
    assert clean["last_mood"] == "calm"


def test_bad_numbers_fall_back():
    for bad in (None, "4", True, float("nan"), float("inf"), [1]):
        assert sanitize_settings({"crossfade_seconds": bad})["crossfade_seconds"] == 4.0


def test_round_trip_keeps_unknown_keys(tmp_path):
    path = tmp_path / "settings.json"
    saved = save_settings({"crossfade_seconds": 2.5, "last_mood": "Sad", "future_key": 7}, path)
    assert saved["last_mood"] == "sad"
    again = load_settings(path)
    assert again == saved
    assert again["crossfade_seconds"] == 2.5 and again["future_key"] == 7
    assert json.loads(path.read_text(encoding="utf-8"))["last_mood"] == "sad"
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]   # no temp files left


def test_set_and_get_setting(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_PATH", tmp_path / "settings.json")
    assert config.set_setting("theme_auto_switch", False) is True
    assert config.get_setting("theme_auto_switch") is False
    assert config.get_setting("unknown", "fallback") == "fallback"


def test_day0_names_still_exist():
    for name in ("BASE_DIR", "MUSIC_DIR", "DB_PATH", "STYLES_DIR", "ASSETS_DIR",
                 "QSS_TOKENS_PATH", "CAMERA_INDEX", "SAMPLING_INTERVAL_MS",
                 "CROSSFADE_SECONDS", "THEME_AUTO_SWITCH", "SUPPORTED_AUDIO_EXTENSIONS"):
        assert hasattr(config, name)
