# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Home page and mood stations.
# ========================================

"""Home page: what you feel right now, four mood stations and a quick dial.

Signals (main.py connects them):
    station_requested(MoodState)   a mood station was clicked -> theme + play that mood
    navigate_requested(str)        a shortcut card was clicked -> main window opens that page

Standalone run (from the repo root):  python -m ui.home_page
"""
from __future__ import annotations

import sys
from datetime import datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH
from core.theme_manager import THEMES
from shared.event_bus import event_bus
from shared.models import MoodState
from ui.widgets.retro_widgets import (
    ClickableCard, button, card, label, scroll_page, swatch,
)

STATION_BLURBS = {
    MoodState.CALM: "Slow tides, warm static and quiet mornings.",
    MoodState.HAPPY: "Sunlit brass and bright, bouncy grooves.",
    MoodState.ENERGETIC: "Loud, fast and full spin.",
    MoodState.SAD: "Rain on the horn and faded liner notes.",
}

# page key, title, description
QUICK_DIAL = [
    ("mood", "AI Mood Detection", "Let the gramophone read your expression."),
    ("gesture", "Hand Gestures", "Control playback without touching anything."),
    ("now_playing", "Now Playing", "Spinning vinyl, queue and crossfade."),
    ("library", "Music Library", "Browse the crates by mood."),
    ("recommendations", "AI Recommendations", "Ranked matches for how you feel."),
    ("playlists", "Playlists & Favorites", "Your saved crates."),
]


def greeting(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    if hour < 5:
        return "Late night listening"
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


class HomePage(QWidget):
    station_requested = Signal(object)      # MoodState
    navigate_requested = Signal(str)        # page key

    def __init__(self, repo=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.repo = repo                    # any TrackRepository, or None
        self._counts = {}
        self.mood = MoodState.CALM
        page = scroll_page(self)

        page.addWidget(label(greeting(), "caption"))
        page.addWidget(label("Tune in to how you feel.", "hero"))
        page.addWidget(label(
            "Moodify reads your mood, retunes the whole interface and spins the records "
            "that match.", "lead", wrap=True))

        # -- right now --
        now, box = card(spacing=6)
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(label("RIGHT NOW", "caption"))
        self.now_mood = label("Calm", "title")
        self.now_meta = label("Waiting for a mood reading...", "muted")
        self.now_theme = label("", "muted")
        left.addWidget(self.now_mood)
        left.addWidget(self.now_meta)
        left.addWidget(self.now_theme)
        row.addLayout(left, 1)
        row.addWidget(button("Re-Scan Mood", lambda: self.navigate_requested.emit("mood"),
                             "primary"))
        box.addLayout(row)
        page.addWidget(now)

        # -- mood stations --
        page.addWidget(label("Mood Stations", "subtitle"))
        stations = QHBoxLayout()
        stations.setSpacing(16)
        self.stations: dict[MoodState, ClickableCard] = {}
        for mood in MoodState:
            stations.addWidget(self._station_card(mood), 1)
        page.addLayout(stations)

        # -- quick dial --
        page.addWidget(label("Quick Dial", "subtitle"))
        grid = QGridLayout()
        grid.setSpacing(16)
        for index, (key, title, text) in enumerate(QUICK_DIAL):
            grid.addWidget(self._shortcut_card(key, title, text), index // 3, index % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        page.addLayout(grid)
        page.addStretch(1)

        event_bus.mood_detected.connect(self._on_mood_detected)
        event_bus.theme_changed.connect(self._on_theme_changed)
        self.refresh_counts()
        self._on_theme_changed(self.mood)

    # ------------------------------------------------------------------ build
    def _station_card(self, mood: MoodState) -> ClickableCard:
        tile = ClickableCard()
        box = QVBoxLayout(tile)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(swatch(THEMES[mood].accent, 18, 9))
        head.addWidget(label(mood.value, "card-name"))
        head.addStretch(1)
        box.addLayout(head)
        box.addWidget(label(STATION_BLURBS[mood], "muted", wrap=True))
        count = label("", "caption")
        box.addWidget(count)
        box.addWidget(label("TUNE IN  →", "accent"))
        box.addStretch(1)
        tile.setToolTip(f"Switch to the {mood.value} theme and play {mood.value} songs")
        tile.finish()
        tile.clicked.connect(lambda m=mood: self.station_requested.emit(m))
        self.stations[mood] = tile
        self._counts[mood] = count
        return tile

    def _shortcut_card(self, key: str, title: str, text: str) -> ClickableCard:
        tile = ClickableCard()
        box = QVBoxLayout(tile)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(4)
        box.addWidget(label(title, "card-name"))
        box.addWidget(label(text, "muted", wrap=True))
        tile.finish()
        tile.clicked.connect(lambda k=key: self.navigate_requested.emit(k))
        return tile

    # ---------------------------------------------------------------- updates
    def refresh_counts(self) -> None:
        """Songs per mood station (from the repository)."""
        for mood, widget in self._counts.items():
            try:
                total = len(self.repo.list_tracks(mood)) if self.repo else 0
            except Exception:                         # noqa: BLE001 - a DB hiccup must not break Home
                total = 0
            widget.setText(f"{total} TRACK{'S' if total != 1 else ''}" if total
                           else "NO TRACKS YET")

    def showEvent(self, event) -> None:
        self.refresh_counts()                         # pick up songs scanned on other pages
        super().showEvent(event)

    def _on_mood_detected(self, reading) -> None:
        mood = getattr(reading, "mood", None)
        if mood is None:
            return
        source = {"camera": "camera", "mock": "demo feed", "manual": "manual pick"}.get(
            getattr(reading, "source", "camera"), "camera")
        percent = round(max(0.0, min(1.0, getattr(reading, "confidence", 0.0))) * 100)
        self.now_mood.setText(mood.value)
        self.now_meta.setText(f"{percent}% confidence · {source}")

    def _on_theme_changed(self, mood) -> None:
        if mood not in THEMES:
            return
        self.mood = mood
        self.now_theme.setText(f"Theme: {THEMES[mood].name}")
        for station_mood, tile in self.stations.items():
            tile.set_selected(station_mood is mood)


if __name__ == "__main__":
    from core.theme_manager import ThemeManager
    from shared.mocks import MockEmotionStream, MockTrackRepository

    app = QApplication(sys.argv)
    theme = ThemeManager(app, persist=False, tokens_path=QSS_TOKENS_PATH)
    page = HomePage(MockTrackRepository())
    page.station_requested.connect(theme.set_mood)
    page.setWindowTitle("Moodify - Home")
    page.resize(1100, 720)
    theme.apply()
    page.show()
    emotions = MockEmotionStream(interval_ms=4000)
    emotions.start()
    sys.exit(app.exec())
