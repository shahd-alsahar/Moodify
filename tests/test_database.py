# Moodify Team Assignment
# ========================================
# Owner: Member 5
# Branch: member-5-library-db
# Task: Music Library, Playlists & SQLite Database
# Responsibility: Test database operations.
# ========================================

from database.db_manager import DatabaseManager
from shared.models import AudioFeatures, MoodState, Track


def make_db():
    db = DatabaseManager(":memory:")  # temporary database, no file created
    song = db.add_track(Track(0, "Sunday Brass", "Tangerine Club", "music/happy/a.mp3",
                              mood=MoodState.HAPPY))
    return db, song


def test_add_search_and_filter():
    db, song = make_db()
    assert db.add_track(Track(0, "x", "y", "music/happy/a.mp3")).id == song.id
    assert len(db.list_tracks()) == 1
    assert db.search("brass")[0].title == "Sunday Brass"
    assert db.list_tracks(MoodState.SAD) == []


def test_features_are_saved():
    db, song = make_db()
    db.update_features(song.id, AudioFeatures(bpm=60, mood=MoodState.SAD))
    saved = db.get_track(song.id)
    assert saved.features.bpm == 60
    assert saved.mood is MoodState.SAD


def test_favorites_and_plays():
    db, song = make_db()
    assert db.toggle_favorite(song.id) is True
    assert len(db.list_favorites()) == 1
    db.set_favorite(song.id, False)
    db.record_play(song.id)
    assert db.list_favorites() == []
    assert db.get_track(song.id).play_count == 1


def test_playlists():
    db, song = make_db()
    playlist = db.create_playlist("Morning")
    db.add_to_playlist(playlist.id, song.id)
    db.add_to_playlist(playlist.id, song.id)
    assert db.list_playlists()[0].track_ids == [song.id]
    db.remove_from_playlist(playlist.id, song.id)
    assert db.get_playlist_tracks(playlist.id) == []
    db.delete_playlist(playlist.id)
    assert db.list_playlists() == []


def test_delete_track_cascades_and_restore():
    db, song = make_db()
    p = db.create_playlist("Keep playlist")
    db.add_to_playlist(p.id, song.id)
    db.set_favorite(song.id, True)
    assert db.delete_track(song.id)
    assert not db.delete_track(song.id)
    assert db.get_track(song.id) is None
    assert db.list_favorites() == []
    assert db.get_playlist_tracks(p.id) == []
    assert db.is_excluded(song.file_path)
    restored = db.restore_track(Track(0, song.title, song.artist, song.file_path))
    assert not db.is_excluded(song.file_path)
    assert restored.id != song.id
    db.close()


def test_scan_exclusion_and_explicit_import(tmp_path, monkeypatch):
    from database import metadata_scanner as scanner
    monkeypatch.setattr(scanner, "MUSIC_DIR", tmp_path)
    path = tmp_path / "song.mp3"
    path.write_bytes(b"test fixture")
    monkeypatch.setattr(scanner, "read_track", lambda p: Track(0, "Song", "Artist", p.resolve().as_posix()))
    monkeypatch.setattr(scanner, "save_cover", lambda p: None)
    class Analyzer:
        def analyze(self, file_path):
            return AudioFeatures(bpm=100, mood=MoodState.HAPPY)
    db = DatabaseManager(":memory:")
    assert scanner.scan_library(db, tmp_path, Analyzer()) == 1
    song = db.list_tracks()[0]
    assert db.delete_track(song.id)
    assert path.exists()
    assert scanner.scan_library(db, tmp_path, Analyzer()) == 0
    restored = scanner.import_track(db, path, Analyzer())
    assert restored.features.bpm == 100
    assert scanner.import_track(db, path, Analyzer()).id == restored.id
    assert len(db.list_tracks()) == 1
    db.close()


def test_managed_import(tmp_path, monkeypatch):
    import wave
    from database import metadata_scanner as scanner
    music = tmp_path / "project" / "music"
    monkeypatch.setattr(scanner, "BASE_DIR", music.parent)
    monkeypatch.setattr(scanner, "MUSIC_DIR", music)
    def make_wav(path, sample):
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as audio:
            audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            audio.writeframes(sample * 8000)
        return path
    class Analyzer:
        def analyze(self, file_path):
            return AudioFeatures(bpm=100, mood=MoodState.HAPPY)
    source = make_wav(tmp_path / "external" / "song.wav", b"\x01\x00")
    duplicate = tmp_path / "renamed.wav"
    duplicate.write_bytes(source.read_bytes())
    other = make_wav(tmp_path / "other" / "song.wav", b"\x02\x00")
    db = DatabaseManager(":memory:")
    try:
        first = scanner.import_track(db, source, Analyzer())
        assert first.file_path == "music/imported/song.wav"
        assert source.exists()
        assert first.features.bpm == 100
        db.set_favorite(first.id, True)
        assert scanner.import_track(db, duplicate, Analyzer()).is_favorite
        second = scanner.import_track(db, other, Analyzer())
        assert second.file_path == "music/imported/song_1.wav"
        assert db.delete_track(first.id)
        assert scanner.scan_library(db, music, Analyzer()) == 0
        restored = scanner.import_track(db, duplicate, Analyzer())
        assert restored.file_path == first.file_path
        assert len(list(music.rglob("*.wav"))) == 2
        assert len(db.list_tracks()) == 2
    finally:
        db.close()


def test_import_failure_cleanup(tmp_path, monkeypatch):
    import wave
    import pytest
    from database import metadata_scanner as scanner
    music = tmp_path / "music"
    monkeypatch.setattr(scanner, "BASE_DIR", tmp_path)
    monkeypatch.setattr(scanner, "MUSIC_DIR", music)
    source = tmp_path / "song.wav"
    with wave.open(str(source), "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\x00\x00" * 8000)
    class BrokenAnalyzer:
        def analyze(self, file_path):
            raise RuntimeError("analysis failed")
    db = DatabaseManager(":memory:")
    try:
        with pytest.raises(RuntimeError):
            scanner.import_track(db, source, BrokenAnalyzer())
        assert source.exists()
        assert db.list_tracks() == []
        assert not list(music.rglob("*.wav"))
        assert not list(music.rglob("*.tmp"))
    finally:
        db.close()