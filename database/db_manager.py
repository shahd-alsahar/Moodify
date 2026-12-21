# Moodify Team Assignment
# ========================================
# Owner: Member 5
# Branch: member-5-library-db
# Task: Music Library, Playlists & SQLite Database
# Responsibility: Manage songs, playlists and favorites using SQLite.
# ========================================

"""SQLite implementation of the TrackRepository interface (shared/mocks.py)."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime
from typing import Optional

from config import DB_PATH
from shared.models import AudioFeatures, MoodState, Playlist, Track

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT NOT NULL,
    artist         TEXT NOT NULL,
    file_path      TEXT NOT NULL UNIQUE,   -- UNIQUE: no song is saved twice
    album          TEXT NOT NULL DEFAULT '',
    duration_sec   REAL NOT NULL DEFAULT 0,
    mood           TEXT,
    features       TEXT,                   -- audio features stored as JSON
    album_art_path TEXT,
    is_favorite    INTEGER NOT NULL DEFAULT 0,
    play_count     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS excluded_tracks (
    file_path TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS playlists (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playlist_tracks (
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    track_id    INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    PRIMARY KEY (playlist_id, track_id)
);
"""


class DatabaseManager:
    def __init__(self, db_path=DB_PATH) -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row      # read columns by name
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def _write(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.conn:                          # saves automatically
            return self.conn.execute(sql, params)

    # -- conversion --------------------------------------------------------
    @staticmethod
    def _features_to_json(features: Optional[AudioFeatures]) -> Optional[str]:
        return json.dumps(asdict(features)) if features else None

    @staticmethod
    def _to_track(row: sqlite3.Row) -> Track:
        data = dict(row)
        data["mood"] = MoodState(data["mood"]) if data["mood"] else None
        if data["features"]:
            features = json.loads(data["features"])
            if features["mood"]:
                features["mood"] = MoodState(features["mood"])
            data["features"] = AudioFeatures(**features)
        data["is_favorite"] = bool(data["is_favorite"])
        return Track(**data)

    def _query(self, sql: str, params: tuple = ()) -> list[Track]:
        return [self._to_track(row) for row in self.conn.execute(sql, params)]

    # -- tracks ------------------------------------------------------------
    def list_tracks(self, mood: Optional[MoodState] = None) -> list[Track]:
        if mood is None:
            return self._query("SELECT * FROM tracks ORDER BY id")
        return self._query("SELECT * FROM tracks WHERE mood = ? ORDER BY id", (mood.value,))

    def get_track(self, track_id: int) -> Optional[Track]:
        found = self._query("SELECT * FROM tracks WHERE id = ?", (track_id,))
        return found[0] if found else None

    def search(self, query: str, mood: Optional[MoodState] = None) -> list[Track]:
        q = query.strip().lower()
        return [t for t in self.list_tracks(mood)
                if not q or any(q in s.lower() for s in (t.title, t.artist, t.album))]

    def add_track(self, track: Track) -> Track:
        """Save a track. If its file is already saved, return the saved one."""
        self._write(
            """INSERT OR IGNORE INTO tracks (title, artist, file_path, album, duration_sec,
                   mood, features, album_art_path, is_favorite, play_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (track.title, track.artist, track.file_path, track.album, track.duration_sec,
             track.mood.value if track.mood else None, self._features_to_json(track.features),
             track.album_art_path, int(track.is_favorite), track.play_count),
        )
        return self._query("SELECT * FROM tracks WHERE file_path = ?", (track.file_path,))[0]

    def is_excluded(self, file_path: str) -> bool:
        return self.conn.execute("SELECT 1 FROM excluded_tracks WHERE file_path = ?", (file_path,)).fetchone() is not None

    def list_excluded(self) -> list[str]:
        return [row[0] for row in self.conn.execute("SELECT file_path FROM excluded_tracks")]

    def delete_track(self, track_id: int) -> bool:
        """Remove library entry, retaining the original audio file."""
        with self.conn:
            row = self.conn.execute("SELECT file_path FROM tracks WHERE id = ?", (track_id,)).fetchone()
            if row is None:
                return False
            self.conn.execute("INSERT OR IGNORE INTO excluded_tracks VALUES (?)", (row[0],))
            self.conn.execute("DELETE FROM tracks WHERE id = ?", (track_id,))
        return True

    def restore_track(self, track: Track) -> Track:
        saved = self.add_track(track)
        self._write("DELETE FROM excluded_tracks WHERE file_path = ?", (track.file_path,))
        return saved

    def update_features(self, track_id: int, features: AudioFeatures) -> None:
        self._write("UPDATE tracks SET features = ?, mood = ? WHERE id = ?",
                    (self._features_to_json(features),
                     features.mood.value if features.mood else None, track_id))

    def record_play(self, track_id: int) -> None:
        self._write("UPDATE tracks SET play_count = play_count + 1 WHERE id = ?", (track_id,))

    # -- favorites ---------------------------------------------------------
    def list_favorites(self) -> list[Track]:
        return self._query("SELECT * FROM tracks WHERE is_favorite = 1 ORDER BY id")

    def set_favorite(self, track_id: int, value: bool) -> None:
        self._write("UPDATE tracks SET is_favorite = ? WHERE id = ?", (int(value), track_id))

    def toggle_favorite(self, track_id: int) -> bool:
        self._write("UPDATE tracks SET is_favorite = 1 - is_favorite WHERE id = ?", (track_id,))
        track = self.get_track(track_id)
        return bool(track and track.is_favorite)

    # -- playlists ---------------------------------------------------------
    def list_playlists(self) -> list[Playlist]:
        rows = self.conn.execute("SELECT * FROM playlists ORDER BY id").fetchall()
        return [
            Playlist(
                id=r["id"], name=r["name"], description=r["description"],
                created_at=datetime.fromisoformat(r["created_at"]),
                track_ids=[t.id for t in self.get_playlist_tracks(r["id"])],
            )
            for r in rows
        ]

    def create_playlist(self, name: str, description: str = "") -> Playlist:
        now = datetime.now()
        cursor = self._write(
            "INSERT INTO playlists (name, description, created_at) VALUES (?, ?, ?)",
            (name, description, now.isoformat()))
        return Playlist(id=cursor.lastrowid, name=name, description=description, created_at=now)

    def delete_playlist(self, playlist_id: int) -> None:
        self._write("DELETE FROM playlists WHERE id = ?", (playlist_id,))

    def add_to_playlist(self, playlist_id: int, track_id: int) -> None:
        self._write("INSERT OR IGNORE INTO playlist_tracks VALUES (?, ?)", (playlist_id, track_id))

    def remove_from_playlist(self, playlist_id: int, track_id: int) -> None:
        self._write("DELETE FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?",
                    (playlist_id, track_id))

    def get_playlist_tracks(self, playlist_id: int) -> list[Track]:
        return self._query(
            """SELECT t.* FROM tracks t JOIN playlist_tracks p ON p.track_id = t.id
               WHERE p.playlist_id = ? ORDER BY p.rowid""", (playlist_id,))