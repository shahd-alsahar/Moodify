# Moodify Team Assignment
# ========================================
# Owner: Member 5
# Branch: member-5-library-db
# Task: Music Library, Playlists & SQLite Database
# Responsibility: Mutagen tag extraction and music folder indexing.
# ========================================

"""Scan music/ with Mutagen and save every song in the database.

Run from the project root:  python -m database.metadata_scanner
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

import mutagen

from config import ASSETS_DIR, BASE_DIR, MUSIC_DIR, SUPPORTED_AUDIO_EXTENSIONS
from database.db_manager import DatabaseManager
from shared.models import MoodState, Track

COVERS_DIR = ASSETS_DIR / "covers"


def mood_from_folder(path: Path) -> Optional[MoodState]:
    """music/happy/song.mp3 -> Happy. Other folders -> None."""
    try:
        return MoodState.from_str(path.parent.name)
    except ValueError:
        return None


def save_cover(path: Path, covers_dir: Path = COVERS_DIR) -> Optional[str]:
    """Save the album art inside the audio file (if any) and return its path."""
    audio = mutagen.File(path)
    data = None
    if getattr(audio, "pictures", None):                 # FLAC
        data = audio.pictures[0].data
    elif audio is not None and audio.tags:
        for key, value in audio.tags.items():
            if key.startswith("APIC"):                   # MP3 / WAV (ID3)
                data = value.data
                break
            if key == "covr" and value:                  # M4A
                data = bytes(value[0])
                break
    if not data:
        return None
    covers_dir.mkdir(parents=True, exist_ok=True)
    extension = ".png" if data.startswith(b"\x89PNG") else ".jpg"
    cover = covers_dir / (hashlib.md5(data).hexdigest() + extension)
    cover.write_bytes(data)
    return str(cover)


def read_track(path: Path) -> Track:
    """Read one audio file. Raises an error if the file can't be read."""
    audio = mutagen.File(path, easy=True)
    if audio is None:
        raise ValueError("not a supported audio file")
    tags = audio.tags or {}

    def tag(name: str, default: str) -> str:
        values = tags.get(name)
        return str(values[0]) if values else default

    # store paths relative to the project, so they work on every laptop
    stored = path.relative_to(BASE_DIR) if path.is_relative_to(BASE_DIR) else path
    return Track(
        id=0,
        title=tag("title", path.stem),
        artist=tag("artist", "Unknown Artist"),
        album=tag("album", ""),
        file_path=stored.as_posix(),
        duration_sec=round(audio.info.length, 2),
        mood=mood_from_folder(path),
    )


def scan_library(db: DatabaseManager, music_dir: Path = MUSIC_DIR, analyzer=None) -> int:
    """Add new songs to the database and return how many were added.

    `analyzer` is Member 4's AudioAnalyzer. Songs without audio features are
    analyzed when it is given. A mood folder wins over the analyzer's mood.
    """
    known = {t.file_path for t in db.list_tracks()}
    added = 0
    for path in sorted(Path(music_dir).rglob("*")):
        if path.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            continue
        try:
            track = read_track(path)
            is_new = track.file_path not in known
            if is_new:
                track.album_art_path = save_cover(path)
            track_saved = db.add_track(track)
            added += is_new
            if analyzer and track_saved.features is None:
                features = analyzer.analyze(str(path))
                features.mood = mood_from_folder(path) or features.mood
                db.update_features(track_saved.id, features)
        except Exception as error:      # one bad file must not stop the scan
            print(f"Skipped {path.name}: {error}")
    return added


if __name__ == "__main__":
    database = DatabaseManager()
    print(f"Added {scan_library(database)} new songs")
    for song in database.list_tracks():
        mood = song.mood.value if song.mood else "no mood"
        print(f"- {song.title} | {song.artist} | {mood}")
