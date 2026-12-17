# Owner: Member 5 — tests for database/metadata_scanner.py
import wave

from database.db_manager import DatabaseManager
from database.metadata_scanner import scan_library
from shared.models import AudioFeatures, MoodState


class FakeAnalyzer:
    def analyze(self, file_path):
        return AudioFeatures(bpm=100, mood=MoodState.SAD)


def make_song(folder):
    folder.mkdir(parents=True)
    with wave.open(str(folder / "My Song.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"\x00\x00" * 8000)   # one second of silence


def test_scan_adds_songs_once(tmp_path):
    make_song(tmp_path / "happy")
    (tmp_path / "happy" / "broken.mp3").write_bytes(b"not audio")
    db = DatabaseManager(":memory:")
    assert scan_library(db, tmp_path) == 1
    assert scan_library(db, tmp_path) == 0
    song = db.list_tracks()[0]
    assert (song.title, song.artist, song.duration_sec) == ("My Song", "Unknown Artist", 1.0)
    assert song.mood is MoodState.HAPPY


def test_analyzer_adds_features_later(tmp_path):
    make_song(tmp_path / "calm")
    db = DatabaseManager(":memory:")
    scan_library(db, tmp_path)
    scan_library(db, tmp_path, analyzer=FakeAnalyzer())
    song = db.list_tracks()[0]
    assert song.features.bpm == 100
    assert song.mood is MoodState.CALM
