
# Moodify - Team Tasks

## Member 1
Branch: member-1-gui

Responsibilities:
- Design the six GUI pages.
- Audio Visualization.
- Dynamic Mood UI.
- System Integration.

Assigned Files:
- main.py
- ui/main_window.py
- ui/home_page.py
- ui/mood_page.py
- ui/library_page.py
- ui/now_playing_page.py
- ui/playlists_page.py
- ui/settings_page.py
- ui/player_bar.py
- ui/styles.qss
- core/visualizer.py
- tests/test_visualizer.py

## Member 2
Branch: member-2-camera-ai

Responsibilities:
- Emotion Detection.
- Gesture Recognition.
- Camera Management.
- Real-time video processing.

Assigned Files:
- ai/emotion_detector.py
- ai/gesture_detector.py
- core/camera_manager.py
- tests/test_camera.py
- tests/test_emotion.py
- tests/test_gesture.py

## Member 3
Branch: member-3-music-player

Responsibilities:
- Music Player.
- Audio Controls.
- Crossfade.
- Smooth Track Transitions.

Assigned Files:
- core/music_player.py
- core/crossfade.py
- tests/test_player.py
- tests/test_crossfade.py

## Member 4
Branch: member-4-recommendation

Responsibilities:
- Audio Feature Extraction.
- Audio Analysis.
- Mood-Based Recommendation.
- Playlist Generation.

Assigned Files:
- ai/audio_analyzer.py
- ai/recommender.py
- tests/test_audio.py
- tests/test_recommender.py

## Member 5
Branch: member-5-database

Responsibilities:
- SQLite Database.
- Music Collection.
- Song Metadata.
- Playlists and Favorites Storage.

Assigned Files and Folders:
- database/db_manager.py
- tests/test_database.py
- music/happy/
- music/sad/
- music/calm/
- music/energetic/
- assets/covers/

## Shared Files

- config.py
- requirements.txt
- README.md
- .gitignore

## Project Setup

1. Install Python 3.11.
2. Clone the repository.
3. Open the project in PyCharm.
4. Create a virtual environment.
5. Install dependencies:

   python -m pip install -r requirements.txt

6. Run test_setup.py.
7. Run create_structure.py.
8. Create your assigned branch.

## Team Rules

- Work only on your assigned branch.
- Edit only your assigned files.
- Do not push directly to main.
- Do not rename project files or folders.
- Coordinate changes to shared files.
- Use relative paths instead of personal paths.
- Test your module before submitting.
- Commit and push your changes regularly.
- Create a Pull Request when your module is ready.
- Music files will be shared using Google Drive.
- Do not upload virtual environments or model weights.
