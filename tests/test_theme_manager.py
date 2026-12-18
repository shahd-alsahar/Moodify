# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Test the dynamic theme manager and palettes.
# ========================================

"""Theme palettes, stylesheet overlay and mood-driven switching. Run: pytest"""
import pytest

from core.theme_manager import THEMES, ThemeManager, build_qss, rgba
from shared.event_bus import event_bus
from shared.models import MoodReading, MoodState


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.fixture
def manager():
    tm = ThemeManager(app=None, auto_switch=True, initial_mood=MoodState.CALM, persist=False)
    yield tm
    tm.shutdown()


def reading(mood, confidence=0.9):
    return MoodReading(mood=mood, confidence=confidence)


def test_every_mood_has_a_readable_palette():
    assert set(THEMES) == set(MoodState)
    for palette in THEMES.values():
        assert contrast(palette.ink, palette.bg) >= 7
        assert contrast(palette.muted, palette.bg) >= 4.5
        assert contrast(palette.on_accent, palette.accent) >= 4.5
        assert contrast(palette.accent, palette.bg) >= 4.5


def test_qss_is_complete_for_every_theme():
    for palette in THEMES.values():
        css = build_qss(palette)
        assert "@" not in css                      # every placeholder was replaced
        assert css.count("{") == css.count("}")
        assert palette.accent in css and palette.name in css


def test_rgba_helper():
    assert rgba("#264227", 38) == "rgba(38, 66, 39, 38)"


def test_manual_switch_emits_on_bus(manager):
    seen = []
    event_bus.theme_changed.connect(seen.append)
    try:
        assert manager.set_mood(MoodState.SAD) is True
        assert manager.mood is MoodState.SAD and seen[-1] is MoodState.SAD
        assert manager.set_mood("sad") is False          # already active: nothing happens
        assert manager.set_mood("happy") is True and manager.mood is MoodState.HAPPY
        assert THEMES[MoodState.HAPPY].name in manager.stylesheet
    finally:
        event_bus.theme_changed.disconnect(seen.append)


def test_auto_switch_needs_stable_confident_readings(manager):
    manager._on_mood_detected(reading(MoodState.HAPPY))
    assert manager.mood is MoodState.CALM                # one reading is not enough
    manager._on_mood_detected(reading(MoodState.SAD))    # a different mood restarts the count
    manager._on_mood_detected(reading(MoodState.HAPPY))
    assert manager.mood is MoodState.CALM
    manager._on_mood_detected(reading(MoodState.HAPPY))
    assert manager.mood is MoodState.HAPPY


def test_unsure_readings_are_ignored(manager):
    for _ in range(5):
        manager._on_mood_detected(reading(MoodState.ENERGETIC, confidence=0.3))
    assert manager.mood is MoodState.CALM


def test_current_mood_resets_doubt(manager):
    manager._on_mood_detected(reading(MoodState.SAD))
    manager._on_mood_detected(reading(MoodState.CALM))   # back to the shown mood
    manager._on_mood_detected(reading(MoodState.SAD))
    assert manager.mood is MoodState.CALM


def test_auto_switch_off_ignores_camera(manager):
    manager.auto_switch = False
    for _ in range(4):
        manager._on_mood_detected(reading(MoodState.SAD))
    assert manager.mood is MoodState.CALM


def test_bus_connection(manager):
    event_bus.mood_detected.emit(reading(MoodState.SAD))
    event_bus.mood_detected.emit(reading(MoodState.SAD))
    assert manager.mood is MoodState.SAD


def test_persistence(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "SETTINGS_PATH", tmp_path / "settings.json")
    first = ThemeManager(app=None, publish_to_bus=False)
    first.set_mood(MoodState.ENERGETIC)
    first.auto_switch = False
    second = ThemeManager(app=None, publish_to_bus=False)
    assert second.mood is MoodState.ENERGETIC and second.auto_switch is False
