# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Smooth transitions between audio tracks.
# ========================================

"""Crossfade: the old song fades out while the new song fades in (4 s by default).

How it works:
    A QTimer ticks every 25 ms. Each tick computes the progress t (0 -> 1), smooths it
    (s = t*t*(3 - 2t): slow start, slow end) and sets
        old song volume = cos(s * 90 deg)
        new song volume = sin(s * 90 deg)
    This "equal power" curve keeps the loudness steady in the middle of the fade.
    QTimer runs on the Qt event loop, so the GUI never freezes.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Signal

from config import CROSSFADE_SECONDS

MAX_SECONDS = 12.0


def crossfade_gains(t: float) -> tuple[float, float]:
    """Input: progress t (0.0 = start, 1.0 = end). Output: (old_gain, new_gain)."""
    t = max(0.0, min(1.0, t))
    s = t * t * (3 - 2 * t)              # smooth S-shape: gentle start and end
    return math.cos(s * math.pi / 2), math.sin(s * math.pi / 2)


def _clean_volume(volume: float) -> float:
    """Clamp volume to 0..1, falling back to 0.0 for NaN/inf/invalid values."""
    try:
        v = float(volume)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, v)) if math.isfinite(v) else 0.0


class Crossfader(QObject):
    """Fades one QAudioOutput out and another one in."""

    progress = Signal(float)   # 0.0 .. 1.0 while fading (used by the visualizer)
    finished = Signal()

    def __init__(self, seconds: float = CROSSFADE_SECONDS, parent=None) -> None:
        super().__init__(parent)
        self.duration_ms = 0
        self.set_duration(seconds)
        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self._tick)
        self._clock = QElapsedTimer()
        self._old = self._new = None
        self._volume = 1.0
        self._length = 0
        self._on_finished = None

    def set_duration(self, seconds: float) -> float:
        """Crossfade length in seconds (0 = off, max 12). Output: the applied value."""
        try:
            val = float(seconds)
        except (TypeError, ValueError):
            val = 0.0
        if not math.isfinite(val):
            val = 0.0 if val <= 0 or math.isnan(val) else MAX_SECONDS
        val = max(0.0, min(MAX_SECONDS, val))
        self.duration_ms = int(val * 1000)
        return val

    def is_enabled(self) -> bool:
        return self.duration_ms > 0

    def is_active(self) -> bool:
        return self._timer.isActive()

    def start(self, old_output, new_output, volume: float,
              length_ms: int | None = None, on_finished=None) -> None:
        """Fade old_output -> new_output. `volume` is the user's volume (0..1)."""
        self.finish()
        if old_output is None or new_output is None:
            if on_finished:
                on_finished()
            return
        self._old, self._new = old_output, new_output
        self._volume = _clean_volume(volume)
        self._length = max(1, self.duration_ms if length_ms is None else int(length_ms))
        self._on_finished = on_finished
        self._apply(0.0)
        self._clock.start()
        self._timer.start()

    def set_volume(self, volume: float) -> None:
        """The user moved the volume slider or muted during a fade."""
        self._volume = _clean_volume(volume)
        if self.is_active():
            self._apply(min(1.0, self._clock.elapsed() / self._length))

    def finish(self) -> None:
        """Jump to the end of the fade (new song at full volume)."""
        if self._old is None and self._new is None:
            return
        self._timer.stop()
        self._apply(1.0)
        callback = self._on_finished
        self._old = self._new = self._on_finished = None
        if callback:
            callback()
        self.progress.emit(1.0)
        self.finished.emit()

    def cancel(self) -> None:
        """Stop the fade without finishing it (used by stop())."""
        self._timer.stop()
        self._old = self._new = self._on_finished = None

    def _apply(self, t: float) -> None:
        old_gain, new_gain = crossfade_gains(t)
        if self._old is not None:
            self._old.setVolume(old_gain * self._volume)
        if self._new is not None:
            self._new.setVolume(new_gain * self._volume)

    def _tick(self) -> None:
        t = self._clock.elapsed() / self._length
        if t >= 1.0:
            self.finish()
        else:
            self._apply(t)
            self.progress.emit(t)
