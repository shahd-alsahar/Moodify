
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

structure = {
    "ui": [
        "__init__.py",
        "main_window.py",
        "home_page.py",
        "mood_page.py",
        "library_page.py",
        "now_playing_page.py",
        "playlists_page.py",
        "settings_page.py",
        "player_bar.py",
        "styles.qss"
    ],

    "ai": [
        "__init__.py",
        "emotion_detector.py",
        "gesture_detector.py",
        "audio_analyzer.py",
        "recommender.py"
    ],

    "core": [
        "__init__.py",
        "camera_manager.py",
        "music_player.py",
        "crossfade.py",
        "visualizer.py"
    ],

    "database": [
        "__init__.py",
        "db_manager.py"
    ],

    "assets/icons": [],
    "assets/images": [],
    "assets/covers": [],

    "music/happy": [],
    "music/sad": [],
    "music/calm": [],
    "music/energetic": [],

    "models": [],
    "tests": []
}

for folder, files in structure.items():
    folder_path = BASE_DIR / folder
    folder_path.mkdir(parents=True, exist_ok=True)

    for filename in files:
        file_path = folder_path / filename

        if not file_path.exists():
            file_path.touch()

    print(f"[CREATED] {folder}")

for filename in ["main.py", "config.py", "README.md"]:
    file_path = BASE_DIR / filename

    if not file_path.exists():
        file_path.touch()

print("\nMoodify project structure is ready!")
