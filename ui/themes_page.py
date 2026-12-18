# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Dynamic mood themes page.
# ========================================

"""Dynamic Mood Themes — owned by Member 1 (member-1-home-themes).

Shows the four mood themes. With auto-switch ON the interface follows the detected
mood. Clicking a theme previews it right away and pauses auto-switch, so the
camera does not flip it back a few seconds later.

Standalone run (from the repo root):  python -m ui.themes_page
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH
from core.theme_manager import THEMES, ThemeManager
from shared.event_bus import event_bus
from shared.models import MoodState
from ui.widgets.retro_widgets import (
    ClickableCard, ToggleButton, card, label, scroll_page, setting_row, swatch,
)


class ThemesPage(QWidget):
    def __init__(self, theme_manager: ThemeManager | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme_manager = theme_manager
        self.mood = theme_manager.mood if theme_manager else MoodState.CALM
        page = scroll_page(self)

        page.addWidget(label("Dynamic Mood Themes", "title"))
        page.addWidget(label(
            "The whole interface retunes itself to your detected mood. "
            "Pick a palette to preview it.", "lead", wrap=True))

        # -- auto switch --
        panel, box = card()
        self.auto = ToggleButton(theme_manager.auto_switch if theme_manager else True)
        self.auto.toggled.connect(self._on_auto_toggled)
        box.addLayout(setting_row(
            "Auto-switch with my mood",
            "Change the theme when the camera detects a new mood.", self.auto))
        self.note = label("Auto-switch is paused while you preview a palette.", "note")
        box.addWidget(self.note)
        page.addWidget(panel)

        # -- active theme --
        active, box = card(spacing=8)
        box.addWidget(label("ACTIVE THEME", "caption"))
        self.active_name = label("", "title")
        box.addWidget(self.active_name)
        self.active_mood = label("", "muted")
        box.addWidget(self.active_mood)
        page.addWidget(active)

        # -- palettes --
        grid = QGridLayout()
        grid.setSpacing(16)
        self.cards: dict[MoodState, ClickableCard] = {}
        self.state_labels = {}
        for index, mood in enumerate(MoodState):
            grid.addWidget(self._theme_card(mood), index // 2, index % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        page.addLayout(grid)
        page.addStretch(1)

        event_bus.theme_changed.connect(self._on_theme_changed)
        if theme_manager is not None:
            theme_manager.auto_switch_changed.connect(self._sync_auto)
        self._on_theme_changed(self.mood)

    # ------------------------------------------------------------------ build
    def _theme_card(self, mood: MoodState) -> ClickableCard:
        palette = THEMES[mood]
        tile = ClickableCard()
        box = QVBoxLayout(tile)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(8)
        box.addWidget(label(palette.name, "card-name", wrap=True))
        box.addWidget(label(f"{mood.value} mood", "muted"))
        strip = QHBoxLayout()
        strip.setSpacing(8)
        for color in palette.swatches:
            strip.addWidget(swatch(color, 30, 8))
        strip.addStretch(1)
        box.addLayout(strip)
        state = label("CLICK TO PREVIEW", "caption")
        box.addWidget(state)
        tile.finish()
        tile.clicked.connect(lambda m=mood: self.choose(m))
        self.cards[mood] = tile
        self.state_labels[mood] = state
        return tile

    # ---------------------------------------------------------------- actions
    def choose(self, mood: MoodState) -> None:
        """Preview a palette (pauses auto-switch so it stays put)."""
        if self.theme_manager is None:
            return
        self.theme_manager.auto_switch = False
        self.theme_manager.set_mood(mood)

    def _on_auto_toggled(self, enabled: bool) -> None:
        if self.theme_manager is not None:
            self.theme_manager.auto_switch = enabled
        self.note.setVisible(not enabled)

    def _sync_auto(self, enabled: bool) -> None:
        """Another page (Settings) changed auto-switch."""
        self.auto.blockSignals(True)
        self.auto.setChecked(enabled)
        self.auto.blockSignals(False)
        self.auto._refresh(enabled)
        self.note.setVisible(not enabled)

    def _on_theme_changed(self, mood) -> None:
        if mood not in THEMES:
            return
        self.mood = mood
        palette = THEMES[mood]
        self.active_name.setText(palette.name)
        self.active_mood.setText(f"Matches the {mood.value} mood")
        for card_mood, tile in self.cards.items():
            active = card_mood is mood
            tile.set_selected(active)
            self.state_labels[card_mood].setText("ACTIVE" if active else "CLICK TO PREVIEW")
        self.note.setVisible(not self.auto.isChecked())


if __name__ == "__main__":
    from shared.mocks import MockEmotionStream

    app = QApplication(sys.argv)
    theme = ThemeManager(app, persist=False, tokens_path=QSS_TOKENS_PATH)
    page = ThemesPage(theme)
    page.setWindowTitle("Moodify - Dynamic Mood Themes")
    page.resize(1100, 720)
    theme.apply()
    page.show()
    emotions = MockEmotionStream(interval_ms=3000)
    emotions.start()
    sys.exit(app.exec())
