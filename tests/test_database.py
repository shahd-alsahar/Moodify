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
