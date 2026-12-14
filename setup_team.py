"""Adds / refreshes the "Moodify Team Assignment" header on every owned file.

- Missing file          -> created with its header
- File with old header  -> header replaced (code below it is never touched)
- File with no header   -> header prepended
Run from the repo root:  python setup_team.py
"""
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

TEAM = {
    0: {
        "branch": "main (Pull Request only, frozen Day-0 contracts)",
        "task": "Shared Contracts, Design Tokens & Contract Tests",
        "files": {
            "shared/models.py": "Frozen data contracts: Track, MoodState, AudioFeatures, Playlist, GestureEvent.",
            "shared/event_bus.py": "Frozen central PySide6 signal bus shared by all modules.",
            "shared/mocks.py": "Frozen interfaces and mock providers for standalone development.",
            "ui/styles/retro_tokens.qss": "Frozen retro design tokens and QSS styling for all pages.",
            "tests/test_contracts.py": "Test shared contracts, event bus and mock providers."
        }
    },

    1: {
        "branch": "member-1-home-themes",
        "task": "Shell, Home, Dynamic Themes & Settings",
        "files": {
            "main.py": "Application entry point and page registration.",
            "config.py": "Paths, defaults and settings persistence.",
            "ui/main_window.py": "Main window, top analog tuner bar and page router.",
            "ui/home_page.py": "Home page and mood stations.",
            "ui/themes_page.py": "Dynamic mood themes page.",
            "ui/settings_page.py": "Application settings and preferences.",
            "core/theme_manager.py": "Dynamic QSS theme switcher driven by detected mood."
        }
    },

    2: {
        "branch": "member-2-camera-ai",
        "task": "Gramophone Camera, Emotion & Gesture AI",
        "files": {
            "ui/mood_detection_page.py": "AI mood detection page with circular camera in the gramophone horn.",
            "ui/gesture_page.py": "Hand gesture control page with landmark overlay and action map.",
            "ai/camera_manager.py": "Manage webcam capture and shared video frames.",
            "ai/emotion_detector.py": "Detect facial expressions using DeepFace.",
            "ai/gesture_recognizer.py": "Recognize hand gestures using MediaPipe.",
            "tests/test_camera.py": "Test live camera capture.",
            "tests/test_emotion.py": "Test facial expression detection.",
            "tests/test_gesture.py": "Test gesture recognition."
        }
    },

    3: {
        "branch": "member-3-player-visualizer",
        "task": "Turntable Player, Crossfade & Audio Visualizer",
        "files": {
            "ui/now_playing_page.py": "Now playing page with spinning vinyl and transport controls.",
            "ui/visualizer_page.py": "Audio analysis page with waveform, FFT spectrum and crossfade curve.",
            "core/audio_player.py": "Audio playback, queue, volume and seeking.",
            "core/crossfade.py": "Smooth transitions between audio tracks.",
            "tests/test_player.py": "Test music playback and controls.",
            "tests/test_crossfade.py": "Test smooth track transitions.",
            "tests/test_visualizer.py": "Test audio visualization."
        }
    },

    4: {
        "branch": "member-4-analysis-recs",
        "task": "Audio Feature Extraction & AI Recommendations",
        "files": {
            "ui/recommendations_page.py": "AI mood recommendations page with ranked match cards.",
            "ui/widgets/feature_card.py": "Librosa feature readout card widget.",
            "core/audio_analyzer.py": "Extract audio features using Librosa.",
            "ai/recommender.py": "Generate mood-based music recommendations.",
            "tests/test_audio.py": "Test audio feature extraction.",
            "tests/test_recommender.py": "Test playlist recommendations."
        }
    },

    5: {
        "branch": "member-5-library-db",
        "task": "Music Library, Playlists & SQLite Database",
        "files": {
            "ui/library_page.py": "Music library, search and mood filters.",
            "ui/playlists_page.py": "Saved playlists and favorites interface.",
            "database/db_manager.py": "Manage songs, playlists and favorites using SQLite.",
            "database/metadata_scanner.py": "Mutagen tag extraction and music folder indexing.",
            "tests/test_database.py": "Test database operations."
        }
    }
}

PY_HEADER = re.compile(r"\A# Moodify Team Assignment\n# =+\n(?:# (?!=).*\n)*# =+\n\n?")
QSS_HEADER = re.compile(r"\A/\* Moodify Team Assignment.*?\*/\n\n?", re.DOTALL)


def build_header(member, details, responsibility, suffix):
    owner = "Shared" if member == 0 else f"Member {member}"
    if suffix == ".qss":
        return (
            "/* Moodify Team Assignment\n"
            f"Owner: {owner}\n"
            f"Branch: {details['branch']}\n"
            f"Task: {details['task']}\n"
            f"Responsibility: {responsibility}\n"
            "*/\n\n"
        )
    return (
        "# Moodify Team Assignment\n"
        "# ========================================\n"
        f"# Owner: {owner}\n"
        f"# Branch: {details['branch']}\n"
        f"# Task: {details['task']}\n"
        f"# Responsibility: {responsibility}\n"
        "# ========================================\n\n"
    )


def apply_header(old_content, header, suffix):
    pattern = QSS_HEADER if suffix == ".qss" else PY_HEADER
    return header + pattern.sub("", old_content, count=1)


def main():
    for member, details in TEAM.items():
        for filename, responsibility in details["files"].items():
            path = BASE_DIR / filename
            path.parent.mkdir(parents=True, exist_ok=True)

            existed = path.exists()
            old_content = path.read_text(encoding="utf-8") if existed else ""
            header = build_header(member, details, responsibility, path.suffix)
            new_content = apply_header(old_content, header, path.suffix)

            if new_content == old_content:
                print(f"[SKIPPED] {filename}")
                continue

            path.write_text(new_content, encoding="utf-8")
            print(f"[{'UPDATED' if existed else 'CREATED'}] {filename} - "
                  f"{'Shared' if member == 0 else f'Member {member}'}")

    print("\nSUCCESS: Team assignments added!")


if __name__ == "__main__":
    main()
