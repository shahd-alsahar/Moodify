from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

structure = {
    "shared": [
        "__init__.py",
        "models.py",
        "event_bus.py",
        "mocks.py"
    ],

    "ui": [
        "__init__.py",
        "main_window.py",
        "home_page.py",
        "themes_page.py",
        "settings_page.py",
        "mood_detection_page.py",
        "gesture_page.py",
        "now_playing_page.py",
        "visualizer_page.py",
        "recommendations_page.py",
        "library_page.py",
        "playlists_page.py"
    ],

    "ui/widgets": [
        "__init__.py",
        "feature_card.py"
    ],

    "ui/styles": [
        "retro_tokens.qss"
    ],

    "ai": [
        "__init__.py",
        "camera_manager.py",
        "emotion_detector.py",
        "gesture_recognizer.py",
        "recommender.py"
    ],

    "core": [
        "__init__.py",
        "audio_player.py",
        "crossfade.py",
        "audio_analyzer.py",
        "theme_manager.py"
    ],

    "database": [
        "__init__.py",
        "db_manager.py",
        "metadata_scanner.py"
    ],

    "assets/icons": [],
    "assets/images": [],
    "assets/covers": [],
    "assets/fonts": [],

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
