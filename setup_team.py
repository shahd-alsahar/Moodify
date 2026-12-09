
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

TEAM = {
    1: {
        "branch": "member-1-gui",
        "task": "GUI, Audio Visualization, Dynamic Mood UI & Integration",
        "files": {
            "main.py": "Application entry point and system integration.",
            "ui/main_window.py": "Main window, sidebar and page navigation.",
            "ui/home_page.py": "Home page and recommended playlists.",
            "ui/mood_page.py": "Camera preview and emotion detection interface.",
            "ui/library_page.py": "Music library, search and filters.",
            "ui/now_playing_page.py": "Now playing page and audio visualization.",
            "ui/playlists_page.py": "Saved playlists and favorites interface.",
            "ui/settings_page.py": "Application settings and preferences.",
            "ui/player_bar.py": "Persistent playback control bar.",
            "ui/styles.qss": "Application styling and dynamic mood themes.",
            "core/visualizer.py": "Audio waveform and FFT frequency spectrum.",
            "tests/test_visualizer.py": "Test audio visualization."
        }
    },

    2: {
        "branch": "member-2-camera-ai",
        "task": "Emotion Detection, Gesture Recognition & Camera Management",
        "files": {
            "ai/emotion_detector.py": "Detect facial expressions using DeepFace.",
            "ai/gesture_detector.py": "Recognize hand gestures using MediaPipe.",
            "core/camera_manager.py": "Manage webcam capture and shared video frames.",
            "tests/test_camera.py": "Test live camera capture.",
            "tests/test_emotion.py": "Test facial expression detection.",
            "tests/test_gesture.py": "Test gesture recognition."
        }
    },

    3: {
        "branch": "member-3-music-player",
        "task": "Music Player, Crossfade & Audio Control",
        "files": {
            "core/music_player.py": "Audio playback, queue, volume and seeking.",
            "core/crossfade.py": "Smooth transitions between audio tracks.",
            "tests/test_player.py": "Test music playback and controls.",
            "tests/test_crossfade.py": "Test smooth track transitions."
        }
    },

    4: {
        "branch": "member-4-recommendation",
        "task": "Audio Analysis & Recommendation System",
        "files": {
            "ai/audio_analyzer.py": "Extract audio features using Librosa.",
            "ai/recommender.py": "Generate mood-based music recommendations.",
            "tests/test_audio.py": "Test audio feature extraction.",
            "tests/test_recommender.py": "Test playlist recommendations."
        }
    },

    5: {
        "branch": "member-5-database",
        "task": "Database & Music Collection",
        "files": {
            "database/db_manager.py": "Manage songs, playlists and favorites using SQLite.",
            "tests/test_database.py": "Test database operations."
        }
    }
}

for member, details in TEAM.items():

    for filename, responsibility in details["files"].items():

        path = BASE_DIR / filename
        path.parent.mkdir(parents=True, exist_ok=True)

        old_content = (
            path.read_text(encoding="utf-8")
            if path.exists()
            else ""
        )

        if "# Moodify Team Assignment" in old_content:
            print(f"[SKIPPED] {filename}")
            continue

        header = (
            "# Moodify Team Assignment\n"
            "# ========================================\n"
            f"# Owner: Member {member}\n"
            f"# Branch: {details['branch']}\n"
            f"# Task: {details['task']}\n"
            f"# Responsibility: {responsibility}\n"
            "# ========================================\n\n"
        )

        # QSS uses CSS-style comments
        if path.suffix == ".qss":
            if "Moodify Team Assignment" in old_content:
                continue

            header = (
                "/* Moodify Team Assignment\n"
                f"Owner: Member {member}\n"
                f"Branch: {details['branch']}\n"
                f"Task: {details['task']}\n"
                f"Responsibility: {responsibility}\n"
                "*/\n\n"
            )

        path.write_text(
            header + old_content,
            encoding="utf-8"
        )

        print(f"[UPDATED] {filename} - Member {member}")

print("\nSUCCESS: Team assignments added!")
