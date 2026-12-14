# 🎵 Moodify – AI-Powered Music Player

Moodify is an intelligent desktop music player that combines artificial intelligence, facial emotion recognition, hand gesture recognition, and audio analysis to provide a personalized and interactive music listening experience, wrapped in a retro analog (gramophone and turntable) design.

The application aims to detect the user's emotional state in real time and recommend music that matches their mood.

## ✨ Planned Features

- Real-time facial emotion detection using a webcam.
- Hand gesture recognition for contactless music control.
- AI-powered mood-based music recommendations.
- Audio feature extraction and analysis.
- Interactive and modern graphical user interface.
- Dynamic UI themes based on the user's mood.
- Real-time waveform and frequency spectrum visualization.
- Music playback, volume control, seeking, and track navigation.
- Smooth transitions between tracks using a 4-second crossfade.
- Music library management.
- Personalized playlists and favorites.
- SQLite database for music metadata and playlists.

## 🛠️ Technologies & Libraries

| Technology | Purpose |
|---|---|
| Python 3.11 | Core programming language |
| PySide6 | Graphical user interface |
| OpenCV | Camera and image processing |
| DeepFace | Facial emotion recognition |
| TensorFlow | Deep learning backend |
| MediaPipe | Hand gesture recognition |
| Librosa | Audio analysis and feature extraction |
| NumPy | Numerical processing |
| QtMultimedia | Music playback |
| PyQtGraph | Audio visualization |
| SQLite | Database management |
| Mutagen | Audio metadata extraction |
| Pillow | Image processing |
| QtAwesome | UI icons |

## 🖥️ Application Pages

1. Home
2. AI Mood Detection
3. Hand Gesture Control
4. Now Playing
5. Audio Analysis & Visualizer
6. AI Mood Recommendations
7. Music Library
8. My Playlists & Favorites
9. Dynamic Mood Themes
10. Settings

## 📁 Project Structure

```
Moodify/
├── main.py                        # Member 1  – application entry point
├── config.py                      # Member 1  – paths, defaults, settings
├── requirements.txt
├── pytest.ini
├── create_structure.py
├── setup_team.py
├── test_setup.py
├── TEAM_TASKS.md
├── README.md
├── .gitignore
│
├── shared/                        # 🔒 Frozen Day-0 contracts (changes via PR to main only)
│   ├── models.py                  #    Track, MoodState, AudioFeatures, Playlist, GestureEvent
│   ├── event_bus.py               #    Central PySide6 signal bus
│   └── mocks.py                   #    Interfaces + mock providers
│
├── ui/
│   ├── main_window.py             # Member 1
│   ├── home_page.py               # Member 1
│   ├── themes_page.py             # Member 1
│   ├── settings_page.py           # Member 1
│   ├── mood_detection_page.py     # Member 2
│   ├── gesture_page.py            # Member 2
│   ├── now_playing_page.py        # Member 3
│   ├── visualizer_page.py         # Member 3
│   ├── recommendations_page.py    # Member 4
│   ├── library_page.py            # Member 5
│   ├── playlists_page.py          # Member 5
│   ├── widgets/
│   │   └── feature_card.py        # Member 4
│   └── styles/
│       └── retro_tokens.qss       # 🔒 Frozen design tokens
│
├── ai/
│   ├── camera_manager.py          # Member 2
│   ├── emotion_detector.py        # Member 2
│   ├── gesture_recognizer.py      # Member 2
│   └── recommender.py             # Member 4
│
├── core/
│   ├── audio_player.py            # Member 3
│   ├── crossfade.py               # Member 3
│   ├── audio_analyzer.py          # Member 4
│   └── theme_manager.py           # Member 1
│
├── database/
│   ├── db_manager.py              # Member 5
│   └── metadata_scanner.py        # Member 5
│
├── assets/
│   ├── icons/
│   ├── images/
│   ├── covers/
│   └── fonts/
├── music/
│   ├── happy/
│   ├── sad/
│   ├── calm/
│   └── energetic/
├── models/
└── tests/
```

## ⚙️ Installation & Setup

### 1. Prerequisites

- Python 3.11
- Git or GitHub Desktop
- PyCharm or another Python IDE
- Webcam or compatible external camera

### 2. Clone the Repository

Clone the Moodify repository using GitHub Desktop or `git clone`.

### 3. Create a Virtual Environment

Windows:

```bash
py -3.11 -m venv .venv311
.venv311\Scripts\activate
```

macOS / Linux:

```bash
python3.11 -m venv .venv311
source .venv311/bin/activate
```

### 4. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Create Required Directories and Headers

```bash
python create_structure.py
python setup_team.py
```

### 6. Verify Installation

```bash
python test_setup.py
python -m pytest
```

### 7. Run the Application

Once the application modules are implemented and integrated:

```bash
python main.py
```

> On macOS, use `python3` for any command run outside the virtual environment.

## 👥 Team Responsibilities

| Member | Responsibility | Branch |
|---|---|---|
| Youssef Abdalla | Shell, Home, Dynamic Themes & Settings | member-1-home-themes |
| Member 2 | Gramophone Camera, Emotion & Gesture AI | member-2-camera-ai |
| Member 3 | Turntable Player, Crossfade & Audio Visualizer | member-3-player-visualizer |
| Member 4 | Audio Feature Extraction & AI Recommendations | member-4-analysis-recs |
| Member 5 | Music Library, Playlists & SQLite Database | member-5-library-db |

Detailed task descriptions and file assignments are available in [TEAM_TASKS.md](TEAM_TASKS.md).

## 🧩 Zero-Blocking Workflow

Every member can start on Day 1 without waiting for anyone else.

- **Frozen contracts:** `shared/models.py`, `shared/event_bus.py`, `shared/mocks.py` and `ui/styles/retro_tokens.qss` are committed to `main` before any member branch is created. Change them only through a small, announced Pull Request to `main`.
- **Standalone pages:** every page is an independent `QWidget` with an `if __name__ == "__main__":` launcher. Run it from the project root, for example `python -m ui.home_page`.
- **Mocks first:** develop against `MockEmotionStream`, `MockTrackRepository`, `MockAudioAnalyzer` and `MockPlayer` from `shared/mocks.py`.
- **Talk through the event bus:** modules communicate with `shared/event_bus.py` signals (`mood_detected`, `gesture_triggered`, `track_selected`, `playback_state_changed`, `theme_changed`) instead of importing each other.
- **Match the interfaces:** real classes must satisfy the Protocols in `shared/mocks.py`, so integration is a one-line swap in `main.py`.

## 🌿 GitHub Workflow

- The main branch represents the integrated project.
- Each team member must create and publish their assigned branch.
- Members should work only on their assigned files.
- Changes must be committed and pushed regularly.
- Direct pushes to main are not allowed for team members.
- Completed modules must be submitted through Pull Requests.
- Pull Requests must be reviewed before merging.
- Changes to shared files must be coordinated with the team.

## 🎧 Music Categories

- Happy
- Sad
- Calm
- Energetic

Music files and large AI model files are not included in the repository. Required resources will be shared separately with team members (Google Drive).

## 🎓 Academic Project

Moodify is being developed as a collaborative academic software project that integrates artificial intelligence, computer vision, digital audio processing, database management, and graphical user interface development.