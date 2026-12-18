# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Application settings and preferences.
# ========================================

"""Settings page. Values are validated and saved to settings.json (see config.py).

    settings_changed(dict)   emitted after a successful Save with the saved settings

main.py applies them (crossfade length -> player, auto-switch -> theme manager).
Camera index and sampling interval are read by the camera code the next time it starts.

Standalone run (from the repo root):  python -m ui.settings_page
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QHBoxLayout, QPushButton, QSlider, QWidget,
)

from config import (
    DEFAULT_SETTINGS, QSS_TOKENS_PATH, SETTINGS_PATH, SETTING_LIMITS, load_settings,
    save_settings,
)
from ui.widgets.retro_widgets import (
    ToggleButton, button, card, label, scroll_page, setting_row,
)

SAMPLING_STEP_MS = 250          # slider unit
CROSSFADE_STEP_S = 0.5          # slider unit


def sampling_text(ms: int) -> str:
    return f"{ms} ms"


def crossfade_text(seconds: float) -> str:
    return "Off" if seconds <= 0 else f"{seconds:.1f} s"


class SettingsPage(QWidget):
    settings_changed = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._extra: dict = {}                       # settings this page does not edit
        page = scroll_page(self)
        page.addWidget(label("Settings", "title"))
        page.addWidget(label("Camera, playback and appearance preferences.", "lead"))

        # -- camera & AI --
        panel, box = card(spacing=18)
        box.addWidget(label("Camera & AI", "subtitle"))
        self.camera_box = QHBoxLayout()
        self.camera_box.setSpacing(6)
        self.camera_group = QButtonGroup(self)
        self.camera_group.setExclusive(True)
        self.camera_holder = QWidget()
        self.camera_holder.setLayout(self.camera_box)
        self._camera_buttons: dict[int, QPushButton] = {}
        for index in range(4):
            self._add_camera_chip(index)
        box.addLayout(setting_row(
            "Camera", "Which webcam to use. 0 is the default camera.", self.camera_holder))

        self.sampling = QSlider(Qt.Horizontal)
        self.sampling.setProperty("themed", True)
        low, high = SETTING_LIMITS["sampling_interval_ms"]
        self.sampling.setRange(int(low // SAMPLING_STEP_MS), int(high // SAMPLING_STEP_MS))
        self.sampling.setFixedWidth(220)
        self.sampling.setMinimumHeight(30)
        self.sampling_value = label("", "accent")
        self.sampling.valueChanged.connect(self._on_sampling)
        holder = QHBoxLayout()
        holder.setSpacing(12)
        holder.addWidget(self.sampling)
        holder.addWidget(self.sampling_value)
        wrap = QWidget()
        wrap.setLayout(holder)
        box.addLayout(setting_row(
            "Mood sampling interval",
            "How often the camera reads your expression. Shorter is more responsive "
            "but uses more CPU.", wrap))
        page.addWidget(panel)

        # -- playback --
        panel, box = card(spacing=18)
        box.addWidget(label("Playback", "subtitle"))
        self.crossfade = QSlider(Qt.Horizontal)
        self.crossfade.setProperty("themed", True)
        low, high = SETTING_LIMITS["crossfade_seconds"]
        self.crossfade.setRange(int(low / CROSSFADE_STEP_S), int(high / CROSSFADE_STEP_S))
        self.crossfade.setFixedWidth(220)
        self.crossfade.setMinimumHeight(30)
        self.crossfade_value = label("", "accent")
        self.crossfade.valueChanged.connect(self._on_crossfade)
        holder = QHBoxLayout()
        holder.setSpacing(12)
        holder.addWidget(self.crossfade)
        holder.addWidget(self.crossfade_value)
        wrap = QWidget()
        wrap.setLayout(holder)
        box.addLayout(setting_row(
            "Crossfade length", "Overlap between songs. Off plays them back to back.", wrap))
        page.addWidget(panel)

        # -- appearance --
        panel, box = card(spacing=18)
        box.addWidget(label("Appearance", "subtitle"))
        self.auto_switch = ToggleButton()
        box.addLayout(setting_row(
            "Auto-switch theme",
            "Retune the colours when the detected mood changes.", self.auto_switch))
        page.addWidget(panel)

        # -- actions --
        actions = QHBoxLayout()
        actions.setSpacing(12)
        self.save_button = button("Save Settings", self.save, "primary")
        actions.addWidget(self.save_button)
        actions.addWidget(button("Reset to Defaults", self.reset))
        self.status = label("", "note")
        actions.addWidget(self.status, 1)
        page.addLayout(actions)
        page.addWidget(label(f"Saved in {SETTINGS_PATH.name}. Camera changes apply the next "
                             "time the camera starts.", "muted", wrap=True))
        page.addStretch(1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.status.setText(""))
        self.load()

    # ------------------------------------------------------------------ build
    def _add_camera_chip(self, index: int) -> None:
        chip = QPushButton(str(index))
        chip.setProperty("chip", True)
        chip.setCheckable(True)
        chip.setCursor(Qt.PointingHandCursor)
        self.camera_group.addButton(chip, index)
        self.camera_box.addWidget(chip)
        self._camera_buttons[index] = chip

    # ----------------------------------------------------------------- values
    def values(self) -> dict:
        """What the controls show right now (merged over the settings we do not edit)."""
        data = dict(self._extra)
        data.update({
            "camera_index": max(0, self.camera_group.checkedId()),
            "sampling_interval_ms": self.sampling.value() * SAMPLING_STEP_MS,
            "crossfade_seconds": self.crossfade.value() * CROSSFADE_STEP_S,
            "theme_auto_switch": self.auto_switch.isChecked(),
        })
        return data

    def populate(self, settings: dict) -> None:
        """Show `settings` in the controls (nothing is saved)."""
        self._extra = dict(settings)
        camera = int(settings["camera_index"])
        for index in range(camera + 1):               # a hand-edited index above 3 still shows
            if index not in self._camera_buttons:
                self._add_camera_chip(index)
        self._camera_buttons[camera].setChecked(True)
        self.sampling.setValue(round(settings["sampling_interval_ms"] / SAMPLING_STEP_MS))
        self.crossfade.setValue(round(settings["crossfade_seconds"] / CROSSFADE_STEP_S))
        self.auto_switch.setChecked(bool(settings["theme_auto_switch"]))
        self._on_sampling(self.sampling.value())
        self._on_crossfade(self.crossfade.value())

    # ---------------------------------------------------------------- actions
    def load(self) -> None:
        """Reload from settings.json (other pages may have changed a value)."""
        self.populate(load_settings())

    def showEvent(self, event) -> None:
        self.load()
        super().showEvent(event)

    def save(self) -> None:
        try:
            saved = save_settings(self.values())
        except OSError as error:
            self._say(f"Could not save: {error}")
            return
        self._extra = dict(saved)
        self._say("Settings saved.")
        self.settings_changed.emit(saved)

    def reset(self) -> None:
        """Back to the defaults. Press Save to keep them."""
        defaults = dict(self._extra)
        defaults.update(DEFAULT_SETTINGS)
        defaults["last_mood"] = self._extra.get("last_mood", DEFAULT_SETTINGS["last_mood"])
        self.populate(defaults)
        self._say("Defaults restored. Press Save to keep them.")

    def _say(self, text: str) -> None:
        self.status.setText(text)
        self._timer.start(4000)

    def _on_sampling(self, units: int) -> None:
        self.sampling_value.setText(sampling_text(units * SAMPLING_STEP_MS))

    def _on_crossfade(self, units: int) -> None:
        self.crossfade_value.setText(crossfade_text(units * CROSSFADE_STEP_S))


if __name__ == "__main__":
    from core.theme_manager import ThemeManager

    app = QApplication(sys.argv)
    theme = ThemeManager(app, persist=False, tokens_path=QSS_TOKENS_PATH)
    page = SettingsPage()
    page.settings_changed.connect(print)
    page.setWindowTitle("Moodify - Settings")
    page.resize(1000, 720)
    theme.apply()
    page.show()
    sys.exit(app.exec())
