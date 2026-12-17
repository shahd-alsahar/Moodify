# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Test audio visualization.
# ========================================

"""Run:  python -m pytest tests/test_visualizer.py -v"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.audio_player import AudioPlayer  # noqa: E402
from shared.mocks import MockAudioAnalyzer, MockTrackRepository, build_sample_tracks  # noqa: E402
from shared.models import PlaybackState, Track  # noqa: E402
from ui.now_playing_page import NowPlayingPage, VinylWidget  # noqa: E402
from ui.visualizer_page import LiveBars, VisualizerPage, envelope, spectrum_bands  # noqa: E402

app = QApplication.instance() or QApplication([])


def tone(frequency, rate=44100, n=4096):
    return np.sin(2 * np.pi * frequency * np.arange(n) / rate).astype(np.float32)


def test_spectrum_finds_the_right_band():
    edges = np.geomspace(20, 16000, 13)
    loudest = spectrum_bands(tone(1000), 44100, bands=12).argmax()
    assert edges[loudest] <= 1000 < edges[loudest + 1]


def test_silence_gives_empty_bars():
    silence = np.zeros(4096, np.float32)
    assert spectrum_bands(silence, 44100).max() == 0
    assert envelope(silence, 20).max() == 0


def test_waveform_envelope_follows_loudness():
    samples = np.concatenate([tone(440)[:2048] * 0.1, tone(440)[:2048] * 0.5])
    bars = envelope(samples, 2)
    assert bars[1] > bars[0] * 3


def test_live_bars_rise_and_fall():
    bars = LiveBars("spectrum", 12)
    bars.feed(tone(1000), 44100)
    for _ in range(10):
        bars._animate()
    assert bars.shown.max() > 0.5
    bars.last_feed = 0                         # no audio any more (paused)
    for _ in range(60):
        bars._animate()
    assert bars.shown.max() < 0.05


def test_visualizer_page_shows_track_and_reanalyzes():
    tracks = build_sample_tracks()
    player = AudioPlayer(publish_to_bus=False)
    page = VisualizerPage(player, MockAudioAnalyzer())
    player.track_changed.emit(tracks[0])
    assert page.song.text() == f"{tracks[0].title} — {tracks[0].artist}"
    assert page.tiles["Tempo"].text().endswith("BPM")
    player.crossfade_progress.emit(0.5)
    assert page.curve.marker.isVisible()
    player.audio_buffer.emit(tone(440), 44100)
    assert page.spectrum.target.max() > 0.5


def test_now_playing_page_shows_track_and_queue(tmp_path):
    tracks = build_sample_tracks()[:4]
    for i, t in enumerate(tracks):
        t.file_path = str(tmp_path / f"{i}.wav")
        (tmp_path / f"{i}.wav").write_bytes(b"0" * 64)      # non-empty placeholder (not played)
    player = AudioPlayer(publish_to_bus=False)
    page = NowPlayingPage(player, MockTrackRepository(tracks))
    player.set_queue(tracks)
    assert page.title.text() == tracks[0].title
    assert "BPM" in page.tiles["Tempo"].text()
    assert page.rows.count() == 4                        # current song + next 3 (design)
    player.set_shuffle(True)
    assert page.shuffle_btn.isChecked()
    player.cycle_repeat()
    assert page.repeat_btn.isChecked()
    player.shutdown()


def test_vinyl_spins_only_while_playing():
    vinyl = VinylWidget()
    vinyl.playing = True
    for _ in range(60):
        vinyl._animate()
    assert vinyl.angle > 0
    vinyl.playing = False
    for _ in range(300):
        vinyl._animate()
    stopped = vinyl.angle
    vinyl._animate()
    assert abs(vinyl.angle - stopped) < 0.01


def _make_wav(path, seconds=2.0):
    import wave
    rate = 44100
    t = np.arange(int(rate * seconds)) / rate
    data = (0.35 * np.sin(2 * np.pi * 440 * t) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return str(path)


def test_live_bars_invalid_inputs_and_mode_switch():
    bars = LiveBars("waveform", 20, bar_px=8)
    bars.feed(np.array([], dtype=np.float32), 44100)
    bars.feed(np.array([np.nan, np.inf, -np.inf, 0.2], dtype=np.float32), 44100)
    bars.feed(tone(440), 0)
    for mode in ("spectrum", "waveform", "spectrum", "waveform"):
        bars.set_mode(mode)
        bars._animate()
    assert np.isfinite(bars.shown).all()


def test_empty_queue_long_unicode_no_features_and_corrupt_art(tmp_path):
    wav = _make_wav(tmp_path / "ok.wav")
    bad_art = tmp_path / "broken.png"
    bad_art.write_bytes(b"not a png")

    class BrokenAnalyzer:
        def analyze(self, _path):
            raise RuntimeError("boom")

    player = AudioPlayer(publish_to_bus=False)
    np_page = NowPlayingPage(player, MockTrackRepository())
    vz_page = VisualizerPage(player, BrokenAnalyzer())

    # Empty queue safety
    np_page.play_btn.click()
    np_page.next_btn.click()
    np_page.prev_btn.click()
    np_page.shuffle_btn.click()
    np_page.repeat_btn.click()
    vz_page.reanalyze()
    assert np_page.title.text() == "No Track Loaded"
    assert vz_page.song.text() == "No Track Loaded"

    # Long unicode title, no features, no mood, corrupt album art
    long_title = "Very Long Café Nocturne ♪ " * 5
    long_artist = "Ensemble Extraordinaire & Friends " * 3
    tr = Track(id=77, title=long_title, artist=long_artist, file_path=wav,
               album="", duration_sec=120, mood=None, features=None,
               album_art_path=str(bad_art))
    player.set_queue([tr])
    np_page.resize(1280, 959)
    vz_page.resize(1280, 959)
    np_page.show()
    vz_page.show()
    app.processEvents()
    assert np_page.title.text() == long_title
    assert np_page.title.width() <= 520
    assert np_page.tiles["Tempo"].text() == "—"
    vz_page.reanalyze()                                   # BrokenAnalyzer error caught cleanly
    assert vz_page.tiles["Tempo"].text() == "—"
    np_page.close()
    vz_page.close()
    player.shutdown()


def test_rapid_moods_seek_drag_and_resize_no_overlap(tmp_path):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QFrame
    from shared.event_bus import event_bus
    from shared.models import MoodReading, MoodState

    wav = _make_wav(tmp_path / "song.wav")
    tracks = [Track(id=i + 1, title=f"Track {i}", artist="Artist", file_path=wav,
                    duration_sec=120, mood=MoodState.CALM) for i in range(4)]
    player = AudioPlayer(tracks, publish_to_bus=False)
    np_page = NowPlayingPage(player, MockTrackRepository(tracks))
    vz_page = VisualizerPage(player, MockAudioAnalyzer())

    # Rapid mood changes from event bus
    for m in list(MoodState) * 5:
        event_bus.mood_detected.emit(MoodReading(mood=m, confidence=0.9))
    assert np_page.mood_chip.text() == MoodState.SAD.value

    # SeekBar click, drag, release, and right-click ignore
    np_page.seek.setRange(0, 2000)
    for x, typ in ((20.0, QMouseEvent.Type.MouseButtonPress),
                   (100.0, QMouseEvent.Type.MouseMove),
                   (120.0, QMouseEvent.Type.MouseButtonRelease)):
        pt = QPointF(x, 4.0)
        ev = QMouseEvent(typ, pt, pt, pt, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        np_page.seek.event(ev)
    pt = QPointF(50.0, 4.0)
    right = QMouseEvent(QMouseEvent.Type.MouseButtonPress, pt, pt, pt,
                        Qt.RightButton, Qt.RightButton, Qt.NoModifier)
    np_page.seek.event(right)

    # Keyboard shortcuts registered on NowPlayingPage
    from PySide6.QtGui import QShortcut
    for sc in np_page.findChildren(QShortcut):
        sc.activated.emit()
    assert 0 <= player.volume <= 100

    # Resize across min -> Figma -> fullscreen: verify cards have positive size and zero overlap
    for w, h in ((780, 560), (1280, 959), (1920, 1080)):
        np_page.resize(w, h)
        vz_page.resize(w, h)
        app.processEvents()
        for page in (np_page, vz_page):
            body = page.findChild(type(page).__bases__[0], "PageBody")
            cards = [c for c in body.findChildren(QFrame, options=Qt.FindDirectChildrenOnly)
                     if c.isVisible()]
            for a, b in zip(cards, cards[1:]):
                assert not a.geometry().intersects(b.geometry())
                assert a.width() > 0 and a.height() > 0

    # Closing while playing & crossfading stops timers and disconnects mood_detected cleanly
    player.crossfader.set_duration(0.8)
    player.play()
    player.next()
    np_page.close()
    vz_page.close()
    assert not np_page.vinyl._timer.isActive()
    assert not np_page.bars._timer.isActive()
    assert not vz_page.waveform._timer.isActive()
    event_bus.mood_detected.emit(MoodReading(mood=MoodState.HAPPY, confidence=0.8))
    player.shutdown()


def test_monkey_250_random_actions(tmp_path):
    import random
    from PySide6.QtWidgets import QPushButton
    from shared.event_bus import event_bus
    from shared.models import GestureEvent, GestureType, MoodReading, MoodState

    rng = random.Random(42)
    wav = _make_wav(tmp_path / "m.wav", seconds=2.0)
    corrupt = tmp_path / "bad.mp3"
    corrupt.write_bytes(b"bad" * 40)
    good = [Track(id=i + 1, title=f"Monkey Song {i}", artist="Band", file_path=wav,
                  duration_sec=90, mood=MoodState.CALM, features=build_sample_tracks()[0].features)
            for i in range(4)]
    bad = Track(id=99, title="Bad", artist="X", file_path=str(corrupt))

    player = AudioPlayer(good, crossfade_seconds=0.4, publish_to_bus=True)
    np_page = NowPlayingPage(player, MockTrackRepository(good))
    vz_page = VisualizerPage(player, MockAudioAnalyzer())
    seg_btns = [b for b in np_page.findChildren(QPushButton) if b.property("segment")]
    np_page.show()
    vz_page.show()

    for _ in range(250):
        choice = rng.randrange(14)
        if choice == 0:
            np_page.play_btn.click()
        elif choice == 1:
            np_page.next_btn.click()
        elif choice == 2:
            np_page.prev_btn.click()
        elif choice == 3:
            np_page.shuffle_btn.click()
        elif choice == 4:
            np_page.repeat_btn.click()
        elif choice == 5 and seg_btns:
            rng.choice(seg_btns).click()
        elif choice == 6:
            vz_page.reanalyze()
        elif choice == 7:
            player.seek(rng.uniform(-1.0, 5.0))
        elif choice == 8:
            player.change_volume(rng.choice((-20, 10, 25)))
        elif choice == 9:
            player.toggle_mute()
        elif choice == 10:
            event_bus.mood_detected.emit(MoodReading(mood=rng.choice(list(MoodState)), confidence=0.8))
        elif choice == 11:
            event_bus.gesture_triggered.emit(GestureEvent.from_gesture(rng.choice(list(GestureType))))
        elif choice == 12:
            q = rng.choice([[], good[:1], good, [bad, good[0]]])
            player.set_queue(q, autoplay=rng.choice((True, False)))
        elif choice == 13:
            w, h = rng.choice(((780, 560), (1024, 720), (1280, 959), (1600, 900)))
            np_page.resize(w, h)
            vz_page.resize(w, h)
        app.processEvents()

    assert player.state in (PlaybackState.PLAYING, PlaybackState.PAUSED, PlaybackState.STOPPED)
    assert 0 <= player.volume <= 100
    np_page.close()
    vz_page.close()
    player.shutdown()
