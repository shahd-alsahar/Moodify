# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Paths, defaults and settings persistence.
# ========================================

"""Moodify configuration — owned by Member 1 (member-1-home-themes).

The path constants and defaults below exist on Day 0 so every member can import
them. Member 1 may ADD settings persistence, but must not rename or remove
existing names.

Settings persistence
--------------------
User settings live in ``settings.json`` next to this file (git-ignore it).

    from config import load_settings, save_settings, get_setting, set_setting

    load_settings()                       # full dict, always valid (defaults filled in)
    get_setting("crossfade_seconds")      # one value
    set_setting("theme_auto_switch", False)
    save_settings({...})                  # validate + write the whole dict

Every value is validated and clamped on load AND on save, so a hand-edited or
corrupted file can never crash the app: bad values silently fall back to defaults.
Unknown keys are kept, so other members can add their own settings later.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

BASE_DIR = Path(__file__).resolve().parent
MUSIC_DIR = BASE_DIR / "music"
DB_PATH = BASE_DIR / "moodify.db"
STYLES_DIR = BASE_DIR / "ui" / "styles"
ASSETS_DIR = BASE_DIR / "assets"
QSS_TOKENS_PATH = STYLES_DIR / "retro_tokens.qss"

# Defaults (Member 1 wires persistence for these in Settings)
CAMERA_INDEX = 0
SAMPLING_INTERVAL_MS = 1000     # how often DeepFace runs
CROSSFADE_SECONDS = 4.0
THEME_AUTO_SWITCH = True
SUPPORTED_AUDIO_EXTENSIONS = (".mp3", ".wav", ".flac", ".ogg", ".m4a")


# --------------------------------------------------------------------------- #
# Settings persistence (Member 1)
# --------------------------------------------------------------------------- #
SETTINGS_PATH = BASE_DIR / "settings.json"

MOOD_KEYS = ("calm", "happy", "energetic", "sad")   # same as MoodState.key

DEFAULT_SETTINGS: dict[str, Any] = {
    "camera_index": CAMERA_INDEX,
    "sampling_interval_ms": SAMPLING_INTERVAL_MS,
    "crossfade_seconds": CROSSFADE_SECONDS,
    "theme_auto_switch": THEME_AUTO_SWITCH,
    "last_mood": "calm",              # theme restored on the next start
}

# (minimum, maximum) allowed for numeric settings
SETTING_LIMITS: dict[str, tuple[float, float]] = {
    "camera_index": (0, 9),
    "sampling_interval_ms": (250, 5000),
    "crossfade_seconds": (0.0, 12.0),   # 12 s = Crossfader.MAX_SECONDS
}


def _clean_number(value: Any, default: Any, low: float, high: float, as_int: bool) -> Any:
    """Return `value` clamped to low..high, or `default` if it is not a real number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    if not math.isfinite(value):
        return default
    value = max(low, min(high, value))
    return int(round(value)) if as_int else float(value)


def sanitize_settings(raw: Any) -> dict[str, Any]:
    """Merge `raw` over the defaults and fix every known value. Never raises."""
    data: dict[str, Any] = dict(raw) if isinstance(raw, dict) else {}
    result: dict[str, Any] = dict(data)               # keep unknown keys
    for key, default in DEFAULT_SETTINGS.items():
        value = data.get(key, default)
        if key in SETTING_LIMITS:
            low, high = SETTING_LIMITS[key]
            result[key] = _clean_number(value, default, low, high, as_int=isinstance(default, int)
                                        and not isinstance(default, bool))
        elif key == "theme_auto_switch":
            result[key] = value if isinstance(value, bool) else default
        elif key == "last_mood":
            text = value.strip().lower() if isinstance(value, str) else ""
            result[key] = text if text in MOOD_KEYS else default
        else:
            result[key] = value
    return result


def load_settings(path: Optional[Path] = None) -> dict[str, Any]:
    """Read settings.json. A missing, unreadable or corrupt file gives the defaults."""
    target = Path(path) if path is not None else SETTINGS_PATH
    try:
        with open(target, "r", encoding="utf-8") as handle:
            return sanitize_settings(json.load(handle))
    except (OSError, ValueError):                     # ValueError covers JSONDecodeError
        return sanitize_settings({})


def save_settings(settings: dict[str, Any], path: Optional[Path] = None) -> dict[str, Any]:
    """Validate and write settings. Returns what was really saved. Raises OSError on failure.

    The file is written to a temporary file first and then swapped in, so a crash
    in the middle of saving can never leave a half-written settings.json.
    """
    target = Path(path) if path is not None else SETTINGS_PATH
    clean = sanitize_settings(settings)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=target.parent, prefix=target.name + ".", suffix=".tmp",
        delete=False)
    try:
        with handle:
            json.dump(clean, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(handle.name, target)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise
    return clean


def get_setting(key: str, default: Any = None) -> Any:
    """One setting. Unknown keys return `default`."""
    return load_settings().get(key, default)


def set_setting(key: str, value: Any) -> bool:
    """Change one setting and save. Best effort: returns False if the disk write failed."""
    settings = load_settings()
    settings[key] = value
    try:
        save_settings(settings)
    except OSError as error:
        print(f"[Moodify] Could not save settings: {error}")
        return False
    return True
