# Moodify — 5-Member Vertical-Slice Task Division

Every team member owns both **PySide6 GUI screens/widgets** and the **underlying feature implementation** for their vertical slice, keeping the retro analog design system consistent across the app.

## Team Allocation Overview

| Member | Branch | GUI Screens & Widgets | Feature Implementation |
|---|---|---|---|
| **Member 1** | `member-1-home-themes` | App Shell (Top Analog Tuner Bar & QSS tokens), **Home**, **Dynamic Mood Themes**, **Settings** | Dynamic mood theme engine, global app state, `main.py` & `config.py` integration |
| **Member 2** | `member-2-camera-ai` | **AI Mood Detection** (circular camera inside gramophone horn + telemetry), **Hand Gesture Control** | OpenCV webcam feed, DeepFace facial emotion detection, MediaPipe 21-point hand gesture recognition (`ai/`) |
| **Member 3** | `member-3-player-visualizer` | **Now Playing** (spinning vinyl turntable + brass tonearm), **Audio Analysis & Visualizer** (waveform & spectrum) | QtMultimedia playback, volume/seek/navigation, 4s crossfade transitions, PyQtGraph visualizer (`core/`) |
| **Member 4** | `member-4-analysis-recs` | **AI Mood Recommendations** (ranked match cards, scoring weights), Librosa readout cards | Librosa audio feature extraction (BPM, centroid, energy, valence) & AI mood recommendation engine (`ai/`, `core/`) |
| **Member 5** | `member-5-library-db` | **Music Library** (mood crates, searchable catalog), **My Playlists & Favorites** (playlists + Favorites tab) | SQLite schema & CRUD for metadata/playlists/favorites, Mutagen tag extraction & folder indexing (`database/`) |

---

## Detailed Member Breakdown

### 1. Member 1 — Shell, Home, Dynamic Themes & Settings (`member-1-home-themes`)
- **GUI (`ui/`)**
  - Build the shared PySide6 main window shell: Top Analog Tuner Bar, page router, status pill (`CAM · CALM 94%`), and global QSS styling tokens (Warm Parchment, Studio Olive, Burnt Tangerine, Antique Brass).
  - Implement **Home** (`ui/home_page.py`), **Dynamic Mood Themes** (`ui/themes_page.py`), and **Settings** (`ui/settings_page.py`).
- **Feature Implementation**
  - Build the dynamic QSS theme switcher that updates surface/accent palettes when detected mood changes (`Calm`, `Happy`, `Energetic`, `Sad`).
  - Wire `main.py` and `config.py` settings persistence (camera index, sampling interval, crossfade duration, theme auto-switch).

### 2. Member 2 — Gramophone Camera, Emotion & Gesture AI (`member-2-camera-ai`)
- **GUI (`ui/`)**
  - Implement **AI Mood Detection** (`ui/mood_detection_page.py`) with the circular OpenCV video widget masked inside the antique brass gramophone horn and live emotion confidence bars.
  - Implement **Hand Gesture Control** (`ui/gesture_page.py`) with the 21-point hand landmark overlay, gesture simulation/calibration controls, and action mapping list.
- **Feature Implementation (`ai/`)**
  - Manage OpenCV webcam capture thread (`ai/camera_manager.py`) emitting circular-cropped frames to the GUI.
  - Run DeepFace emotion inference (`ai/emotion_detector.py`) mapped to `Happy`, `Sad`, `Calm`, and `Energetic`.
  - Run MediaPipe hand gesture recognition (`ai/gesture_recognizer.py`) emitting playback signals (`Open Palm` → Play/Pause, `Victory` → Next, `Thumbs Up` → Favorite, `Closed Fist` → Mute, `Point Up` → Volume +10%).

### 3. Member 3 — Turntable Player, Crossfade & Audio Visualizer (`member-3-player-visualizer`)
- **GUI (`ui/`)**
  - Implement **Now Playing** (`ui/now_playing_page.py`) with the animated spinning vinyl record, brass tonearm, transport controls, seek bar, and Up Next queue.
  - Implement **Audio Analysis & Visualizer** (`ui/visualizer_page.py`) featuring the PyQtGraph time-domain waveform, FFT frequency spectrum, and crossfade transition curve.
- **Feature Implementation (`core/`)**
  - Build the QtMultimedia playback controller (`core/audio_player.py`) supporting play/pause, seek, volume, and queue navigation.
  - Implement dual-deck 4.0-second smooth crossfade transitions (`core/crossfade.py`) and real-time audio buffer streaming to PyQtGraph.

### 4. Member 4 — Audio Feature Extraction & AI Recommendations (`member-4-analysis-recs`)
- **GUI (`ui/`)**
  - Implement **AI Mood Recommendations** (`ui/recommendations_page.py`) showing ranked track cards with match percentages, acoustic reason tags, and scoring weight breakdowns.
  - Provide the Librosa feature readout widgets (`Tempo`, `Centroid`, `Zero-Crossing`, `Energy`, `Valence`, `Acousticness`) used in **Now Playing** and **Audio Analysis**.
- **Feature Implementation (`ai/`, `core/`)**
  - Implement Librosa audio analysis (`core/audio_analyzer.py`) to extract BPM, spectral centroid, zero-crossing rate, RMS energy, and mood classification on track import.
  - Build the recommendation engine (`ai/recommender.py`) combining facial emotion confidence (50%), tempo/spectral similarity (30%), and listening history (20%).

### 5. Member 5 — Music Library, Playlists & SQLite Database (`member-5-library-db`)
- **GUI (`ui/`)**
  - Implement **Music Library** (`ui/library_page.py`) with mood category filter chips (`All`, `Calm`, `Happy`, `Energetic`, `Sad`), live search, featured crates, and track catalog table.
  - Implement **My Playlists & Favorites** (`ui/playlists_page.py`) with playlist crate cards, `New Playlist` dialog, and the `Favorites` track list synced with gesture bookmarking.
- **Feature Implementation (`database/`)**
  - Design and maintain the SQLite database (`database/db_manager.py`) storing tracks, audio features, playlists, and favorites.
  - Implement Mutagen metadata extraction (`database/metadata_scanner.py`) to scan `music/`, read ID3/FLAC tags and album art, and trigger Librosa indexing.

---

## Zero-Blocking Parallel Workflow

To ensure all 5 members work simultaneously from Day 1 without waiting on anyone else:

### 1. Day-0 Frozen Contracts (Committed to `main` Before Branching)
Before any `member-*` branch is created, freeze four lightweight files on `main`:
- **`shared/models.py`**: Dataclasses for `Track`, `MoodState` (`Calm`, `Happy`, `Energetic`, `Sad`), `AudioFeatures`, `Playlist`, and `GestureEvent`.
- **`shared/event_bus.py`**: Central PySide6 `QObject` signal bus (`mood_detected`, `gesture_triggered`, `track_selected`, `playback_state_changed`, `theme_changed`).
- **`shared/mocks.py`**: Drop-in mock providers (`MockEmotionStream`, `MockTrackRepository`, `MockAudioAnalyzer`, `MockPlayer`) returning realistic sample data.
- **`ui/styles/retro_tokens.qss`**: Frozen QSS stylesheet derived from `DESIGN.md` so all 5 members style their widgets immediately without waiting for the app shell.

### 2. Standalone Runnable Pages (No Dependency on `main.py`)
Every member builds their GUI pages as independent `QWidget` classes with an `if __name__ == "__main__":` launcher at the bottom of each file:
- **Member 1** runs `home_page.py`, `themes_page.py`, and `settings_page.py` against `MockEmotionStream` and `MockPlayer`.
- **Member 2** runs `mood_detection_page.py` and `gesture_page.py` directly with their OpenCV/DeepFace/MediaPipe loop—emitting signals to `event_bus` without needing the audio player.
- **Member 3** runs `now_playing_page.py` and `visualizer_page.py` using local sample `.mp3`/`.wav` files and `MockTrackRepository`—no database or camera required.
- **Member 4** runs `recommendations_page.py` using `MockTrackRepository` and `MockEmotionStream` to test Librosa scoring and ranked UI cards.
- **Member 5** runs `library_page.py` and `playlists_page.py` directly against `database/db_manager.py` and sample `music/` files—no AI models required.

### 3. Exclusive File Ownership (Zero Merge Conflicts)

| Member | Exclusive Files (No Other Branch Touches These) |
|---|---|
| **Member 1** | `ui/main_window.py`, `ui/home_page.py`, `ui/themes_page.py`, `ui/settings_page.py`, `core/theme_manager.py`, `config.py`, `main.py` |
| **Member 2** | `ui/mood_detection_page.py`, `ui/gesture_page.py`, `ai/camera_manager.py`, `ai/emotion_detector.py`, `ai/gesture_recognizer.py` |
| **Member 3** | `ui/now_playing_page.py`, `ui/visualizer_page.py`, `core/audio_player.py`, `core/crossfade.py` |
| **Member 4** | `ui/recommendations_page.py`, `ui/widgets/feature_card.py`, `core/audio_analyzer.py`, `ai/recommender.py` |
| **Member 5** | `ui/library_page.py`, `ui/playlists_page.py`, `database/db_manager.py`, `database/metadata_scanner.py` |

### 4. Final Integration (PR Merge Only)
Once all 5 branches pass standalone testing, each member merges to `main` via Pull Request. `main.py` simply registers the 5 `QWidget` pages into the shell router and connects the real `ai/`, `core/`, and `database/` modules to `shared/event_bus.py` in place of `shared/mocks.py`.
