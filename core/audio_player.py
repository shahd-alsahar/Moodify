# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Audio playback, queue, volume and seeking.
# ========================================

"""Moodify audio player (implements the `Player` protocol from shared/mocks.py).

Idea: TWO QMediaPlayer "decks". The current song plays on one deck while the
next song is loaded on the other, so both can sound together during the 4 s
crossfade. QMediaPlayer decodes audio on its own threads and every fade uses
QTimer, so the GUI never freezes.

Talks to the team through shared/event_bus.py:
    emits    track_selected (new current Track), playback_state_changed (PlaybackState)
    listens  track_selected (play a Track chosen in Library / Recs / Playlists)
             gesture_triggered (Open Palm, Victory, Closed Fist, Point Up)

Extra signal for the visualizer: audio_buffer(np.ndarray float32 mono, sample_rate)
carries the decoded audio that is playing right now (Qt 6.8 QAudioBufferOutput).
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Optional

import numpy as np
from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import (
    QAudioBufferOutput, QAudioFormat, QAudioOutput, QMediaPlayer,
)

from config import BASE_DIR, CROSSFADE_SECONDS, SUPPORTED_AUDIO_EXTENSIONS
from core.crossfade import Crossfader
from shared.event_bus import event_bus
from shared.models import (
    GestureAction, GestureEvent, PlaybackState, Track, VOLUME_STEP_PERCENT,
)


def file_of(track: Track) -> Path:
    """Absolute path of a track's file (relative paths start at the project folder)."""
    path = Path(track.file_path)
    return path if path.is_absolute() else BASE_DIR / path


def is_playable(track: Optional[Track]) -> bool:
    if track is None or not getattr(track, "file_path", ""):
        return False
    try:
        path = file_of(track)
        return (path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS
                and path.is_file() and path.stat().st_size > 0)
    except OSError:
        return False


def as_track(item, number: int = 0) -> Track:
    """Accept a Track or a plain file path (handy for quick tests)."""
    if isinstance(item, Track):
        return item
    path = Path(item)
    return Track(id=-(number + 1), title=path.stem, artist="Unknown Artist", file_path=str(path))


def _no_op() -> None:
    pass


def _warm_up(obj: QObject) -> QObject:
    """Prevent a PySide6 + Qt Multimedia freeze (deadlock).

    The first time Qt calls connectNotify()/disconnectNotify() on an object created
    from Python, PySide must take the Python lock (GIL) to check for a Python override,
    then it remembers the answer. If that first time happens on Qt's audio thread
    (when it deletes its renderer after a song change, seek or stop) while the GUI
    thread holds the GIL, both threads wait for each other forever.
    One connect + disconnect here makes that first check happen on the GUI thread."""
    obj.destroyed.connect(_no_op)
    obj.destroyed.disconnect(_no_op)
    return obj


class _Deck:
    """One QMediaPlayer with its own volume (QAudioOutput) and audio tap for the visualizer."""

    def __init__(self, parent: QObject) -> None:
        self.output = _warm_up(QAudioOutput(parent))
        self.player = _warm_up(QMediaPlayer(parent))
        self.player.setAudioOutput(self.output)
        fmt = QAudioFormat()
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Float)
        fmt.setChannelCount(1)
        fmt.setSampleRate(44100)
        self.tap = _warm_up(QAudioBufferOutput(fmt, parent))
        self.player.setAudioBufferOutput(self.tap)
        self.track: Optional[Track] = None


class AudioPlayer(QObject):
    position_changed = Signal(float)      # seconds
    duration_changed = Signal(float)      # seconds
    volume_changed = Signal(int)          # 0..100
    muted_changed = Signal(bool)
    track_changed = Signal(object)        # Track
    state_changed = Signal(object)        # PlaybackState
    queue_changed = Signal(list)          # list[Track]
    shuffle_changed = Signal(bool)
    repeat_changed = Signal(str)          # "off" | "all" | "one"
    audio_buffer = Signal(object, int)    # samples, sample rate (for PyQtGraph)
    crossfade_progress = Signal(float)    # 0..1 while crossfading
    error_occurred = Signal(str)

    def __init__(self, tracks: Optional[list] = None, publish_to_bus: bool = True,
                 crossfade_seconds: float = CROSSFADE_SECONDS, parent=None) -> None:
        super().__init__(parent)
        self._publish = publish_to_bus
        self._decks = [_Deck(self), _Deck(self)]
        self._deck = self._decks[0]                 # deck of the current song
        self.crossfader = Crossfader(crossfade_seconds, self)
        self.crossfader.progress.connect(self.crossfade_progress)

        self._queue: list[Track] = []
        self._index = -1
        self._state = PlaybackState.STOPPED
        self._volume = 70
        self._muted = False
        self._announcing = False                    # True while we emit track_selected
        self._shuffle = False
        self._original: list[Track] = []            # queue order before shuffle
        self._repeat = "off"
        self._errors_in_a_row = 0
        self._failing = False
        self._pending_seek: Optional[int] = None    # seek asked while a file was loading

        for deck in self._decks:
            p = deck.player
            p.positionChanged.connect(lambda ms, d=deck: self._on_position(d, ms))
            p.durationChanged.connect(
                lambda ms, d=deck: d is self._deck and self.duration_changed.emit(ms / 1000))
            p.mediaStatusChanged.connect(lambda st, d=deck: self._on_status(d, st))
            p.errorOccurred.connect(lambda e, msg, d=deck: d is self._deck and self._fail(msg))
            p.playbackStateChanged.connect(lambda st, d=deck: self._on_qt_state(d, st))
            deck.tap.audioBufferReceived.connect(lambda buf, d=deck: self._on_buffer(d, buf))

        if publish_to_bus:
            event_bus.track_selected.connect(self._on_track_selected)
            event_bus.gesture_triggered.connect(self.handle_gesture)
        if tracks:
            self.set_queue(tracks)

    # ------------------------------------------------------------ read-only state
    @property
    def queue(self) -> list[Track]:
        return list(self._queue)

    @property
    def index(self) -> int:
        return self._index

    @property
    def current_track(self) -> Optional[Track]:
        return self._queue[self._index] if 0 <= self._index < len(self._queue) else None

    @property
    def up_next(self) -> list[Track]:
        return self._queue[self._index + 1:]

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def position(self) -> float:
        return self._deck.player.position() / 1000 if self._deck.track else 0.0

    @property
    def duration(self) -> float:
        return self._deck.player.duration() / 1000 if self._deck.track else 0.0

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @property
    def repeat(self) -> str:
        return self._repeat

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    # ------------------------------------------------------------ Player protocol
    def set_queue(self, tracks: list, start_index: int = 0, autoplay: bool = False) -> None:
        """Replace the queue. Missing / unsupported / 0-byte files are skipped."""
        all_tracks = [as_track(t, i) for i, t in enumerate(tracks or [])]
        good = [t for t in all_tracks if is_playable(t)]
        if len(good) < len(all_tracks):
            self.error_occurred.emit(f"Skipped {len(all_tracks) - len(good)} missing file(s)")
        fade = autoplay and self._state is PlaybackState.PLAYING   # new mood while playing
        self._original = list(good)
        if not good:
            self.crossfader.cancel()
            self._pending_seek = None
            for deck in self._decks:
                self._halt(deck)
                deck.player.setSource(QUrl())
                deck.track = None
            self._queue = []
            self._index = -1
            self.queue_changed.emit([])
            self.track_changed.emit(None)
            self.duration_changed.emit(0.0)
            self.position_changed.emit(0.0)
            self._set_state(PlaybackState.STOPPED)
            return
        idx = max(0, min(start_index, len(good) - 1))
        if self._shuffle and len(good) > 1:
            rest = good[:idx] + good[idx + 1:]
            random.shuffle(rest)
            self._queue = [good[idx]] + rest
            idx = 0
        else:
            self._queue = good
        self.queue_changed.emit(self.queue)
        self._errors_in_a_row = 0
        self._go_to(idx, fade=fade, play=autoplay)

    def remove_track(self, track_id: int) -> bool:
        """Remove every occurrence without restarting an unrelated current song."""
        current = self.current_track
        old_queue = self._queue
        remaining = [t for t in old_queue if t.id != track_id]
        self._original = [t for t in self._original if t.id != track_id]
        affected = [d for d in self._decks if d.track is not None and d.track.id == track_id]
        if len(remaining) == len(old_queue) and not affected:
            return False
        removing_current = current is not None and current.id == track_id
        was_playing = self._state is PlaybackState.PLAYING
        if removing_current:
            # Stop before clearing sources so Qt callbacks cannot auto-advance.
            self._set_state(PlaybackState.STOPPED)
            self.crossfader.finish()
            self._pending_seek = None
        elif affected and self.crossfader.is_active():
            self.crossfader.finish()
        for deck in affected:
            self._halt(deck)
            deck.track = None
            deck.player.setSource(QUrl())
        if removing_current:
            if not remaining:
                self.set_queue([])
                return True
            next_index = sum(t.id != track_id for t in old_queue[:self._index])
            self._queue = remaining
            self._errors_in_a_row = 0
            # At the end, select the first remaining song, but respect repeat off.
            advance = next_index < len(remaining) or self._repeat == "all"
            self._go_to(next_index % len(remaining), fade=False,
                        play=was_playing and advance)
        else:
            self._queue = remaining
            self._index = next((i for i, t in enumerate(remaining) if t is current), -1)
        self.queue_changed.emit(self.queue)
        return True

    def play(self) -> None:
        if not self._queue or self.current_track is None:
            self.error_occurred.emit("The queue is empty")
            return
        if self._state is PlaybackState.PLAYING:
            return
        if self._deck.track is self.current_track:      # paused or stopped on this song
            self._deck.output.setVolume(self._gain())
            self._deck.player.play()
            self._set_state(PlaybackState.PLAYING)
        else:
            self._go_to(self._index, fade=False, play=True)

    def pause(self) -> None:
        if self._state is not PlaybackState.PLAYING:
            return
        self.crossfader.finish()
        self._deck.player.pause()
        self._set_state(PlaybackState.PAUSED)

    def toggle(self) -> None:
        self.pause() if self._state is PlaybackState.PLAYING else self.play()

    def stop(self) -> None:
        self._pending_seek = None
        self.crossfader.cancel()
        self.crossfade_progress.emit(0.0)
        for deck in self._decks:
            self._halt(deck, rewind=deck is self._deck)
        self._deck.output.setVolume(self._gain())
        self.position_changed.emit(0.0)
        self._set_state(PlaybackState.STOPPED)

    def next(self) -> None:
        """Next song with a crossfade (wraps to the first song at the end)."""
        if self._queue:
            self._go_to((self._index + 1) % len(self._queue), fade=True, play=True)

    def previous(self) -> None:
        """Previous song. After 3 s of playing it restarts the current song instead."""
        if not self._queue:
            return
        if self.position > 3.0:
            self.seek(0.0)
        else:
            self._go_to((self._index - 1) % len(self._queue), fade=True, play=True)

    def seek(self, seconds: float) -> None:
        if self._deck.track is None or seconds is None:
            return
        try:
            sec = float(seconds)
        except (TypeError, ValueError):
            return
        if not math.isfinite(sec):
            return
        self.crossfader.finish()
        ms = max(0, int(sec * 1000))
        duration = self._deck.player.duration()
        if duration > 0:
            ms = min(ms, max(0, duration - 50))
        status = self._deck.player.mediaStatus()
        if status in (QMediaPlayer.MediaStatus.LoadingMedia, QMediaPlayer.MediaStatus.LoadedMedia):
            self._pending_seek = ms          # still opening the file: seek once it is ready
        else:
            self._deck.player.setPosition(ms)
        self.position_changed.emit(ms / 1000)

    def set_volume(self, percent: int) -> None:
        self._volume = max(0, min(100, int(percent)))
        self._apply_volume()
        self.volume_changed.emit(self._volume)

    def change_volume(self, delta: int = VOLUME_STEP_PERCENT) -> None:
        self.set_volume(self._volume + delta)

    def toggle_mute(self) -> None:
        self._muted = not self._muted
        self._apply_volume()
        self.muted_changed.emit(self._muted)

    # ------------------------------------------------------------ extras
    def play_index(self, index: int) -> None:
        """Play queue[index] now (double-click in the Up Next list)."""
        if 0 <= index < len(self._queue):
            self._go_to(index, fade=True, play=True)

    def set_shuffle(self, enabled: bool) -> None:
        """Shuffle the songs after the current one (off = back to the original order)."""
        enabled = bool(enabled)
        if enabled == self._shuffle:
            return
        self._shuffle = enabled
        if not self._queue:
            self._index = -1
            self.shuffle_changed.emit(enabled)
            return
        current = self.current_track
        if enabled:
            self._original = list(self._queue)
            rest = self._queue[self._index + 1:]
            random.shuffle(rest)
            self._queue = self._queue[:self._index + 1] + rest
        else:
            added = [t for t in self._queue if all(t is not o for o in self._original)]
            self._queue = self._original + added
            self._index = next((i for i, t in enumerate(self._queue) if t is current), 0)
        self.queue_changed.emit(self.queue)
        self.shuffle_changed.emit(enabled)

    def cycle_repeat(self) -> str:
        """Repeat button: off -> all -> one -> off."""
        self._repeat = {"off": "all", "all": "one", "one": "off"}[self._repeat]
        self.repeat_changed.emit(self._repeat)
        return self._repeat

    def set_crossfade_seconds(self, seconds: float) -> float:
        """0 turns the crossfade off. Output: the applied value."""
        return self.crossfader.set_duration(seconds)

    def handle_gesture(self, event) -> None:
        """Handle Member 2's gesture control events."""

        if event is None:
            return

        action = event.action if isinstance(event, GestureEvent) else event

        try:
            action = GestureAction(action) if isinstance(action, str) else action
        except (ValueError, TypeError):
            return

        if action is GestureAction.PLAY:
            self.play()

        elif action is GestureAction.PAUSE:
            self.pause()

        elif action is GestureAction.STOP:
            self.stop()

        elif action is GestureAction.NEXT:
            self.next()

        elif action is GestureAction.PREVIOUS:
            if self.queue:
                self.play_index((self.index - 1) % len(self.queue))

        elif action is GestureAction.VOLUME_UP:
            self.change_volume(VOLUME_STEP_PERCENT)

        elif action is GestureAction.VOLUME_DOWN:
            self.change_volume(-VOLUME_STEP_PERCENT)

        # Legacy actions for backward compatibility.
        elif action is GestureAction.PLAY_PAUSE:
            self.toggle()

        elif action is GestureAction.MUTE:
            self.toggle_mute()


    def shutdown(self) -> None:
        """Call when the app closes: silence both decks and release the files."""
        self._pending_seek = None
        self.crossfader.cancel()
        for deck in self._decks:
            self._halt(deck)
            deck.player.setSource(QUrl())
            deck.track = None
        self._set_state(PlaybackState.STOPPED)
        if self._publish:
            for sig, slot in ((event_bus.track_selected, self._on_track_selected),
                              (event_bus.gesture_triggered, self.handle_gesture)):
                try:
                    sig.disconnect(slot)
                except RuntimeError:
                    pass

    # ------------------------------------------------------------ private
    def _gain(self) -> float:
        # squared curve: the slider feels natural (hearing is logarithmic)
        return 0.0 if self._muted else (self._volume / 100) ** 2

    def _apply_volume(self) -> None:
        if self.crossfader.is_active():
            self.crossfader.set_volume(self._gain())
        else:
            self._deck.output.setVolume(self._gain())

    def _set_state(self, state: PlaybackState) -> None:
        if state is not self._state:
            self._state = state
            self.state_changed.emit(state)
            if self._publish:
                event_bus.playback_state_changed.emit(state)

    @staticmethod
    def _halt(deck: _Deck, rewind: bool = False) -> None:
        """Silence a deck with as few QMediaPlayer calls as possible.

        Qt 6.8's FFmpeg backend can freeze when stop() / pause() reach a player right
        after a seek, so: no stop() at all, pause() only if it is really playing, and
        rewind to 0:00 only when asked (the current deck on Stop)."""
        if deck.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            deck.player.pause()
        if rewind and deck.player.position() > 0:
            deck.player.setPosition(0)

    def _go_to(self, index: int, fade: bool, play: bool, fade_ms: Optional[int] = None) -> None:
        """Load queue[index] on the free deck and switch to it (crossfading if asked)."""
        self.crossfader.finish()
        if not (0 <= index < len(self._queue)):
            self.stop()
            return
        self._index = index
        self._failing = False
        track = self.current_track
        if not is_playable(track):
            self._fail(f"File not found: {getattr(track, 'file_path', '')}")
            return
        old = self._deck
        new = self._decks[1] if old is self._decks[0] else self._decks[0]
        new.track = track
        self._pending_seek = None
        new.player.setSource(QUrl.fromLocalFile(str(file_of(track).resolve())))
        self._deck = new

        if fade and play and self._state is PlaybackState.PLAYING and self.crossfader.is_enabled():
            new.output.setVolume(0.0)
            new.player.play()
            self.crossfader.start(old.output, new.output, self._gain(), fade_ms,
                                  on_finished=lambda: self._halt(old))
        else:
            self._halt(old)
            new.output.setVolume(self._gain())
            if play:
                new.player.play()
        self._set_state(PlaybackState.PLAYING if play else PlaybackState.STOPPED)
        self.track_changed.emit(track)
        self.position_changed.emit(0.0)
        if self._publish:
            self._announcing = True
            event_bus.track_selected.emit(track)
            self._announcing = False

    def _auto_next_index(self) -> Optional[int]:
        """Which song plays by itself after this one (None = stop)."""
        if self._index + 1 < len(self._queue):
            return self._index + 1
        return 0 if self._repeat == "all" else None

    def _fail(self, message: str) -> None:
        """A song cannot be played: report it and skip to the next one."""
        if self._failing:
            return
        self._failing = True
        self.error_occurred.emit(message)
        self._errors_in_a_row += 1
        if self._state is PlaybackState.PLAYING and self._errors_in_a_row < len(self._queue):
            failed = self.current_track
            QTimer.singleShot(0, lambda: (
                self._state is PlaybackState.PLAYING and self._failing
                and self.current_track is failed and bool(self._queue)
                and self._go_to((self._index + 1) % len(self._queue), fade=False, play=True)))
        else:
            self.stop()

    def _on_track_selected(self, track: Track) -> None:
        """Another page picked a track: play it (insert it after the current song if new)."""
        if self._announcing or track is None:
            return
        if not is_playable(track):
            self.error_occurred.emit(f"File not found: {getattr(track, 'file_path', '')}")
            return
        if self.current_track is not None and track.id == self.current_track.id:
            self.play()
            return
        ids = [t.id for t in self._queue]
        if track.id in ids:
            index = ids.index(track.id)
        else:
            index = self._index + 1
            self._queue.insert(index, track)
            self.queue_changed.emit(self.queue)
        self._go_to(index, fade=True, play=True)

    # ------------------------------------------------------------ Qt callbacks
    def _on_position(self, deck: _Deck, ms: int) -> None:
        if deck is not self._deck:
            return
        self.position_changed.emit(ms / 1000)
        # start the crossfade automatically a few seconds before the song ends
        duration = deck.player.duration()
        if duration <= 0:
            return
        fade_ms = min(self.crossfader.duration_ms, duration // 3)
        nxt = self._auto_next_index()
        if (self._state is PlaybackState.PLAYING and not self.crossfader.is_active()
                and nxt is not None and self._repeat != "one"
                and fade_ms >= 300 and duration - ms <= fade_ms):
            self._go_to(nxt, fade=True, play=True, fade_ms=max(300, duration - ms))

    def _on_status(self, deck: _Deck, status) -> None:
        if deck is not self._deck:
            return
        if status == QMediaPlayer.MediaStatus.InvalidMedia:
            if self._state is PlaybackState.PLAYING:
                self._fail("Invalid or corrupt audio file")
            return
        if status == QMediaPlayer.MediaStatus.BufferedMedia and self._pending_seek is not None:
            ms, self._pending_seek = self._pending_seek, None
            track = deck.track
            QTimer.singleShot(0, lambda: deck is self._deck and deck.track is track
                              and track is not None and deck.player.setPosition(ms))
        if status != QMediaPlayer.MediaStatus.EndOfMedia:
            return
        if self._state is not PlaybackState.PLAYING:
            return
        nxt = self._auto_next_index()
        if self._repeat == "one":                        # play the same song again
            self._pending_seek = None
            deck.player.setPosition(0)
            deck.player.play()
        elif nxt is not None:                            # song ended without crossfade
            self._go_to(nxt, fade=False, play=True)
        else:                                            # end of the queue
            self.stop()

    def _on_qt_state(self, deck: _Deck, qt_state) -> None:
        if deck is self._deck and qt_state == QMediaPlayer.PlaybackState.PlayingState:
            self._errors_in_a_row = 0

    def _on_buffer(self, deck: _Deck, buffer) -> None:
        if deck is not self._deck or not buffer.isValid() or buffer.byteCount() < 4:
            return
        rate = buffer.format().sampleRate()
        if rate <= 0:
            return
        samples = np.frombuffer(bytes(buffer.constData()), dtype=np.float32)
        self.audio_buffer.emit(samples, rate)


# --------------------------------------------------------------------------- #
# Sample tracks for running the pages standalone (no database needed)
# --------------------------------------------------------------------------- #
def _demo_song(path: Path, bpm: float, root: float, seconds: int = 24) -> None:
    """Write a small synthetic song (kick, hi-hat, bass, chords) so the
    visualizer has real-looking music to show when music/ is empty."""
    import wave

    rate = 44100
    t = np.arange(rate * seconds) / rate
    beat = 60.0 / bpm
    phase = (t % beat) / beat                                   # 0..1 inside each beat
    bar = (t // (beat * 4)).astype(int) % 4                     # 4-bar chord loop
    chord_steps = np.array([0, 5, 7, 3])[bar]                   # I - IV - V - iii
    base = root * 2 ** (chord_steps / 12)
    kick = np.sin(2 * np.pi * 55 * t * (1 + 2 * np.exp(-phase * 30))) * np.exp(-phase * 9)
    hat = np.random.default_rng(int(root)).uniform(-1, 1, t.size) * np.exp(-((phase * 2) % 1) * 40)
    bass = np.sign(np.sin(2 * np.pi * base / 2 * t)) * 0.5 * np.exp(-phase * 3)
    chords = sum(np.sin(2 * np.pi * base * 2 ** (n / 12) * t) for n in (0, 4, 7, 12)) / 4
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / (beat * 16))     # slow loud/quiet waves
    mix = 0.45 * kick + 0.12 * hat + 0.25 * bass + 0.35 * chords * swell
    mix *= np.minimum(1, np.minimum(t, seconds - t) * 2)       # fade in / out
    data = (mix / np.abs(mix).max() * 0.8 * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def sample_tracks() -> list[Track]:
    """The 12 mock tracks from shared/mocks.py, pointed at real audio files.

    Uses the files in music/ if there are any; otherwise generates small demo
    songs (at each track's BPM) so the pages have something to play.
    """
    import tempfile

    from config import MUSIC_DIR
    from shared.mocks import build_sample_tracks

    tracks = build_sample_tracks()
    files = sorted(p for p in MUSIC_DIR.rglob("*") if p.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS) \
        if MUSIC_DIR.is_dir() else []
    if not files:
        folder = Path(tempfile.gettempdir()) / "moodify_demo_songs"
        folder.mkdir(exist_ok=True)
        for i, track in enumerate(tracks):
            path = folder / f"demo_{i + 1:02d}.wav"
            if not path.exists():
                bpm = track.features.bpm if track.features else 100
                _demo_song(path, bpm, root=196 * 2 ** ((i * 5 % 12) / 12))
            files.append(path)
    for i, track in enumerate(tracks):
        track.file_path = str(files[i % len(files)])
    return tracks