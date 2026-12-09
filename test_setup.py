
from importlib import import_module

libraries = {
    "PySide6": "GUI",
    "PySide6.QtMultimedia": "Music Player",
    "cv2": "Camera",
    "deepface": "Emotion Detection",
    "tensorflow": "Deep Learning",
    "tf_keras": "Keras",
    "mediapipe": "Gesture Recognition",
    "librosa": "Audio Analysis",
    "numpy": "Numerical Processing",
    "soundfile": "Audio Processing",
    "mutagen": "Song Metadata",
    "pyqtgraph": "Audio Visualizer",
    "PIL": "Image Processing",
    "qtawesome": "Icons",
    "sqlite3": "Database"
}

failed = []

print("=" * 50)
print("MOODIFY - SYSTEM TEST")
print("=" * 50)

for library, purpose in libraries.items():
    try:
        import_module(library)
        print(f"[OK] {library}: {purpose}")

    except Exception as e:
        failed.append(library)
        print(f"[ERROR] {library}: {e}")

print("=" * 50)

if not failed:
    print("SUCCESS: All libraries are ready!")
else:
    print("Failed libraries:", failed)
