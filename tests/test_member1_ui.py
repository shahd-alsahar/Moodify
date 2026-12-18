# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Test the shell, Home, Themes and Settings pages.
# ========================================

"""Shell and page smoke tests (offscreen). Run: pytest"""
import pytest

import config
from core.theme_manager import THEMES, ThemeManager
from shared.event_bus import event_bus
from shared.mocks import MockTrackRepository
from shared.models import MoodReading, MoodState
from ui.home_page import HomePage
from ui.main_window import PAGES, MainWindow, PlaceholderPage, build_page
from ui.settings_page import SettingsPage
from ui.themes_page import ThemesPage


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_PATH", tmp_path / "settings.json")


@pytest.fixture
def theme():
    tm = ThemeManager(app=None, auto_switch=True, initial_mood=MoodState.CALM, persist=False)
    yield tm
    tm.shutdown()


def test_router_navigates_and_updates_title(theme):
    window = MainWindow(theme)
    window.register_standard_pages({})
    seen = []
    window.page_changed.connect(seen.append)
    assert window.navigate("library") is True
    assert window.current_key == "library" and seen == ["library"]
    assert window.stack.currentIndex() == [k for k, *_ in PAGES].index("library")
    assert window._buttons["library"].isChecked()
    assert "Music Library" in window.windowTitle()
    assert window.navigate("nope") is False
    window.close()


def test_duplicate_page_is_rejected(theme):
    window = MainWindow(theme)
    window.register_page("a", "A", PlaceholderPage("A"))
    with pytest.raises(ValueError):
        window.register_page("a", "A", PlaceholderPage("A"))
    window.close()


def test_tuner_click_picks_nearest_station(theme):
    window = MainWindow(theme)
    window.register_standard_pages({})
    window.resize(1200, 800)
    window.show()
    tuner = window.tuner
    last = tuner._x_of(len(PAGES) - 1)
    assert tuner._nearest(tuner._x_of(0)) == 0
    assert tuner._nearest(last) == len(PAGES) - 1
    tuner.station_picked.emit(5)
    assert window.current_key == PAGES[5][0]
    window.close()


def test_status_pill_follows_mood_readings(theme):
    window = MainWindow(theme)
    assert window.pill.text() == "NO SIGNAL"
    event_bus.mood_detected.emit(MoodReading(MoodState.CALM, 0.94, source="camera"))
    assert window.pill.text() == "CAM · CALM 94%"
    event_bus.mood_detected.emit(MoodReading(MoodState.SAD, 0.7, source="mock"))
    assert window.pill.text() == "DEMO · SAD 70%"
    window.close()


def test_broken_page_becomes_placeholder():
    def broken():
        raise ImportError("cannot import name 'MoodDetectionPage'")
    page = build_page("AI Mood Detection", broken)
    assert isinstance(page, PlaceholderPage)


def test_home_stations_and_shortcuts(theme):
    page = HomePage(MockTrackRepository())
    stations, targets = [], []
    page.station_requested.connect(stations.append)
    page.navigate_requested.connect(targets.append)
    page.stations[MoodState.HAPPY].clicked.emit()
    assert stations == [MoodState.HAPPY]
    assert page._counts[MoodState.HAPPY].text() == "3 TRACKS"
    event_bus.mood_detected.emit(MoodReading(MoodState.ENERGETIC, 0.8))
    assert page.now_mood.text() == "Energetic" and "80%" in page.now_meta.text()
    event_bus.theme_changed.emit(MoodState.SAD)
    assert page.stations[MoodState.SAD].property("selected") is True
    assert THEMES[MoodState.SAD].name in page.now_theme.text()


def test_home_without_repository():
    page = HomePage(None)
    assert page._counts[MoodState.CALM].text() == "NO TRACKS YET"


def test_themes_page_preview_pauses_auto_switch(theme):
    page = ThemesPage(theme)
    assert page.auto.isChecked()
    page.choose(MoodState.SAD)
    assert theme.mood is MoodState.SAD and theme.auto_switch is False
    assert not page.auto.isChecked() and page.auto.text() == "OFF"
    assert page.state_labels[MoodState.SAD].text() == "ACTIVE"
    theme.auto_switch = True                       # changed from another page
    assert page.auto.isChecked()


def test_settings_save_and_reset():
    page = SettingsPage()
    got = []
    page.settings_changed.connect(got.append)
    page.crossfade.setValue(7)                     # 3.5 s
    page.sampling.setValue(8)                      # 2000 ms
    page._camera_buttons[2].setChecked(True)
    page.auto_switch.setChecked(False)
    page.save()
    assert got and got[0]["crossfade_seconds"] == 3.5
    saved = config.load_settings()
    assert saved["sampling_interval_ms"] == 2000 and saved["camera_index"] == 2
    assert saved["theme_auto_switch"] is False
    page.reset()
    assert page.values()["crossfade_seconds"] == config.CROSSFADE_SECONDS
    assert config.load_settings()["crossfade_seconds"] == 3.5     # reset is not saved yet


def test_settings_handles_hand_edited_camera(tmp_path):
    config.save_settings({"camera_index": 6})
    page = SettingsPage()
    assert page.values()["camera_index"] == 6
