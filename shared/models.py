
"""Moodify — FROZEN Day-0 data contracts.

Every module (ui/, ai/, core/, database/) exchanges data through these types.
Do NOT change or remove existing fields on a member branch. If you need a new
field, open a PR against main that only touches this file and tell the team.
Adding fields WITH defaults at the END of a dataclass is the only safe change.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class MoodState(str, Enum):
    CALM = "Calm"
    HAPPY = "Happy"
    ENERGETIC = "Energetic"
    SAD = "Sad"

    @property
    def key(self) -> str:
        """Lower-case key, used for QSS [mood="calm"] selectors and DB values."""
        return self.value.lower()

    @classmethod
    def from_str(cls, value: str) -> "MoodState":
        """Case-insensitive parse: 'happy' / 'HAPPY' / 'Happy' -> MoodState.HAPPY."""
        try:
            return cls(value.strip().title())
        except ValueError as exc:
            valid = ", ".join(m.value for m in cls)
            raise ValueError(f"Unknown mood {value!r}. Valid moods: {valid}") from exc


class PlaybackState(str, Enum):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


class GestureType(str, Enum):
    OPEN_PALM = "Open Palm"
    VICTORY = "Victory"
    THUMBS_UP = "Thumbs Up"
    CLOSED_FIST = "Closed Fist"
    POINT_UP = "Point Up"  # Kept for backward compatibility
    THUMBS_DOWN = "Thumbs Down"
    SWIPE_RIGHT = "Swipe Right"
    SWIPE_LEFT = "Swipe Left"


class GestureAction(str, Enum):
    # Existing actions kept for backward compatibility
    PLAY_PAUSE = "play_pause"
    NEXT = "next"
    FAVORITE = "favorite"
    MUTE = "mute"
    VOLUME_UP = "volume_up"

    # New actions
    VOLUME_DOWN = "volume_down"
    PREVIOUS = "previous"
    STOP = "stop"
    PAUSE = "pause"
    PLAY = "play"


# Default gesture -> action mapping (Member 2 emits, Member 3/5 consume).
GESTURE_ACTION_MAP: dict[GestureType, GestureAction] = {
    GestureType.OPEN_PALM: GestureAction.PAUSE,
    GestureType.VICTORY: GestureAction.STOP,
    GestureType.THUMBS_UP: GestureAction.VOLUME_UP,
    GestureType.THUMBS_DOWN: GestureAction.VOLUME_DOWN,
    GestureType.CLOSED_FIST: GestureAction.PLAY,
    GestureType.SWIPE_RIGHT: GestureAction.NEXT,
    GestureType.SWIPE_LEFT: GestureAction.PREVIOUS,

    # Legacy gesture mapping
    GestureType.POINT_UP: GestureAction.VOLUME_UP,
}

VOLUME_STEP_PERCENT = 10


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class AudioFeatures:
    """Librosa-derived features (Member 4 produces, everyone reads)."""

    bpm: float = 0.0
    spectral_centroid: float = 0.0
    zero_crossing_rate: float = 0.0
    rms_energy: float = 0.0
    valence: float = 0.0
    acousticness: float = 0.0
    mood: Optional[MoodState] = None


@dataclass
class Track:
    id: int
    title: str
    artist: str
    file_path: str
    album: str = ""
    duration_sec: float = 0.0
    mood: Optional[MoodState] = None
    features: Optional[AudioFeatures] = None
    album_art_path: Optional[str] = None
    is_favorite: bool = False
    play_count: int = 0


@dataclass
class Playlist:
    id: int
    name: str
    track_ids: list[int] = field(default_factory=list)
    description: str = ""
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class MoodReading:
    """One facial-emotion inference result (payload of mood_detected)."""

    mood: MoodState
    confidence: float
    scores: dict[MoodState, float] = field(default_factory=dict)
    source: str = "camera"
    timestamp: float = field(default_factory=time.time)


@dataclass
class GestureEvent:
    """One recognised hand gesture (payload of gesture_triggered)."""

    gesture: GestureType
    action: GestureAction
    confidence: float = 1.0
    timestamp: float = field(default_factory=time.time)

    @classmethod
    def from_gesture(
        cls,
        gesture: GestureType,
        confidence: float = 1.0,
    ) -> "GestureEvent":
        return cls(gesture, GESTURE_ACTION_MAP[gesture], confidence)

