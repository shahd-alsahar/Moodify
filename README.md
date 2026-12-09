# 🎵 Moodify – AI-Powered Music Player

Moodify is an intelligent desktop music player that combines artificial intelligence, facial emotion recognition, hand gesture recognition, and audio analysis to provide a personalized and interactive music listening experience.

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
- Smooth transitions between tracks using crossfade.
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
3. Music Library
4. Now Playing
5. My Playlists & Favorites
6. Settings

## 📁 Project Structure

```
Moodify/
├── ai/
├── core/
├── ui/
├── database/
├── assets/
├── music/
├── models/
├── tests/
├── main.py
├── config.py
├── requirements.txt
├── create_structure.py
├── test_setup.py
├── TEAM_TASKS.md
├── README.md
└── .gitignore
```

## ⚙️ Installation & Setup

### 1. Prerequisites

- Python 3.11
- Git or GitHub Desktop
- PyCharm or another Python IDE
- Webcam or compatible external camera

### 2. Clone the Repository

Clone the Moodify repository using GitHub Desktop.

### 3. Create a Virtual Environment

```bash
py -3.11 -m venv .venv311
```

Activate the environment on Windows:

```bash
.venv311\Scripts\activate
```

### 4. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Create Required Directories

```bash
python create_structure.py
```

### 6. Verify Installation

```bash
python test_setup.py
```

### 7. Run the Application

Once the application modules are implemented and integrated:

```bash
python main.py
```

## 👥 Team Responsibilities

| Member | Responsibility | Branch |
|---|---|---|
| Youssef Abdalla | GUI, Audio Visualization, Dynamic Mood UI & Integration | member-1-gui |
| Member 2 | Emotion Detection, Gesture Recognition & Camera Management | member-2-camera-ai |
| Member 3 | Music Player, Crossfade & Audio Control | member-3-music-player |
| Member 4 | Audio Analysis & Recommendation System | member-4-recommendation |
| Member 5 | Database & Music Collection | member-5-database |

Detailed task descriptions and file assignments are available in [TEAM_TASKS.md](TEAM_TASKS.md).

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

Music files and large AI model files are not included in the repository. Required resources will be shared separately with team members.

## 🎓 Academic Project

Moodify is being developed as a collaborative academic software project that integrates artificial intelligence, computer vision, digital audio processing, database management, and graphical user interface development.