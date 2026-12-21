# Moodify Team Assignment
# ========================================
# Owner: Shared
# Branch: main (Pull Request only, frozen Day-0 contracts)
# Task: Shared Contracts, Design Tokens & Contract Tests
# Responsibility: Frozen interfaces and mock providers for standalone development.
# ========================================

"""Moodify — FROZEN mock providers + the interfaces real modules must match.

Part 1 (Protocols): the public surface each real implementation MUST expose:
    EmotionStream    <- ai/emotion_detector.py (Member 2)
    TrackRepository  <- database/db_manager.py (Member 5)
    AudioAnalyzer    <- core/audio_analyzer.py (Member 4)
    Player           <- core/audio_player.py   (Member 3)

Part 2 (Mocks): drop-in fakes with realistic data so every page runs standalone.
At integration, `main.py` swaps `Mock*` for the real class — pages never change.
"""
from __future__ import annotations

import hashlib
import random
from typing import Optional, Protocol, runtime_checkable

from PySide6.QtCore import QObject, QTimer, Signal

from shared.event_bus import event_bus
from shared.models import (
    AudioFeatures,
    MoodReading,
    MoodState,
    PlaybackState,
    Playlist,
    Track,
    VOLUME_STEP_PERCENT,
)


# =========================================================================== #
# Part 1 — Interfaces
# =========================================================================== #
@runtime_checkable
class EmotionStream(Protocol):
    """Emits `MoodReading` on `event_bus.mood_detected` while running."""

    def start(self) -> None: ...
    def stop(self) -> None: ...


@runtime_checkable
class TrackRepository(Protocol):
    def list_tracks(self, mood: Optional[MoodState] = None) -> list[Track]: ...
    def get_track(self, track_id: int) -> Optional[Track]: ...
    def search(self, query: str, mood: Optional[MoodState] = None) -> list[Track]: ...
    def add_track(self, track: Track) -> Track: ...
    def update_features(self, track_id: int, features: AudioFeatures) -> None: ...
    def record_play(self, track_id: int) -> None: ...
    # favorites
    def list_favorites(self) -> list[Track]: ...
    def set_favorite(self, track_id: int, value: bool) -> None: ...
    def toggle_favorite(self, track_id: int) -> bool: ...
    # playlists
    def list_playlists(self) -> list[Playlist]: ...
    def create_playlist(self, name: str, description: str = "") -> Playlist: ...
    def delete_playlist(self, playlist_id: int) -> None: ...
    def add_to_playlist(self, playlist_id: int, track_id: int) -> None: ...
    def remove_from_playlist(self, playlist_id: int, track_id: int) -> None: ...
    def get_playlist_tracks(self, playlist_id: int) -> list[Track]: ...


@runtime_checkable
class AudioAnalyzer(Protocol):
    def analyze(self, file_path: str) -> AudioFeatures: ...


@runtime_checkable
class Player(Protocol):
    """Playback controller. State changes go out on `event_bus.playback_state_changed`,
    track changes on `event_bus.track_selected`. Own signals: position_changed(float sec),
    duration_changed(float sec), volume_changed(int 0..100), muted_changed(bool)."""

    def set_queue(self, tracks: list[Track], start_index: int = 0, autoplay: bool = False) -> None: ...
    def play(self) -> None: ...
    def pause(self) -> None: ...
    def toggle(self) -> None: ...
    def stop(self) -> None: ...
    def next(self) -> None: ...
    def previous(self) -> None: ...
    def seek(self, seconds: float) -> None: ...
    def set_volume(self, percent: int) -> None: ...
    def change_volume(self, delta: int) -> None: ...
    def toggle_mute(self) -> None: ...


# =========================================================================== #
# Part 2 — Sample data
# =========================================================================== #
# (title, artist, album, mood, bpm, duration_sec)
_SAMPLES: list[tuple[str, str, str, MoodState, float, float]] = [
    ("Velvet Static",       "The Analog Hours",  "Warm Signals",   MoodState.CALM,      68, 214),
    ("Slow Tide Radio",     "Olive Room",        "Studio Olive",   MoodState.CALM,      72, 247),
    ("Paper Lantern",       "Mira Voss",         "Quiet Mornings", MoodState.CALM,      64, 198),
    ("Sunday Brass",        "Tangerine Club",    "Golden Hour",    MoodState.HAPPY,    118, 203),
    ("Honey on the Dial",   "Cassette Kids",     "Good Frequency", MoodState.HAPPY,    112, 187),
    ("Dancing in Parchment","Lola Marsh Trio",   "Warm Parchment", MoodState.HAPPY,    124, 221),
    ("Burnt Tangerine",     "Voltage Garden",    "Overdrive",      MoodState.ENERGETIC,152, 192),
    ("Needle Drop Riot",    "The Tonearms",      "Full Spin",      MoodState.ENERGETIC,164, 176),
    ("Brass Knuckle Beat",  "Mono Mayhem",       "Loud Side",      MoodState.ENERGETIC,140, 208),
    ("Rain on the Horn",    "Hollow Reed",       "Grey Wax",       MoodState.SAD,       62, 256),
    ("Last Light, Side B",  "Evelyn Marrow",     "Faded Liner",    MoodState.SAD,       58, 273),
    ("Empty Groove",        "Pale Antenna",      "Silent Press",   MoodState.SAD,       70, 231),
]

# (rms_energy, valence, acousticness, centroid_hz, zcr) per mood
_MOOD_PROFILE: dict[MoodState, tuple[float, float, float, float, float]] = {
    MoodState.CALM:      (0.25, 0.55, 0.80, 1800.0, 0.04),
    MoodState.HAPPY:     (0.60, 0.85, 0.45, 2900.0, 0.08),
    MoodState.ENERGETIC: (0.90, 0.70, 0.15, 4200.0, 0.14),
    MoodState.SAD:       (0.20, 0.15, 0.75, 1500.0, 0.03),
}


def classify_mood(f: AudioFeatures) -> MoodState:
    """Tiny rule-based classifier used ONLY by the mock analyzer."""
    if f.rms_energy >= 0.75 or f.bpm >= 135:
        return MoodState.ENERGETIC
    if f.valence >= 0.65:
        return MoodState.HAPPY
    if f.valence <= 0.30:
        return MoodState.SAD
    return MoodState.CALM


def _features_for(mood: MoodState, bpm: float, rng: random.Random) -> AudioFeatures:
    energy, valence, acoustic, centroid, zcr = _MOOD_PROFILE[mood]
    jitter = lambda v, s: max(0.0, min(1.0, v + rng.uniform(-s, s)))  # noqa: E731
    return AudioFeatures(
        bpm=float(bpm),
        spectral_centroid=round(centroid * rng.uniform(0.9, 1.1), 1),
        zero_crossing_rate=round(zcr * rng.uniform(0.85, 1.15), 4),
        rms_energy=round(jitter(energy, 0.05), 3),
        valence=round(jitter(valence, 0.05), 3),
        acousticness=round(jitter(acoustic, 0.05), 3),
        mood=mood,
    )


def build_sample_tracks() -> list[Track]:
    rng = random.Random(42)  # deterministic
    tracks = []
    for i, (title, artist, album, mood, bpm, dur) in enumerate(_SAMPLES, start=1):
        tracks.append(
            Track(
                id=i,
                title=title,
                artist=artist,
                album=album,
                file_path=f"music/{title.lower().replace(' ', '_').replace(',', '')}.mp3",
                duration_sec=float(dur),
                mood=mood,
                features=_features_for(mood, bpm, rng),
            )
        )
    return tracks


# =========================================================================== #
# Part 2 — Mocks
# =========================================================================== #
class MockEmotionStream(QObject):
    """Fake camera emotion feed. Emits a MoodReading every `interval_ms`.

    Own signal `mood_detected` for local wiring; also publishes to the global
    `event_bus.mood_detected` when `publish_to_bus=True` (default).
    """

    mood_detected = Signal(object)  # MoodReading

    def __init__(self, interval_ms: int = 3000, publish_to_bus: bool = True,
                 seed: Optional[int] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._rng = random.Random(seed)
        self._publish = publish_to_bus
        self._current = MoodState.CALM
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    # -- EmotionStream ------------------------------------------------------ #
    def start(self) -> None:
        self.emit_once()
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    # -- helpers ------------------------------------------------------------ #
    @property
    def current_mood(self) -> MoodState:
        return self._current

    def set_mood(self, mood: MoodState) -> None:
        """Force a mood (handy for theme/recommendation demos) and emit immediately."""
        self._current = mood
        self.emit_once(mood)

    def emit_once(self, mood: Optional[MoodState] = None) -> MoodReading:
        mood = mood or self._current
        confidence = round(self._rng.uniform(0.62, 0.97), 3)
        rest = [m for m in MoodState if m is not mood]
        weights = [self._rng.random() for _ in rest]
        total = sum(weights) or 1.0
        scores = {mood: confidence}
        for m, w in zip(rest, weights):
            scores[m] = round((1.0 - confidence) * w / total, 3)
        reading = MoodReading(mood=mood, confidence=confidence, scores=scores, source="mock")
        self.mood_detected.emit(reading)
        if self._publish:
            event_bus.mood_detected.emit(reading)
        return reading

    def _tick(self) -> None:
        if self._rng.random() < 0.3:  # 30% chance the mood changes
            self._current = self._rng.choice(list(MoodState))
        self.emit_once()


class MockTrackRepository:
    """In-memory TrackRepository seeded with 12 sample tracks across 4 moods."""

    def __init__(self, tracks: Optional[list[Track]] = None) -> None:
        self._tracks: dict[int, Track] = {t.id: t for t in (build_sample_tracks() if tracks is None else tracks)}
        self._excluded: set[str] = set()
        self._playlists: dict[int, Playlist] = {}
        self._next_track_id = max(self._tracks, default=0) + 1
        self._next_playlist_id = 1
        # a couple of seeded playlists so the UI is never empty
        ids = list(self._tracks)
        p = self.create_playlist("Sunday Morning", "Slow and warm")
        for tid in ids[:3]:
            self.add_to_playlist(p.id, tid)
        p = self.create_playlist("Workout Spin", "Maximum tempo")
        for tid in ids[6:9]:
            self.add_to_playlist(p.id, tid)
        if len(ids) > 3:
            self.set_favorite(ids[3], True)

    # -- tracks ------------------------------------------------------------- #
    def list_tracks(self, mood: Optional[MoodState] = None) -> list[Track]:
        return [t for t in self._tracks.values() if mood is None or t.mood == mood]

    def get_track(self, track_id: int) -> Optional[Track]:
        return self._tracks.get(track_id)

    def search(self, query: str, mood: Optional[MoodState] = None) -> list[Track]:
        q = query.strip().lower()
        return [
            t for t in self.list_tracks(mood)
            if not q or q in t.title.lower() or q in t.artist.lower() or q in t.album.lower()
        ]

    def add_track(self, track: Track) -> Track:
        for existing in self._tracks.values():
            if existing.file_path == track.file_path:
                return existing
        if track.id in self._tracks or track.id <= 0 or track.file_path in self._excluded:
            track.id = self._next_track_id
        self._tracks[track.id] = track
        self._next_track_id = max(self._next_track_id, track.id + 1)
        return track

    def is_excluded(self, file_path: str) -> bool:
        return file_path in self._excluded

    def delete_track(self, track_id: int) -> bool:
        track = self._tracks.pop(track_id, None)
        if track is None:
            return False
        self._excluded.add(track.file_path)
        for playlist in self._playlists.values():
            playlist.track_ids[:] = [tid for tid in playlist.track_ids if tid != track_id]
        return True

    def restore_track(self, track: Track) -> Track:
        saved = self.add_track(track)
        self._excluded.discard(saved.file_path)
        return saved

    def update_features(self, track_id: int, features: AudioFeatures) -> None:
        t = self._tracks[track_id]
        t.features = features
        t.mood = features.mood

    def record_play(self, track_id: int) -> None:
        self._tracks[track_id].play_count += 1

    # -- favorites ---------------------------------------------------------- #
    def list_favorites(self) -> list[Track]:
        return [t for t in self._tracks.values() if t.is_favorite]

    def set_favorite(self, track_id: int, value: bool) -> None:
        self._tracks[track_id].is_favorite = value

    def toggle_favorite(self, track_id: int) -> bool:
        t = self._tracks[track_id]
        t.is_favorite = not t.is_favorite
        return t.is_favorite

    # -- playlists ---------------------------------------------------------- #
    def list_playlists(self) -> list[Playlist]:
        return list(self._playlists.values())

    def create_playlist(self, name: str, description: str = "") -> Playlist:
        p = Playlist(id=self._next_playlist_id, name=name, description=description)
        self._playlists[p.id] = p
        self._next_playlist_id += 1
        return p

    def delete_playlist(self, playlist_id: int) -> None:
        self._playlists.pop(playlist_id, None)

    def add_to_playlist(self, playlist_id: int, track_id: int) -> None:
        p = self._playlists[playlist_id]
        if track_id not in p.track_ids:
            p.track_ids.append(track_id)

    def remove_from_playlist(self, playlist_id: int, track_id: int) -> None:
        p = self._playlists[playlist_id]
        if track_id in p.track_ids:
            p.track_ids.remove(track_id)

    def get_playlist_tracks(self, playlist_id: int) -> list[Track]:
        return [self._tracks[i] for i in self._playlists[playlist_id].track_ids if i in self._tracks]


class MockAudioAnalyzer:
    """Deterministic fake Librosa: same file path -> same features. No audio decoding."""

    def analyze(self, file_path: str) -> AudioFeatures:
        seed = int(hashlib.md5(file_path.encode("utf-8")).hexdigest()[:8], 16)
        rng = random.Random(seed)
        mood = rng.choice(list(MoodState))
        feats = _features_for(mood, round(rng.uniform(58, 168), 1), rng)
        feats.mood = classify_mood(feats)
        return feats


class MockPlayer(QObject):
    """Fake playback controller: advances a position timer, no real audio.

    Mirrors the `Player` protocol so Members 1, 2, 4, 5 can test play/pause,
    next, volume, mute and favorites-by-gesture without Member 3's code.
    """

    position_changed = Signal(float)   # seconds
    duration_changed = Signal(float)   # seconds
    volume_changed = Signal(int)       # 0..100
    muted_changed = Signal(bool)

    TICK_MS = 250

    def __init__(self, tracks: Optional[list[Track]] = None, publish_to_bus: bool = True,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._publish = publish_to_bus
        self._queue: list[Track] = []
        self._index = -1
        self._position = 0.0
        self._state = PlaybackState.STOPPED
        self._volume = 70
        self._muted = False
        self._timer = QTimer(self)
        self._timer.setInterval(self.TICK_MS)
        self._timer.timeout.connect(self._on_tick)
        if tracks:
            self.set_queue(tracks)

    # -- read-only state ---------------------------------------------------- #
    @property
    def queue(self) -> list[Track]:
        return list(self._queue)

    @property
    def current_track(self) -> Optional[Track]:
        return self._queue[self._index] if 0 <= self._index < len(self._queue) else None

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def position(self) -> float:
        return self._position

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    # -- Player protocol ---------------------------------------------------- #
    def set_queue(self, tracks: list[Track], start_index: int = 0, autoplay: bool = False) -> None:
        self._queue = list(tracks)
        if not self._queue:
            self._index = -1
            self.stop()
            return
        self._select(max(0, min(start_index, len(self._queue) - 1)))
        if autoplay:
            self.play()

    def play(self) -> None:
        if self.current_track is None:
            if not self._queue:
                return
            self._select(0)
        self._set_state(PlaybackState.PLAYING)
        self._timer.start()

    def pause(self) -> None:
        self._timer.stop()
        if self._state is PlaybackState.PLAYING:
            self._set_state(PlaybackState.PAUSED)

    def toggle(self) -> None:
        if self._state is PlaybackState.PLAYING:
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        self._timer.stop()
        self._position = 0.0
        self.position_changed.emit(0.0)
        self._set_state(PlaybackState.STOPPED)

    def next(self) -> None:
        if not self._queue:
            return
        self._select((self._index + 1) % len(self._queue))

    def previous(self) -> None:
        if not self._queue:
            return
        if self._position > 3.0:  # restart current track first, like a real player
            self.seek(0.0)
        else:
            self._select((self._index - 1) % len(self._queue))

    def seek(self, seconds: float) -> None:
        track = self.current_track
        if track is None:
            return
        self._position = max(0.0, min(seconds, track.duration_sec))
        self.position_changed.emit(self._position)

    def set_volume(self, percent: int) -> None:
        self._volume = max(0, min(100, int(percent)))
        self.volume_changed.emit(self._volume)

    def change_volume(self, delta: int = VOLUME_STEP_PERCENT) -> None:
        self.set_volume(self._volume + delta)

    def toggle_mute(self) -> None:
        self._muted = not self._muted
        self.muted_changed.emit(self._muted)

    # -- internals ---------------------------------------------------------- #
    def _select(self, index: int) -> None:
        self._index = index
        self._position = 0.0
        track = self._queue[index]
        self.duration_changed.emit(track.duration_sec)
        self.position_changed.emit(0.0)
        if self._publish:
            event_bus.track_selected.emit(track)

    def _set_state(self, state: PlaybackState) -> None:
        if state is self._state:
            return
        self._state = state
        if self._publish:
            event_bus.playback_state_changed.emit(state)

    def _on_tick(self) -> None:
        track = self.current_track
        if track is None:
            return
        self._position += self.TICK_MS / 1000.0
        if self._position >= track.duration_sec:
            if self._index + 1 < len(self._queue):
                self._select(self._index + 1)
            else:
                self.stop()
            return
        self.position_changed.emit(self._position)