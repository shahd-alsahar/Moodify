# 🎵 Moodify – AI-Powered Music Player

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-FF6F00?style=for-the-badge&logo=tensorflow&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

> Tune in to how you feel.

## 📖 Overview

Moodify is an AI-powered desktop music player designed to deliver a personalized and interactive music listening experience.

The application combines artificial intelligence, computer vision, facial emotion recognition, hand gesture recognition, digital audio processing, and modern interface design.

Moodify analyzes facial expressions in real time to estimate the user's mood and recommend suitable music. Users can also manually select their mood, control playback through hand gestures, visualize audio features, and customize their listening experience.

## 🎬 Project Demo

The project demonstration showcases the main application features, including AI mood detection, gesture-based controls, personalized recommendations, audio visualization, music library management, and adaptive themes.



https://github.com/user-attachments/assets/bc22a028-7000-42dc-92f2-1c7c0dd56193



## ✨ Features

### Artificial Intelligence & Computer Vision

- Real-time facial emotion detection using a webcam.
- AI-powered mood-based music recommendations.
- Hand gesture recognition for contactless music control.
- Camera management and controls.
- Manual mood selection.
- Emotion confidence visualization.

### Music Player & Audio Processing

- Music playback and track navigation.
- Play, pause, seeking, and volume control.
- Smooth crossfade transitions between tracks.
- Audio feature extraction and analysis.
- Real-time waveform visualization.
- Frequency spectrum visualization.
- Audio metadata extraction.

### Personalization & Music Management

- Dynamic UI themes based on the selected or detected mood.
- Personalized music recommendations.
- Music library management.
- Mood-based music filtering.
- Custom playlists and favorites.
- Theme customization.
- SQLite database for music metadata and playlists.

## 🎧 Supported Music Moods

| Mood | Listening Experience |
|---|---|
| Happy | Positive and uplifting music |
| Sad | Emotional and reflective music |
| Calm | Relaxing and peaceful music |
| Energetic | Dynamic and energetic music |

## 🧠 How It Works

1. The user activates the camera or manually selects a mood.
2. The AI module analyzes facial expressions to estimate the user's emotional state.
3. The detected or selected mood is mapped to a music category.
4. The recommendation system suggests suitable tracks.
5. The application adapts its visual theme to the active mood.
6. Users can control music playback through the interface or supported hand gestures.
7. Audio analysis and visualization enhance the listening experience.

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

| Page | Description |
|---|---|
| Home | Mood stations and personalized listening experience |
| AI Mood Detection | Facial emotion analysis, gesture recognition, and mood selection |
| Now Playing | Playback controls and current track information |
| Audio Analysis & Visualizer | Waveform, spectrum, and audio feature visualization |
| Music Library | Music collection, search, and mood-based filtering |
| My Playlists & Favorites | Personalized playlists and saved tracks |
| Settings | Application preferences and theme customization |

## 🏗️ System Architecture

Moodify is organized into multiple functional modules to support collaborative development, maintainability, and application integration.

- **AI Module:** Facial emotion detection, gesture recognition, and camera processing.
- **Core Module:** Music playback, audio processing, crossfade, and recommendation logic.
- **UI Module:** Application pages, user interaction, visualization, and dynamic themes.
- **Database Module:** Music metadata, playlists, favorites, and collection management.

## 📁 Project Structure

```text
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
├── README.md
└── .gitignore
```

## ⚙️ Installation & Setup

### 1. Prerequisites

- Python 3.11
- Git or GitHub Desktop
- PyCharm, VS Code, or another Python IDE
- Webcam or compatible external camera for AI features

### 2. Clone the Repository

```bash
git clone https://github.com/shahd-alsahar/Moodify.git
cd Moodify
```

Alternatively, clone the repository using GitHub Desktop.

### 3. Create a Virtual Environment

```bash
py -3.11 -m venv .venv311
```

Activate the virtual environment on Windows using Command Prompt:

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

```bash
python main.py
```

## 📌 Important Notes

- Music files and large AI model files are not included in the repository.
- Additional resources may be required before running the complete application.
- A webcam is required for real-time facial emotion detection and gesture recognition.
- Manual mood selection provides an alternative to camera-based mood detection.

## 🌿 Collaborative Development

Moodify was developed as a collaborative software project using Git and GitHub for version control, teamwork, and module integration.

The development workflow involved:

- Branch-based development.
- Regular commits and updates.
- Pull Requests for code integration.
- Coordination between team members.
- Integration and testing of application modules.

## 📚 Learning Outcomes

Through this project, the team gained practical experience in:

- Artificial intelligence and computer vision.
- Facial emotion recognition.
- Hand gesture recognition.
- Digital audio processing.
- Desktop application development.
- Graphical user interface design.
- Database integration.
- Software architecture and modular development.
- Git, GitHub, and collaborative software development.
- Software integration and testing.

## 👥 Team Members

- Shahd Alsahar
- Sohila Ismail
- Youssef Abdalla
- Youssef Badr
- Omar Tarek

## 🎓 Academic Project

Moodify was developed as a collaborative academic project for the Multimedia Programming course at Helwan National University.

The project demonstrates the integration of artificial intelligence, multimedia processing, software engineering, and interactive application development.

---

**Moodify — Music that matches your mood.**
