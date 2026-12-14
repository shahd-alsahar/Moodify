# Moodify Team Assignment
# ========================================
# Owner: Shared
# Branch: main (Pull Request only, frozen Day-0 contracts)
# Task: Shared Contracts, Design Tokens & Contract Tests
# Responsibility: Frozen central PySide6 signal bus shared by all modules.
# ========================================

"""Moodify — FROZEN central signal bus.

One process-wide `event_bus` instance. Producers emit, consumers connect.
Nobody imports another member's module just to talk to it — use the bus.

    from shared.event_bus import event_bus
    event_bus.mood_detected.connect(self.on_mood)
    event_bus.track_selected.emit(track)

Payload types (all defined in shared/models.py):
    mood_detected            -> MoodReading        (Member 2 emits; 1, 4 consume)
    gesture_triggered        -> GestureEvent       (Member 2 emits; 3, 5 consume)
    track_selected           -> Track              (Library/Recs/Playlists emit; 3 consumes)
    playback_state_changed   -> PlaybackState      (Member 3 emits; 1, 2 consume)
    theme_changed            -> MoodState          (Member 1 emits; every page may consume)

Signals are declared with `object` so dataclasses pass through untouched.
Emitting from a worker thread is safe: Qt queues delivery to the receiver's thread.
Adding a signal = PR to `main` touching only this file.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class EventBus(QObject):
    mood_detected = Signal(object)           # MoodReading
    gesture_triggered = Signal(object)       # GestureEvent
    track_selected = Signal(object)          # Track
    playback_state_changed = Signal(object)  # PlaybackState
    theme_changed = Signal(object)           # MoodState


event_bus = EventBus()
