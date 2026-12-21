# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Test music playback and controls.
# ========================================

"""Run:  python -m pytest tests/test_player.py -v
The tests create short WAV tones, so no music files or speakers are needed."""
import os
import time
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.audio_player import AudioPlayer  # noqa: E402
from shared.event_bus import event_bus  # noqa: E402
from shared.mocks import Player  # noqa: E402
from shared.models import GestureEvent, GestureType, PlaybackState, Track  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(condition, timeout_ms=5000):
    end = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < end and not condition():
        app.processEvents()
        time.sleep(0.005)
    return condition()


def make_tone(path, frequency, seconds=3.0):
    rate = 44100
    t = np.arange(int(rate * seconds)) / rate
    data = (0.3 * np.sin(2 * np.pi * frequency * t) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return str(path)


@pytest.fixture
def tracks(tmp_path):
    return [Track(id=i + 1, title=f"Song {i + 1}", artist="Test",
                  file_path=make_tone(tmp_path / f"s{i}.wav", 330 + 110 * i))
            for i in range(4)]


@pytest.fixture
def player():
    p = AudioPlayer(crossfade_seconds=0, publish_to_bus=False)
    yield p
    p.shutdown()


def test_matches_the_team_protocol(player):
    assert isinstance(player, Player)


def test_play_pause_stop(player, tracks):
    player.set_queue(tracks)
    player.play()
    assert player.state is PlaybackState.PLAYING
    assert wait_until(lambda: player.position > 0.3)
    player.pause()
    paused_at = player.position
    wait_until(lambda: False, 300)
    assert abs(player.position - paused_at) < 0.06
    player.toggle()
    assert player.state is PlaybackState.PLAYING
    player.stop()
    assert player.state is PlaybackState.STOPPED


def test_seek_then_stop_does_not_freeze(player, tracks):
    player.set_queue(tracks, autoplay=True)
    assert wait_until(lambda: player.duration > 0)
    player.seek(2.0)
    assert wait_until(lambda: player.position >= 1.9, 1000)
    player.seek(0.5)
    player.stop()                 # Qt 6.8 used to freeze here
    assert player.state is PlaybackState.STOPPED


def test_volume_and_mute(player):
    player.set_volume(150)
    assert player.volume == 100
    player.set_volume(50)
    player.change_volume(10)
    assert player.volume == 60
    player.toggle_mute()
    assert player.muted


def test_next_previous_and_wrap(player, tracks):
    player.set_queue(tracks, autoplay=True)
    player.next()
    assert player.index == 1
    player.previous()
    assert player.index == 0
    player.previous()             # wraps to the last song
    assert player.index == 3
    assert [t.id for t in player.up_next] == []


def test_auto_next_and_end_of_queue(player, tracks):
    player.set_queue(tracks[:2], autoplay=True)
    assert wait_until(lambda: player.index == 1, 6000)
    assert wait_until(lambda: player.state is PlaybackState.STOPPED, 6000)


def test_crossfade_on_next(tracks):
    player = AudioPlayer(crossfade_seconds=0.5, publish_to_bus=False)
    player.set_queue(tracks, autoplay=True)
    wait_until(lambda: player.position > 0.2)
    player.next()
    assert player.crossfader.is_active()
    assert wait_until(lambda: not player.crossfader.is_active(), 2000)
    assert player.index == 1
    player.shutdown()


def test_automatic_crossfade_before_the_end(tracks):
    player = AudioPlayer(crossfade_seconds=0.8, publish_to_bus=False)
    player.set_queue(tracks[:2], autoplay=True)
    assert wait_until(player.crossfader.is_active, 5000)
    player.shutdown()


def test_shuffle_keeps_current_and_restores_order(player, tracks):
    player.set_queue(tracks, autoplay=True)
    player.set_shuffle(True)
    assert player.current_track is tracks[0]
    assert sorted(t.id for t in player.queue) == [1, 2, 3, 4]
    player.set_shuffle(False)
    assert player.queue == tracks


def test_repeat_one_and_all(player, tracks):
    assert player.cycle_repeat() == "all"
    player.set_queue(tracks[:1], autoplay=True)
    assert wait_until(lambda: player.duration > 0)
    player.seek(2.8)
    wait_until(lambda: False, 800)
    assert player.state is PlaybackState.PLAYING          # all: started again
    assert player.cycle_repeat() == "one"
    assert player.cycle_repeat() == "off"


def test_missing_files_are_skipped(player, tracks):
    errors = []
    player.error_occurred.connect(errors.append)
    missing = Track(id=99, title="Gone", artist="x", file_path="nope.mp3")
    player.set_queue([missing, tracks[0]])
    assert len(player.queue) == 1 and errors


def test_damaged_file_is_skipped(player, tracks, tmp_path):
    broken = tmp_path / "broken.mp3"
    broken.write_bytes(b"not audio" * 200)
    player.set_queue([Track(id=50, title="Broken", artist="x", file_path=str(broken)), tracks[1]],
                     autoplay=True)
    assert wait_until(lambda: player.current_track.id == tracks[1].id)


def test_audio_buffer_for_the_visualizer(player, tracks):
    got = []
    player.audio_buffer.connect(lambda samples, rate: got.append((samples, rate)))
    player.set_queue(tracks, autoplay=True)
    assert wait_until(lambda: len(got) > 2, 3000)
    samples, rate = got[-1]
    assert samples.dtype == np.float32 and rate == 44100
    assert np.abs(samples).max() > 0.1          # real audio, not silence


def test_event_bus_and_gestures(tracks):
    states, announced = [], []

    state_slot = states.append
    track_slot = announced.append

    event_bus.playback_state_changed.connect(state_slot)
    event_bus.track_selected.connect(track_slot)

    player = AudioPlayer(tracks)

    def send(gesture):
        event_bus.gesture_triggered.emit(
            GestureEvent.from_gesture(gesture)
        )

    try:
        player.play()

        assert states[-1] is PlaybackState.PLAYING
        assert announced[-1] is tracks[0]

        # Library track selection
        event_bus.track_selected.emit(tracks[2])
        assert player.current_track is tracks[2]

        # Point Right - Next Song
        send(GestureType.SWIPE_RIGHT)
        assert player.current_track is tracks[3]

        # Point Left - Previous Song
        send(GestureType.SWIPE_LEFT)
        assert player.current_track is tracks[2]

        # Thumbs Up - Volume +10%
        player.set_volume(50)
        send(GestureType.THUMBS_UP)
        assert player.volume == 60

        # Thumbs Down - Volume -10%
        send(GestureType.THUMBS_DOWN)
        assert player.volume == 50

        # Open Palm - Pause
        send(GestureType.OPEN_PALM)
        assert player.state is PlaybackState.PAUSED

        # Closed Fist - Play / Resume
        send(GestureType.CLOSED_FIST)
        assert player.state is PlaybackState.PLAYING

        # Victory - Stop
        send(GestureType.VICTORY)
        assert player.state is PlaybackState.STOPPED

    finally:
        player.shutdown()
        event_bus.playback_state_changed.disconnect(state_slot)
        event_bus.track_selected.disconnect(track_slot)

    # Events must be ignored after shutdown.
    prev_track = player.current_track

    event_bus.track_selected.emit(tracks[0])
    send(GestureType.SWIPE_RIGHT)
    send(GestureType.CLOSED_FIST)

    assert player.current_track is prev_track
    assert player.state is PlaybackState.STOPPED

def test_spam_transport_controls(tracks):
    player = AudioPlayer(tracks, crossfade_seconds=0.4, publish_to_bus=False)
    for i in range(30):
        player.toggle()
        if i % 3 == 0:
            player.next()
        if i % 4 == 0:
            player.previous()
        if i % 5 == 0:
            player.set_shuffle(not player.shuffle)
        if i % 6 == 0:
            player.cycle_repeat()
        app.processEvents()
    assert player.state in (PlaybackState.PLAYING, PlaybackState.PAUSED, PlaybackState.STOPPED)
    player.shutdown()


def test_seek_loading_crossfade_and_bounds(tracks):
    player = AudioPlayer(tracks, crossfade_seconds=0.6, publish_to_bus=False)
    player.set_queue(tracks, autoplay=True)
    # Seek immediately while LoadingMedia/LoadedMedia, plus invalid bounds
    player.seek(1.2)
    player.seek(-5.0)
    player.seek(float("nan"))
    player.seek(9999.0)
    assert wait_until(lambda: player.duration > 0)
    # Seek during active crossfade and right at the end
    player.next()
    assert player.crossfader.is_active()
    player.seek(1.5)
    assert not player.crossfader.is_active()
    player.seek(player.duration)
    wait_until(lambda: False, 150)
    player.stop()
    assert player.state is PlaybackState.STOPPED
    player.shutdown()


def test_crossfade_interrupted_by_mute_volume_pause_skip(tracks):
    player = AudioPlayer(tracks, crossfade_seconds=0.8, publish_to_bus=False)
    player.set_queue(tracks, autoplay=True)
    wait_until(lambda: player.position > 0.15)
    player.next()
    assert player.crossfader.is_active()
    player.toggle_mute()
    assert player.muted
    player.change_volume(-20)
    assert 0 <= player.volume <= 100
    player.pause()
    assert player.state is PlaybackState.PAUSED and not player.crossfader.is_active()
    player.play()
    player.next()
    assert player.crossfader.is_active()
    player.shutdown()


def test_edge_queues_and_bad_files(tmp_path):
    player = AudioPlayer(crossfade_seconds=0.3, publish_to_bus=False)
    # Empty queue: all actions must be safe
    player.set_queue([])
    player.play()
    player.pause()
    player.next()
    player.previous()
    player.seek(1.0)
    player.set_shuffle(True)
    player.set_shuffle(False)
    assert player.queue == [] and player.current_track is None

    # Bad files: 0-byte, unsupported .txt, missing, corrupt .mp3, plus valid 1s + unicode + long meta
    zero = tmp_path / "zero.wav"
    zero.write_bytes(b"")
    txt = tmp_path / "notes.txt"
    txt.write_text("hello", encoding="utf-8")
    corrupt = tmp_path / "corrupt.mp3"
    corrupt.write_bytes(b"BADMP3" * 100)
    short = make_tone(tmp_path / "café_short.wav", 440, seconds=1.0)

    bad_tracks = [
        Track(id=1, title="Zero", artist="A", file_path=str(zero)),
        Track(id=2, title="Txt", artist="A", file_path=str(txt)),
        Track(id=3, title="Missing", artist="A", file_path=str(tmp_path / "nope.mp3")),
        Track(id=4, title="Corrupt", artist="A", file_path=str(corrupt)),
        Track(id=5, title="Café Nocturne ♪ — Très Long", artist="José",
              file_path=short, duration_sec=7500, mood=None, features=None, album=""),
    ]
    player.set_queue(bad_tracks, autoplay=True)
    assert wait_until(lambda: player.current_track is not None and player.current_track.id == 5)
    # 1-song queue edge checks
    player.set_queue([bad_tracks[-1]], autoplay=False)
    player.next()
    player.previous()
    player.set_shuffle(True)
    assert len(player.queue) == 1
    player.shutdown()


def test_rapid_gestures_and_shutdown_mid_fade(tracks):
    player = AudioPlayer(tracks, crossfade_seconds=1.0, publish_to_bus=True)
    player.set_queue(tracks, autoplay=True)
    for g in (GestureType.POINT_UP, GestureType.THUMBS_UP, GestureType.OPEN_PALM,
              GestureType.OPEN_PALM, GestureType.VICTORY, GestureType.CLOSED_FIST):
        event_bus.gesture_triggered.emit(GestureEvent.from_gesture(g))
    player.handle_gesture(None)
    player.handle_gesture("not_a_real_action")
    player.next()
    player.shutdown()
    assert player.state is PlaybackState.STOPPED and not player.crossfader.is_active()


def test_remove_noncurrent_keeps_playback(player, tracks):
    player.set_queue(tracks, start_index=1, autoplay=True)
    changes = []
    player.track_changed.connect(changes.append)
    assert player.remove_track(tracks[0].id)
    assert player.current_track is tracks[1]
    assert player.index == 0
    assert player.state is PlaybackState.PLAYING
    assert changes == []
    assert not player.remove_track(99999)


def test_remove_shuffle_does_not_restore(player, tracks):
    player.set_queue(tracks)
    player.set_shuffle(True)
    assert player.remove_track(tracks[2].id)
    player.set_shuffle(False)
    assert player.queue == [tracks[0], tracks[1], tracks[3]]


def test_remove_current_and_last(player, tracks):
    player.set_queue(tracks[:2], autoplay=True)
    assert player.remove_track(tracks[0].id)
    assert player.current_track is tracks[1]
    assert player.state is PlaybackState.PLAYING
    assert player.remove_track(tracks[1].id)
    assert player.current_track is None
    assert player.queue == []
    assert player.state is PlaybackState.STOPPED


def test_remove_paused_does_not_autoplay(player, tracks):
    player.set_queue(tracks, autoplay=True)
    player.pause()
    assert player.remove_track(tracks[0].id)
    assert player.current_track is tracks[1]
    assert player.state is PlaybackState.STOPPED


def test_remove_fading_out_track(tracks):
    p = AudioPlayer(crossfade_seconds=1, publish_to_bus=False)
    try:
        p.set_queue(tracks, autoplay=True)
        p.next()
        assert p.crossfader.is_active()
        assert p.remove_track(tracks[0].id)
        assert not p.crossfader.is_active()
        assert p.current_track is tracks[1]
        assert p.state is PlaybackState.PLAYING
        assert all(d.track is None or d.track.id != tracks[0].id for d in p._decks)
    finally:
        p.shutdown()