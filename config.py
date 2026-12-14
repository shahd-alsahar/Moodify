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
"""
from pathlib import Path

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
