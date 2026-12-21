# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Main window, top analog tuner bar and page router.
# ========================================

"""Main window: top analog tuner bar + page router.

    +--------------------------------------------------------------------+
    | Moodify   |||||'|||||'|||||'||||| (needle) |||||   [CAM · CALM 94%]|
    | Home  Mood  Now Playing  Visualizer  For You  Library ...          |
    +--------------------------------------------------------------------+
    |                       current page                                  |
    |                     global music player                             |

* The tuner needle slides to the active page (each page is a "station").
  Click the dial to jump to a station.
* Pages are registered with `register_page(key, title, widget)` and shown with
  `navigate(key)`. Keyboard: Ctrl+1 ... Ctrl+9, Ctrl+0.
* The status pill shows the latest mood reading ("CAM · CALM 94%").
* A page that fails to build is replaced by a placeholder (see `build_page`), so one
  missing module never stops the whole app.

Run alone (placeholders only):  python -m ui.main_window
"""
from __future__ import annotations

import sys
from typing import Callable, Optional

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from config import QSS_TOKENS_PATH
from core.theme_manager import THEMES, Palette
from shared.event_bus import event_bus
from shared.models import MoodState
from ui.mini_player import GlobalMiniPlayer

# key, nav title, window title  (the order is the order of the tuner stations)
PAGES: list[tuple[str, str, str]] = [
    ("home", "Home", "Home"),
    ("mood", "Mood", "AI Mood Detection"),
    ("now_playing", "Now Playing", "Now Playing"),
    ("visualizer", "Visualizer", "Audio Analysis & Visualizer"),
    ("recommendations", "For You", "AI Mood Recommendations"),
    ("library", "Library", "Music Library"),
    ("playlists", "Playlists", "My Playlists & Favorites"),
    ("themes", "Themes", "Dynamic Mood Themes"),
    ("settings", "Settings", "Settings"),
]
PAGE_TITLES = {key: full for key, _, full in PAGES}

SOURCE_TEXT = {"camera": "CAM", "mock": "DEMO", "manual": "MANUAL"}


# --------------------------------------------------------------------------- #
# Placeholder + safe page builder
# --------------------------------------------------------------------------- #
class PlaceholderPage(QWidget):
    """Shown instead of a page that is not merged yet (or failed to start)."""

    def __init__(self, title: str, detail: str = "", parent=None) -> None:
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(32, 28, 32, 28)
        heading = QLabel(title)
        heading.setProperty("role", "title")
        note = QLabel("This page is not available yet.")
        note.setProperty("role", "lead")
        box.addWidget(heading)
        box.addWidget(note)
        if detail:
            info = QLabel(detail)
            info.setProperty("role", "muted")
            info.setWordWrap(True)
            info.setTextInteractionFlags(Qt.TextSelectableByMouse)
            box.addWidget(info)
        box.addStretch(1)


def build_page(title: str, factory: Callable[[], QWidget]) -> QWidget:
    """Call `factory()`. If it raises (missing module, missing class, bad dependency...)
    return a PlaceholderPage that explains why, instead of crashing the app."""
    try:
        page = factory()
        if not isinstance(page, QWidget):
            raise TypeError(f"expected a QWidget, got {type(page).__name__}")
        return page
    except Exception as error:                       # noqa: BLE001 - must never crash the shell
        print(f"[Moodify] '{title}' page unavailable: {error!r}")
        return PlaceholderPage(title, f"{type(error).__name__}: {error}")


# --------------------------------------------------------------------------- #
# Analog tuner dial
# --------------------------------------------------------------------------- #
class TunerBar(QWidget):
    """Radio-style dial. The needle slides to the active station; click to pick one."""

    station_picked = Signal(int)

    PAD = 26            # space left and right of the scale
    MINOR_PER_GAP = 4   # small ticks between two stations

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(48)
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._titles: list[str] = []
        self._palette = THEMES[MoodState.CALM]
        self._pos = 0.0                                   # needle position in stations
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(420)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_titles(self, titles: list[str]) -> None:
        self._titles = list(titles)
        self.update()

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.update()

    def needle_position(self) -> float:
        return self._pos

    def set_station(self, index: int, animate: bool = True) -> None:
        index = max(0, min(index, max(0, len(self._titles) - 1)))
        self._anim.stop()
        if not animate:
            self._pos = float(index)
            self.update()
            return
        self._anim.setStartValue(float(self._pos))
        self._anim.setEndValue(float(index))
        self._anim.start()

    def _on_anim(self, value) -> None:
        self._pos = float(value)
        self.update()

    # -- geometry ----------------------------------------------------------- #
    def _span(self) -> tuple[float, float]:
        return float(self.PAD), float(max(self.PAD + 1, self.width() - self.PAD))

    def _x_of(self, position: float) -> float:
        left, right = self._span()
        gaps = max(1, len(self._titles) - 1)
        return left + (right - left) * position / gaps

    def _nearest(self, x: float) -> int:
        left, right = self._span()
        gaps = max(1, len(self._titles) - 1)
        return max(0, min(len(self._titles) - 1, round((x - left) / (right - left) * gaps)))

    # -- events ------------------------------------------------------------- #
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._titles:
            self.station_picked.emit(self._nearest(event.position().x()))

    def mouseMoveEvent(self, event) -> None:
        if self._titles:
            self.setToolTip(self._titles[self._nearest(event.position().x())])

    def paintEvent(self, event) -> None:
        pal = self._palette
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        frame = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(pal.border), 1))
        p.setBrush(QColor(pal.surface_alt))
        p.drawRoundedRect(frame, 12, 12)

        count = len(self._titles)
        if count == 0:
            return
        left, right = self._span()
        ticks = (count - 1) * (self.MINOR_PER_GAP + 1) + 1
        base = self.height() - 10.0
        for k in range(ticks):
            x = left + (right - left) * k / max(1, ticks - 1)
            major = k % (self.MINOR_PER_GAP + 1) == 0
            p.setPen(QPen(QColor(pal.muted if major else pal.border), 1.6 if major else 1.2))
            p.drawLine(int(x), int(base), int(x), int(base - (16 if major else 8)))

        needle_x = self._x_of(self._pos)                  # the needle with a little lamp on top
        p.setPen(QPen(QColor(pal.accent), 2.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(int(needle_x), 12, int(needle_x), self.height() - 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal.secondary))
        p.drawEllipse(QRectF(needle_x - 4.5, 5.0, 9.0, 9.0))


# --------------------------------------------------------------------------- #
# Main window
# --------------------------------------------------------------------------- #
class MainWindow(QMainWindow):
    page_changed = Signal(str)          # key of the page now visible

    def __init__(self, theme_manager=None, parent=None, *, player=None) -> None:
        super().__init__(parent)
        self.theme_manager = theme_manager
        self.setWindowTitle("Moodify")
        self.setMinimumSize(1100, 720)
        self.resize(1280, 820)

        self._keys: list[str] = []
        self._titles: dict[str, str] = {}
        self._buttons: dict[str, QPushButton] = {}
        self._current = ""

        root = QWidget()
        root.setObjectName("AppRoot")
        root.setAttribute(Qt.WA_StyledBackground, True)
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_top_bar())
        self.stack = QStackedWidget()
        self.stack.setObjectName("PageStack")
        outer.addWidget(self.stack, 1)

        # One shared transport footer, outside the stack of navigable pages.
        # The player is supplied by main.py; this window never creates another.
        self.global_mini_player = GlobalMiniPlayer(player, theme_manager, root)
        outer.addWidget(self.global_mini_player, 0)

        for number, (key, *_rest) in enumerate(PAGES, start=1):          # Ctrl+1 ... Ctrl+0
            if number <= 10:
                shortcut = QShortcut(QKeySequence(f"Ctrl+{number % 10}"), self)
                shortcut.activated.connect(lambda k=key: self.navigate(k))

        start = theme_manager.palette if theme_manager else THEMES[MoodState.CALM]
        self.tuner.set_palette(start)
        event_bus.mood_detected.connect(self._on_mood_detected)
        event_bus.theme_changed.connect(self._on_theme_changed)

    # ------------------------------------------------------------------ build
    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        box = QVBoxLayout(bar)
        box.setContentsMargins(24, 12, 24, 8)
        box.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(20)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel("Moodify")
        name.setObjectName("Brand")
        tag = QLabel("ANALOG MOOD RADIO")
        tag.setObjectName("BrandTag")
        brand.addWidget(name)
        brand.addWidget(tag)
        top.addLayout(brand)
        self.tuner = TunerBar()
        self.tuner.station_picked.connect(self._on_station_picked)
        top.addWidget(self.tuner, 1)
        self.pill = QLabel("NO SIGNAL")
        self.pill.setObjectName("StatusPill")
        self.pill.setToolTip("Latest mood reading from the camera")
        top.addWidget(self.pill, 0, Qt.AlignVCenter)
        box.addLayout(top)

        self._nav = QHBoxLayout()
        self._nav.setSpacing(4)
        self._nav.addStretch(1)
        box.addLayout(self._nav)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        return bar

    # ----------------------------------------------------------------- router
    def register_page(self, key: str, title: str, widget: QWidget) -> None:
        """Add a page. Pages appear in the nav bar in the order they are registered."""
        if key in self._titles:
            raise ValueError(f"page {key!r} is already registered")
        self._keys.append(key)
        self._titles[key] = title
        self.stack.addWidget(widget)
        button = QPushButton(title)
        button.setProperty("nav", True)
        button.setCheckable(True)
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)               # no focus ring after a mouse click
        button.clicked.connect(lambda _=False, k=key: self.navigate(k))
        self._group.addButton(button)
        self._nav.insertWidget(self._nav.count() - 1, button)   # keep the stretch last
        self._buttons[key] = button
        self.tuner.set_titles([self._titles[k] for k in self._keys])

    def register_standard_pages(self, widgets: dict[str, QWidget]) -> None:
        """Register `widgets` (key -> page) in the standard order from PAGES.
        A key with no widget gets a placeholder."""
        for key, nav_title, full_title in PAGES:
            self.register_page(key, nav_title, widgets.get(key) or PlaceholderPage(full_title))

    @property
    def current_key(self) -> str:
        return self._current

    def page(self, key: str) -> Optional[QWidget]:
        return self.stack.widget(self._keys.index(key)) if key in self._keys else None

    def navigate(self, key: str) -> bool:
        """Show a page. Returns False for an unknown key."""
        if key not in self._keys:
            return False
        index = self._keys.index(key)
        self.stack.setCurrentIndex(index)
        self._buttons[key].setChecked(True)
        self.tuner.set_station(index)
        if key != self._current:
            self._current = key
            self.setWindowTitle(f"Moodify — {PAGE_TITLES.get(key, self._titles[key])}")
            self.page_changed.emit(key)
        return True

    def show_message(self, text: str, ms: int = 5000) -> None:
        """Short note in the status bar at the bottom of the window."""
        self.statusBar().showMessage(text, ms)

    # ----------------------------------------------------------------- events
    def _on_station_picked(self, index: int) -> None:
        if 0 <= index < len(self._keys):
            self.navigate(self._keys[index])

    def _on_mood_detected(self, reading) -> None:
        mood = getattr(reading, "mood", None)
        if mood is None:
            return
        source = SOURCE_TEXT.get(getattr(reading, "source", "camera"), "CAM")
        percent = round(max(0.0, min(1.0, getattr(reading, "confidence", 0.0))) * 100)
        self.pill.setText(f"{source} · {mood.value.upper()} {percent}%")

    def _on_theme_changed(self, mood) -> None:
        if mood in THEMES:
            self.tuner.set_palette(THEMES[mood])

    def closeEvent(self, event) -> None:
        self.global_mini_player.close()
        for signal, slot in ((event_bus.mood_detected, self._on_mood_detected),
                             (event_bus.theme_changed, self._on_theme_changed)):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        super().closeEvent(event)


if __name__ == "__main__":
    from core.theme_manager import ThemeManager
    from shared.mocks import MockEmotionStream

    app = QApplication(sys.argv)
    theme = ThemeManager(app, persist=False, tokens_path=QSS_TOKENS_PATH)
    window = MainWindow(theme)
    window.register_standard_pages({})
    theme.apply()
    window.navigate("home")
    window.show()
    emotions = MockEmotionStream(interval_ms=3000)
    emotions.start()
    sys.exit(app.exec())