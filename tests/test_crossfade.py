# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Test smooth track transitions.
# ========================================

"""Run:  python -m pytest tests/test_crossfade.py -v   (no music or speakers needed)"""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtMultimedia import QAudioOutput  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.crossfade import Crossfader, crossfade_gains  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(condition, timeout_ms=3000):
    end = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < end and not condition():
        app.processEvents()
        time.sleep(0.005)
    return condition()


def test_default_is_four_seconds():
    assert Crossfader().duration_ms == 4000


def test_gains_start_and_end():
    assert crossfade_gains(0) == (1.0, 0.0)
    old, new = crossfade_gains(1)
    assert abs(old) < 1e-9 and abs(new - 1) < 1e-9


def test_equal_power_keeps_loudness():
    for i in range(11):
        old, new = crossfade_gains(i / 10)
        assert abs(old ** 2 + new ** 2 - 1) < 1e-9


def test_duration_is_clamped():
    cf = Crossfader()
    assert cf.set_duration(100) == 12
    assert cf.set_duration(-1) == 0 and not cf.is_enabled()


def test_fade_reaches_the_end_on_time():
    old, new = QAudioOutput(), QAudioOutput()
    cf = Crossfader(0.3)
    done = []
    start = time.monotonic()
    cf.start(old, new, volume=0.8, on_finished=lambda: done.append(time.monotonic()))
    assert new.volume() < 0.01
    assert wait_until(lambda: done)
    assert done[0] - start >= 0.28
    assert old.volume() < 0.01 and abs(new.volume() - 0.8) < 0.01


def test_finish_and_cancel():
    old, new = QAudioOutput(), QAudioOutput()
    cf = Crossfader(5)
    done = []
    cf.start(old, new, 1.0, on_finished=lambda: done.append(1))
    cf.finish()
    assert done == [1] and abs(new.volume() - 1) < 0.01
    cf.start(old, new, 1.0, on_finished=lambda: done.append(2))
    cf.cancel()
    assert not cf.is_active() and done == [1]


def test_crossfade_invalid_inputs_and_mid_fade_volume():
    import math
    old, new = QAudioOutput(), QAudioOutput()
    cf = Crossfader(float("nan"))
    assert cf.duration_ms == 0
    assert cf.set_duration(float("inf")) == 12.0
    assert cf.set_duration(-5) == 0.0

    # None outputs must still invoke callback and never crash
    called = []
    cf.start(None, new, 0.5, on_finished=lambda: called.append("ok"))
    assert called == ["ok"] and not cf.is_active()

    # Rapid restarts + instant mute mid-fade
    cf.set_duration(1.0)
    finished = []
    for i in range(6):
        cf.start(old, new, 0.8, length_ms=300, on_finished=lambda idx=i: finished.append(idx))
    assert finished == [0, 1, 2, 3, 4]
    cf.set_volume(0.0)
    assert old.volume() == 0.0 and new.volume() == 0.0
    cf.set_volume(float("nan"))
    assert old.volume() == 0.0 and new.volume() == 0.0
    cf.finish()
    assert finished == [0, 1, 2, 3, 4, 5]
