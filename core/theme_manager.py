# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Dynamic QSS theme switcher driven by detected mood.
# ========================================

"""core/theme_manager.py — owned by Member 1 (member-1-home-themes).

Dynamic QSS theme switcher; emits event_bus.theme_changed when the mood changes.

How it works
------------
1. Each mood has a `Palette` (THEMES). Names match the Dynamic Mood Themes design.
2. `build_qss(palette)` turns a palette into a stylesheet "overlay" that colours the
   app shell, cards, buttons, inputs, tables... It is appended AFTER the frozen
   ui/styles/retro_tokens.qss, so the tokens give the structure and the overlay gives
   the mood colours.
3. `ThemeManager` listens to `event_bus.mood_detected`. To stop the UI flickering
   when the camera is unsure, a new mood is applied only when its confidence is high
   enough AND it was seen in a few readings in a row.
4. Applying a theme sets the app stylesheet and emits `event_bus.theme_changed(MoodState)`.

Other members never import this file to change the theme. Listen to the bus:

    event_bus.theme_changed.connect(self.on_theme)

and, if you need a colour in Python code (QPainter...), ask for it:

    from core.theme_manager import THEMES
    colour = THEMES[mood].accent
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from config import QSS_TOKENS_PATH, THEME_AUTO_SWITCH, get_setting, set_setting
from shared.event_bus import event_bus
from shared.models import MoodState


# --------------------------------------------------------------------------- #
# Palettes
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Palette:
    mood: MoodState
    name: str              # theme name from the design
    bg: str                # page background
    surface: str           # cards
    surface_alt: str       # hovered / inner boxes
    border: str
    ink: str               # main text
    muted: str             # secondary text
    accent: str            # primary colour (buttons, needle, selection)
    accent_hover: str
    accent_pressed: str
    on_accent: str         # text drawn on top of `accent`
    secondary: str         # second brand colour (brass / gold / ...)

    @property
    def accent_soft(self) -> str:
        """The accent as a see-through tint, for pills and highlights."""
        return rgba(self.accent, 38)

    @property
    def swatches(self) -> tuple[str, ...]:
        """Colours shown in the theme preview strip."""
        return (self.bg, self.surface, self.accent, self.secondary, self.ink)


def rgba(hex_color: str, alpha: int) -> str:
    """'#264227', 38 -> 'rgba(38, 66, 39, 38)' (Qt style sheet syntax, alpha 0..255)."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {max(0, min(255, alpha))})"


THEMES: dict[MoodState, Palette] = {
    MoodState.CALM: Palette(
        MoodState.CALM, "Warm Parchment & Studio Olive",
        bg="#F3EEDC", surface="#F8F5EA", surface_alt="#EAE6D6", border="#C9CBBB",
        ink="#1B1C16", muted="#4A4F45",
        accent="#264227", accent_hover="#315433", accent_pressed="#1C321D",
        on_accent="#FFFFFF", secondary="#C88A2B"),
    MoodState.HAPPY: Palette(
        MoodState.HAPPY, "Sunlit Cream & Burnt Tangerine",
        bg="#FFF4DC", surface="#FFFAEE", surface_alt="#FBE9C4", border="#E3CB98",
        ink="#2A1C10", muted="#6A4F34",
        accent="#AA4A15", accent_hover="#923F11", accent_pressed="#7B340D",
        on_accent="#FFFFFF", secondary="#E8A93A"),
    MoodState.ENERGETIC: Palette(
        MoodState.ENERGETIC, "Antique Brass & Deep Copper",
        bg="#EDE0C4", surface="#F6EDD6", surface_alt="#E4D2AA", border="#CBB587",
        ink="#2B1A0E", muted="#5C432C",
        accent="#9A4519", accent_hover="#823912", accent_pressed="#6C2F0E",
        on_accent="#FFFFFF", secondary="#C88A2B"),
    MoodState.SAD: Palette(
        MoodState.SAD, "Vintage Plum & Muted Linen",
        bg="#ECE6E4", surface="#F5F1EF", surface_alt="#E3DBD9", border="#C8BCC3",
        ink="#241B22", muted="#554956",
        accent="#5B3A5E", accent_hover="#4A2E4D", accent_pressed="#3B2440",
        on_accent="#FFFFFF", secondary="#8C6A8F"),
}

SERIF = '"Fraunces", "Georgia", "Libre Baskerville", serif'


# --------------------------------------------------------------------------- #
# Stylesheet overlay
# --------------------------------------------------------------------------- #
# @name@ placeholders are replaced with palette values (plain text replace, so the
# many CSS braces need no escaping).
_OVERLAY = """
/* ===== Moodify dynamic theme: @name@ ===== */
QMainWindow, QWidget#AppRoot { background: @bg@; }
QWidget#M1Body { background: @bg@; }
QScrollArea#M1Scroll { background: @bg@; border: none; }
QStatusBar { background: @surface@; color: @muted@; border-top: 1px solid @border@; }
QStatusBar::item { border: none; }
QToolTip { background: @surface@; color: @ink@; border: 1px solid @border@; padding: 4px 8px; }

/* ----- top analog tuner bar ----- */
QFrame#TopBar { background: @surface@; border: none; border-bottom: 1px solid @border@; }
QFrame#TopBar QLabel { background: transparent; }
QLabel#Brand { color: @ink@; font-family: @serif@; font-size: 24px; font-weight: 700; }
QLabel#BrandTag { color: @muted@; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
QFrame#TopBar QLabel#StatusPill {
    color: @accent@; background: @accent_soft@; border: 1px solid @accent@;
    border-radius: 12px; padding: 4px 14px; font-size: 12px; font-weight: 700; letter-spacing: 0.5px;
}
QPushButton[nav="true"] {
    background: transparent; color: @muted@; border: none; border-radius: 12px;
    padding: 6px 13px; font-weight: 600;
}
QPushButton[nav="true"]:hover { background: @surface_alt@; color: @ink@; }
QPushButton[nav="true"]:checked { background: @accent@; color: @on_accent@; }
QPushButton[nav="true"]:focus { outline: none; border: 1px solid @accent@; }

/* ----- text roles ----- */
QLabel[role="title"] { color: @ink@; font-family: @serif@; font-size: 32px; font-weight: 700; }
QLabel[role="hero"] { color: @ink@; font-family: @serif@; font-size: 42px; font-weight: 700; }
QLabel[role="subtitle"] { color: @ink@; font-size: 18px; font-weight: 600; }
QLabel[role="muted"] { color: @muted@; font-size: 13px; }
QLabel[role="lead"] { color: @muted@; font-size: 15px; }
QLabel[role="card-name"] { color: @ink@; font-size: 18px; font-weight: 700; }
QLabel[role="caption"] { color: @muted@; font-size: 12px; font-weight: 600; letter-spacing: 0.4px; }
QLabel[role="accent"] { color: @accent@; font-size: 12px; font-weight: 700; letter-spacing: 0.4px; }
QLabel[role="note"] { color: @accent@; font-size: 12px; }

/* ----- cards ----- */
QFrame[card="true"] { background: @surface@; border: 1px solid @border@; border-radius: 16px; }
QFrame[card="true"][selected="true"] { border: 2px solid @accent@; }
QFrame[card="true"] QLabel { background: transparent; }
QFrame[station="true"] { background: @surface@; border: 1px solid @border@; border-radius: 16px; }
QFrame[station="true"]:hover, QFrame[station="true"]:focus {
    background: @surface_alt@; border: 1px solid @accent@;
}
QFrame[station="true"][selected="true"] { background: @surface_alt@; border: 2px solid @accent@; }
QFrame[station="true"] QLabel { background: transparent; }
QFrame[divider="true"] { background: @border@; border: none; max-height: 1px; min-height: 1px; }

/* ----- buttons ----- */
QPushButton[kind="pill"] {
    background: @surface_alt@; color: @ink@; border: 1px solid @border@;
    border-radius: 17px; padding: 7px 20px; font-weight: 600;
}
QPushButton[kind="pill"]:hover { border-color: @accent@; }
QPushButton[kind="pill"]:pressed { background: @border@; }
QPushButton[kind="primary"], QPushButton[variant="primary"] {
    background: @accent@; color: @on_accent@; border: 1px solid @accent@;
    border-radius: 17px; padding: 7px 20px; font-weight: 600;
}
QPushButton[kind="primary"]:hover, QPushButton[variant="primary"]:hover {
    background: @accent_hover@; border-color: @accent_hover@;
}
QPushButton[kind="primary"]:pressed, QPushButton[variant="primary"]:pressed {
    background: @accent_pressed@; border-color: @accent_pressed@;
}
QPushButton[kind="primary"]:disabled { background: @border@; border-color: @border@; color: @muted@; }
QPushButton[kind="toggle"] {
    background: @surface_alt@; color: @muted@; border: 1px solid @border@;
    border-radius: 15px; padding: 5px 0px; min-width: 64px; font-weight: 700; letter-spacing: 0.5px;
}
QPushButton[kind="toggle"]:checked { background: @accent@; color: @on_accent@; border-color: @accent@; }
QPushButton[chip="true"] {
    background: @surface_alt@; color: @ink@; border: 1px solid @border@;
    border-radius: 12px; padding: 5px 15px; font-weight: 600;
}
QPushButton[chip="true"]:hover { border-color: @accent@; }
QPushButton[chip="true"]:checked { background: @accent@; color: @on_accent@; border-color: @accent@; }

/* ----- inputs, lists, tables, tabs ----- */
QLineEdit {
    background: @surface@; color: @ink@; border: 1px solid @border@; border-radius: 10px;
    padding: 7px 12px; selection-background-color: @accent@; selection-color: @on_accent@;
}
QLineEdit:focus { border: 1px solid @accent@; }
QTableWidget, QListWidget {
    background: @surface@; alternate-background-color: @surface_alt@; color: @ink@;
    border: 1px solid @border@; border-radius: 12px; gridline-color: @border@;
    selection-background-color: @accent@; selection-color: @on_accent@;
}
QListWidget::item { padding: 6px 8px; }
QHeaderView::section {
    background: @surface_alt@; color: @muted@; border: none; border-bottom: 1px solid @border@;
    padding: 6px 8px; font-weight: 600;
}
QTabWidget::pane { border: 1px solid @border@; border-radius: 12px; background: @surface@; top: -1px; }
QTabBar::tab {
    background: transparent; color: @muted@; padding: 8px 18px; border: none;
    border-bottom: 2px solid transparent; font-weight: 600;
}
QTabBar::tab:selected { color: @accent@; border-bottom: 2px solid @accent@; }
QTabBar::tab:hover:!selected { color: @ink@; }
QSlider[themed="true"]::groove:horizontal {
    height: 8px; background: @surface_alt@; border: 1px solid @border@; border-radius: 4px;
}
QSlider[themed="true"]::sub-page:horizontal { background: @accent@; border-radius: 4px; }
QSlider[themed="true"]::handle:horizontal {
    width: 18px; height: 18px; margin: -6px 0; border-radius: 10px;
    background: @surface@; border: 2px solid @accent@;
}
QSlider[themed="true"]::handle:horizontal:hover { background: @surface_alt@; }

/* ----- slim scroll bars ----- */
QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QScrollBar::handle:vertical { background: @border@; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: @muted@; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QScrollBar::handle:horizontal { background: @border@; border-radius: 4px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: @muted@; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""


def build_qss(palette: Palette) -> str:
    """Stylesheet overlay for one palette (a pure function, easy to test)."""
    values = {
        "name": palette.name, "serif": SERIF,
        "bg": palette.bg, "surface": palette.surface, "surface_alt": palette.surface_alt,
        "border": palette.border, "ink": palette.ink, "muted": palette.muted,
        "accent": palette.accent, "accent_hover": palette.accent_hover,
        "accent_pressed": palette.accent_pressed, "on_accent": palette.on_accent,
        "accent_soft": palette.accent_soft,
    }
    text = _OVERLAY
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    return text


def _read_tokens(path: Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return ""          # tokens file missing: the overlay alone still works


# --------------------------------------------------------------------------- #
# Manager
# --------------------------------------------------------------------------- #
class ThemeManager(QObject):
    """Owns the app stylesheet. One instance per application."""

    auto_switch_changed = Signal(bool)

    def __init__(self, app: Optional[QApplication] = None, *,
                 auto_switch: Optional[bool] = None,
                 initial_mood: Optional[MoodState] = None,
                 min_confidence: float = 0.55,
                 stable_readings: int = 2,
                 publish_to_bus: bool = True,
                 persist: bool = True,
                 tokens_path: Path = QSS_TOKENS_PATH,
                 parent: Optional[QObject] = None) -> None:
        """
        app              QApplication whose stylesheet is managed (default: the running one)
        auto_switch      follow detected moods? (default: saved setting)
        initial_mood     first theme (default: the one saved last time, else Calm)
        min_confidence   readings below this never change the theme
        stable_readings  a new mood must appear this many readings in a row
        persist          save auto-switch and the last mood to settings.json
        """
        super().__init__(parent)
        self._app = app or QApplication.instance()
        self._persist = persist
        self._publish = publish_to_bus
        self.min_confidence = float(min_confidence)
        self.stable_readings = max(1, int(stable_readings))
        self._tokens = _read_tokens(tokens_path)
        self._auto = bool(auto_switch if auto_switch is not None else
                          (get_setting("theme_auto_switch", THEME_AUTO_SWITCH) if persist
                           else THEME_AUTO_SWITCH))
        if initial_mood is None:
            saved = get_setting("last_mood", "calm") if persist else "calm"
            initial_mood = MoodState.from_str(saved)
        self._mood = initial_mood
        self._candidate: Optional[MoodState] = None
        self._streak = 0
        self.stylesheet = ""
        if publish_to_bus:
            event_bus.mood_detected.connect(self._on_mood_detected)

    # -- read-only state ---------------------------------------------------- #
    @property
    def mood(self) -> MoodState:
        return self._mood

    @property
    def palette(self) -> Palette:
        return THEMES[self._mood]

    @property
    def auto_switch(self) -> bool:
        return self._auto

    @auto_switch.setter
    def auto_switch(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._auto:
            return
        self._auto = enabled
        self._candidate, self._streak = None, 0
        if self._persist:
            set_setting("theme_auto_switch", enabled)
        self.auto_switch_changed.emit(enabled)

    # -- actions ------------------------------------------------------------ #
    def apply(self) -> None:
        """Build the stylesheet for the current mood, install it and tell everyone."""
        self.stylesheet = f"{self._tokens}\n{build_qss(self.palette)}"
        if self._app is not None:
            self._app.setStyleSheet(self.stylesheet)
            self._app.setProperty("mood", self._mood.key)
        if self._publish:
            event_bus.theme_changed.emit(self._mood)

    def set_mood(self, mood: Union[MoodState, str], force: bool = False) -> bool:
        """Switch theme now (used by the Themes page and the Home stations).

        Returns True if the theme changed (or `force` re-applied it)."""
        if isinstance(mood, str):
            mood = MoodState.from_str(mood)
        if mood is self._mood and not force:
            return False
        self._mood = mood
        self._candidate, self._streak = None, 0
        if self._persist:
            set_setting("last_mood", mood.key)
        self.apply()
        return True

    def shutdown(self) -> None:
        """Disconnect from the event bus (call in tests or when closing)."""
        if self._publish:
            try:
                event_bus.mood_detected.disconnect(self._on_mood_detected)
            except (RuntimeError, TypeError):
                pass

    # -- event bus ---------------------------------------------------------- #
    def _on_mood_detected(self, reading) -> None:
        """Camera result: switch only for a confident mood that is stable for a few readings."""
        if not self._auto or reading is None:
            return
        mood = getattr(reading, "mood", None)
        confidence = getattr(reading, "confidence", 1.0)
        if not isinstance(mood, MoodState) or confidence < self.min_confidence:
            self._candidate, self._streak = None, 0
            return
        if mood is self._mood:                      # already showing it: forget any doubt
            self._candidate, self._streak = None, 0
            return
        if mood is self._candidate:
            self._streak += 1
        else:
            self._candidate, self._streak = mood, 1
        if self._streak >= self.stable_readings:
            self.set_mood(mood)
