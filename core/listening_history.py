# Moodify Team Assignment
# Owner: Member 4 | Branch: member-4-analysis-recs
"""Track qualified plays using the shared player's public signals.

Position changes include seeks, so listening time is a conservative estimate
of forward playback, bounded by monotonic wall time. A session starts at a
track_changed signal or after Stop; Pause/Resume preserves the session.
"""
from __future__ import annotations

import logging
import math
import time

from shared.models import PlaybackState

log = logging.getLogger(__name__)


class ListeningHistoryTracker:
    """One tracker per shared AudioPlayer, using the existing repository."""

    def __init__(self, player, repo, minimum_seconds=10.0, *, clock=time.monotonic):
        self.player = player
        self.repo = repo
        self.minimum_seconds = float(minimum_seconds)
        if not math.isfinite(self.minimum_seconds) or self.minimum_seconds <= 0:
            raise ValueError("minimum_seconds must be positive and finite")
        self._clock = clock
        self._track = player.current_track
        self._state = player.state
        self._listened = 0.0
        self._recorded = False
        self._closed = False
        self._last_time = self._clock()
        self._last_position = float(player.position)
        self._connections = (
            (player.track_changed, self._on_track),
            (player.state_changed, self._on_state),
            (player.position_changed, self._on_position),
        )
        for signal, slot in self._connections:
            signal.connect(slot)

    def _baseline(self):
        self._last_time = self._clock()
        self._last_position = float(self.player.position)

    def _reset_session(self):
        self._listened = 0.0
        self._recorded = False
        self._baseline()

    def _on_track(self, track):
        if self._closed:
            return
        self._track = track
        self._state = self.player.state
        self._reset_session()

    def _on_state(self, state):
        if self._closed:
            return
        self._state = state
        if state == PlaybackState.STOPPED:
            self._reset_session()
        else:
            # Do not count time spent paused or waiting to resume.
            self._baseline()

    def _on_position(self, position):
        if self._closed:
            return
        now = self._clock()
        position = float(position)
        if not math.isfinite(position):
            return
        elapsed = now - self._last_time
        advance = position - self._last_position
        self._last_time, self._last_position = now, position
        if (self._recorded or self._track is None
                or self.player.current_track is not self._track
                or self._state != PlaybackState.PLAYING
                or self.player.state != PlaybackState.PLAYING):
            return
        # Ignore backwards jumps, large forward seeks, and long gaps with no
        # progress events. Allow a small tolerance for Qt's event jitter.
        if not (0 < elapsed <= 2.0 and 0 < advance <= elapsed + 0.15):
            return
        self._listened += min(advance, elapsed)
        if self._listened + 1e-9 >= self.minimum_seconds:
            self._record_play()

    def _record_play(self):
        track = self._track
        try:
            if self.repo.get_track(track.id) is None:
                self._recorded = True  # not a song in this repository
                return
            self.repo.record_play(track.id)
        except Exception:
            # Do not interrupt playback if the database is temporarily busy.
            log.exception("Could not record play for track %s", track.id)
            return
        self._recorded = True  # mark before readback to avoid double writes
        try:
            saved = self.repo.get_track(track.id)
            if saved is not None:
                # Real DB returns a fresh object; mock DB may return the same one.
                track.play_count = saved.play_count
        except Exception:
            log.exception("Could not refresh play count for track %s", track.id)

    def close(self):
        """Disconnect before the repository closes; safe to call twice."""
        if self._closed:
            return
        self._closed = True
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass