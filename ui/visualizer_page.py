# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Audio analysis page with waveform, FFT spectrum and crossfade curve.
# ========================================

"""Audio Analysis & Visualizer page (PyQtGraph), built from the Figma design.

- Time-domain waveform: recent audio samples drawn as rounded vertical bars.
- FFT spectrum: log-spaced frequency bands drawn as rounded-top bars.
- Crossfade transition: Deck A fade-out / Deck B fade-in curve with a live marker.
- Librosa feature tiles: Tempo, Centroid, Zero-Crossing, RMS Energy, Valence, Acousticness.

Also holds the shared UI helpers used by now_playing_page.py (fonts, styles,
cards, chips, tiles, ElidedLabel, LiveBars).  Run:  python -m ui.visualizer_page
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pyqtgraph as pg
import qtawesome as qta
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontDatabase, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from config import ASSETS_DIR, QSS_TOKENS_PATH
from core.crossfade import crossfade_gains
from core.theme_manager import THEMES, rgba
from shared.models import MoodState
from shared.event_bus import event_bus
from ui.audio_feature_widgets import AudioFeatureReadout

pg.setConfigOptions(antialias=True)

OLIVE, TANGERINE, BRASS = "#264227", "#D4742C", "#C88A2B"
QUIET, INNER_BG = "#C3C8BE", "#F0EEE4"
INK, MUTED = "#1B1C16", "#434841"

SERIF = '"Fraunces", "Georgia", "Libre Baskerville", serif'
CASUAL = '"Recursive Monospace Casual", "JetBrains Mono", "Consolas", monospace'
AZERET = '"Azeret Mono", "JetBrains Mono", "Consolas", monospace'

_FONTS_LOADED = False


def load_fonts() -> None:
    """Load bundled Figma fonts from assets/fonts/ once per application run."""
    global _FONTS_LOADED
    if _FONTS_LOADED or QApplication.instance() is None:
        return
    fonts_dir = ASSETS_DIR / "fonts"
    if fonts_dir.is_dir():
        for path in sorted(fonts_dir.glob("*.ttf")):
            QFontDatabase.addApplicationFont(str(path))
    _FONTS_LOADED = True


# Extra styles for Member 3 pages (shared retro_tokens.qss stays untouched)
PAGE_QSS = f"""
QScrollArea#PageScroll, QWidget#PageBody {{
    background: transparent;
    border: none;
}}
QLabel[role="title"] {{
    font-family: {SERIF}; font-size: 34px; font-weight: 600;
    letter-spacing: -0.25px; color: {INK};
}}
QLabel[role="lead"] {{
    font-family: {CASUAL}; font-size: 14px; font-weight: 400; color: {MUTED};
}}
QLabel[role="card-title"] {{
    font-family: {CASUAL}; font-size: 18px; font-weight: 600; color: {INK};
}}
QLabel[role="card-sub"] {{
    font-family: {CASUAL}; font-size: 14px; font-weight: 400; color: {MUTED};
}}
QLabel[role="row-title"] {{
    font-family: {CASUAL}; font-size: 15px; font-weight: 600;
    letter-spacing: 0.1px; color: {INK};
}}
QLabel[role="tile-name"] {{
    font-family: {CASUAL}; font-size: 11px; font-weight: 600;
    letter-spacing: 0.4px; color: {MUTED};
}}
QLabel[role="scope-title"] {{
    font-family: {CASUAL}; font-size: 11px; font-weight: 600;
    letter-spacing: 0.55px; color: {MUTED};
}}
QLabel[role="value"] {{
    font-family: {AZERET}; font-size: 13px; font-weight: 500; color: {INK};
}}
QLabel[role="value-olive"] {{
    font-family: {AZERET}; font-size: 13px; font-weight: 500; color: {OLIVE};
}}
QLabel[role="accent"] {{
    font-family: {AZERET}; font-size: 13px; font-weight: 500; color: #974800;
}}
QLabel[role="caps"] {{
    font-family: {AZERET}; font-size: 11px; font-weight: 500;
    letter-spacing: 0.2px; color: {MUTED};
}}
QLabel[role="caps-olive"] {{
    font-family: {AZERET}; font-size: 11px; font-weight: 500;
    letter-spacing: 0.2px; color: {OLIVE};
}}
QLabel[role="song"] {{
    font-family: {SERIF}; font-size: 24px; font-weight: 600; color: {INK};
}}
QFrame[card="true"] QLabel[role="chip"], QFrame[card="lg"] QLabel[role="chip"], QLabel[role="chip"] {{
    font-family: {CASUAL}; font-size: 11px; font-weight: 600;
    letter-spacing: 0.4px; color: {OLIVE};
    background: rgba(38, 66, 39, 0.10);
    border: 1px solid rgba(38, 66, 39, 0.20);
    border-radius: 12px; padding: 3px 10px;
}}
QFrame[card="true"] QLabel[role="chip-mono"], QFrame[card="lg"] QLabel[role="chip-mono"], QLabel[role="chip-mono"] {{
    font-family: {AZERET}; font-size: 11px; font-weight: 500;
    letter-spacing: 0.2px; color: {OLIVE};
    background: rgba(38, 66, 39, 0.10);
    border: 1px solid rgba(38, 66, 39, 0.20);
    border-radius: 13px; padding: 4px 16px;
}}

/* Cards & inner boxes */
QFrame[card="true"] {{
    background: #F6F4EA; border: 1px solid #C3C8BE; border-radius: 16px;
}}
QFrame[card="lg"] {{
    background: #F6F4EA; border: 1px solid #C3C8BE; border-radius: 20px;
}}
QFrame[card="true"] QLabel, QFrame[card="lg"] QLabel {{ background: transparent; }}
QFrame[inner="true"] {{
    background: {INNER_BG}; border: 1px solid #C3C8BE; border-radius: 12px;
}}
QFrame[inner="lg"] {{
    background: {INNER_BG}; border: 1px solid #C3C8BE; border-radius: 16px;
}}
QFrame[inner="true"] QLabel, QFrame[inner="lg"] QLabel {{ background: transparent; }}
QFrame[row="true"] {{
    background: {INNER_BG}; border: 1px solid #C3C8BE; border-radius: 12px;
}}
QFrame[row="true"]:hover {{ background: #EAE8DE; }}
QFrame[row="true"][selected="true"] {{
    background: #EAE8DE; border: 1px solid {OLIVE};
}}
QFrame[row="true"] QLabel {{ background: transparent; }}
QLabel#Cover {{ background: #E4E2D8; border-radius: 6px; }}

/* Buttons */
QPushButton[pill="true"], QPushButton[pill="sm"] {{
    font-family: {CASUAL}; font-size: 13px; font-weight: 600;
    letter-spacing: 0.2px; color: {INK};
    background: #EAE8DE; border: 1px solid #C3C8BE;
    border-radius: 18px; padding: 0px 24px;
}}
QPushButton[pill="sm"] {{
    border-radius: 14px; padding: 0px 17px;
}}
QPushButton[pill="true"]:hover, QPushButton[pill="sm"]:hover {{
    background: #E1DFD4; border-color: #AEB4A9;
}}
QPushButton[pill="true"]:pressed, QPushButton[pill="sm"]:pressed {{
    background: #D7D5C9;
}}
QPushButton[pill="true"]:disabled, QPushButton[pill="sm"]:disabled {{
    background: #F2F0E7; color: #9BA097; border-color: #D9DDD5;
}}
QPushButton[pill="true"][variant="primary"] {{
    background: {OLIVE}; border-color: {OLIVE}; color: #FFFFFF;
}}
QPushButton[pill="true"][variant="primary"]:hover {{
    background: #315433; border-color: #315433;
}}
QPushButton[pill="true"][variant="primary"]:pressed {{
    background: #1C321D; border-color: #1C321D;
}}
QPushButton[pill="true"][variant="primary"]:disabled {{
    background: #9AA89B; border-color: #9AA89B; color: #F6F4EA;
}}

/* Round transport buttons (36 px, 40 px, 48 px) */
QPushButton[round="sm"], QPushButton[round="md"] {{
    background: {INNER_BG}; border: 1px solid #C3C8BE; padding: 0;
}}
QPushButton[round="sm"]:hover, QPushButton[round="md"]:hover {{
    background: #E6E4D9; border-color: #AEB4A9;
}}
QPushButton[round="sm"]:pressed, QPushButton[round="md"]:pressed {{
    background: #DAD8CC;
}}
QPushButton[round="sm"]:checked, QPushButton[round="md"]:checked {{
    background: #E2E5D8; border-color: {OLIVE};
}}
QPushButton[round="sm"]:disabled, QPushButton[round="md"]:disabled {{
    background: #F4F2EA; border-color: #DCDBD2;
}}
QPushButton[round="sm"] {{
    border-radius: 18px; min-width: 36px; max-width: 36px;
    min-height: 36px; max-height: 36px;
}}
QPushButton[round="md"] {{
    border-radius: 20px; min-width: 40px; max-width: 40px;
    min-height: 40px; max-height: 40px;
}}
QPushButton[round="big"] {{
    border-radius: 24px; min-width: 48px; max-width: 48px;
    min-height: 48px; max-height: 48px; padding: 0;
    background: {OLIVE}; border: 1px solid {OLIVE};
}}
QPushButton[round="big"]:hover {{ background: #315433; border-color: #315433; }}
QPushButton[round="big"]:pressed {{ background: #1C321D; border-color: #1C321D; }}
QPushButton[round="big"]:disabled {{ background: #9AA89B; border-color: #9AA89B; }}

/* Segmented toggle + text link */
QFrame#Segments {{
    background: {INNER_BG}; border: 1px solid #C3C8BE; border-radius: 17px;
}}
QPushButton[segment="true"] {{
    font-family: {CASUAL}; font-size: 11px; font-weight: 600;
    letter-spacing: 0.4px; color: {MUTED};
    border: none; border-radius: 12px; padding: 0px 16px; background: transparent;
}}
QPushButton[segment="true"]:hover {{ background: rgba(38, 66, 39, 0.08); }}
QPushButton[segment="true"]:checked {{ background: {OLIVE}; color: #FFFFFF; }}
QPushButton[link="true"] {{
    font-family: {CASUAL}; font-size: 13px; font-weight: 600;
    letter-spacing: 0.2px; color: {OLIVE};
    border: none; background: transparent; padding: 0;
}}
QPushButton[link="true"]:hover {{ color: #315433; text-decoration: underline; }}
QPushButton[link="true"]:pressed {{ color: #1C321D; }}
"""


def current_palette():
    app = QApplication.instance()
    try:
        return THEMES[MoodState.from_str(str(app.property("mood")))] if app else THEMES[MoodState.CALM]
    except (ValueError, KeyError):
        return THEMES[MoodState.CALM]


def themed_qss(p):
    mapping = {
        "#264227": p.accent, "#315433": p.accent_hover, "#1C321D": p.accent_pressed,
        "#1B1C16": p.ink, "#434841": p.muted, "#974800": p.accent,
        "#F6F4EA": p.surface, "#F0EEE4": p.surface_alt, "#C3C8BE": p.border,
        "#EAE8DE": p.surface_alt, "#E4E2D8": p.surface_alt, "#E1DFD4": p.surface_alt,
        "#AEB4A9": p.accent, "#D7D5C9": p.border, "#F2F0E7": p.surface,
        "#9BA097": p.muted, "#D9DDD5": p.border, "#9AA89B": p.border,
        "#E6E4D9": p.surface_alt, "#DAD8CC": p.border, "#E2E5D8": p.surface_alt,
        "#F4F2EA": p.surface, "#DCDBD2": p.border, "#FFFFFF": p.on_accent,
        "rgba(38, 66, 39, 0.10)": rgba(p.accent, 26),
        "rgba(38, 66, 39, 0.20)": rgba(p.accent, 51),
        "rgba(38, 66, 39, 0.08)": rgba(p.accent, 20),
    }
    import re
    return re.sub("|".join(re.escape(k) for k in mapping), lambda m: mapping[m.group()], PAGE_QSS)


def refresh_icons(page, p):
    for button in page.findChildren(QPushButton):
        name = button.property("themeIcon")
        if name:
            color = p.on_accent if button.property("variant") == "primary" or button.property("round") == "big" else p.ink
            button.setIcon(qta.icon(name, color=color))
    for art in page.findChildren(QLabel, "Cover"):
        if art.property("placeholder"):
            art.setPixmap(qta.icon("mdi6.disc", color=p.muted).pixmap(art.width() // 2))


# --------------------------------------------------------------------------- #
# Small building blocks (also used by now_playing_page.py)
# --------------------------------------------------------------------------- #
class ElidedLabel(QLabel):
    """QLabel that keeps its full text() while painting '...' when too narrow."""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())

    def setText(self, text: str) -> None:
        super().setText(text)
        self.updateGeometry()
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        metrics = QFontMetrics(self.font())
        rect = self.contentsRect()
        elided = metrics.elidedText(self.text(), Qt.ElideRight, max(1, rect.width()))
        self.setToolTip(self.text() if elided != self.text() else "")
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(rect, int(self.alignment()) | Qt.AlignVCenter, elided)


def label(text: str, role: str = "", elide: bool = False) -> QLabel:
    widget = ElidedLabel(text) if elide else QLabel(text)
    widget.setProperty("role", role)
    if role in ("chip", "chip-mono"):
        widget.setFixedHeight(26 if role == "chip-mono" else 24)
        widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return widget


def card(inner: bool = False, size: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    """Outer retro card (inner=False) or the darker box inside a card (inner=True)."""
    frame = QFrame()
    val = size or True
    frame.setProperty("inner" if inner else "card", val)
    box = QVBoxLayout(frame)
    margins = (16, 16, 16, 16) if size == "lg" and inner else (
        (10, 8, 10, 8) if inner else (24, 24, 24, 24))
    box.setContentsMargins(*margins)
    return frame, box


def card_header(title: str, subtitle: str = "", right: QWidget | None = None) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    texts = QVBoxLayout()
    texts.setSpacing(2)
    texts.addWidget(label(title, "card-title"))
    if subtitle:
        texts.addWidget(label(subtitle, "card-sub", elide=True))
    row.addLayout(texts, 1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignTop)
    return row


def page_header(title: str, lead: str, buttons: list[QPushButton]) -> QHBoxLayout:
    """Big serif page title + one-line description + pill buttons on the right."""
    row = QHBoxLayout()
    row.setSpacing(16)
    texts = QVBoxLayout()
    texts.setSpacing(4)
    texts.addWidget(label(title, "title"))
    texts.addWidget(label(lead, "lead", elide=True))
    row.addLayout(texts, 1)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    for button in buttons:
        btn_row.addWidget(button, 0, Qt.AlignBottom)
    row.addLayout(btn_row)
    return row


def pill_button(text: str, icon: str = "", primary: bool = False, small: bool = False) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("pill", "sm" if small else True)
    button.setProperty("variant", "primary" if primary else "")
    button.setFixedHeight(28 if small else 36)
    button.setCursor(Qt.PointingHandCursor)
    if icon:
        button.setProperty("themeIcon", icon)
        p = current_palette()
        button.setIcon(qta.icon(icon, color=p.on_accent if primary else p.ink))
        button.setIconSize(QSize(15, 15))
    return button


def stat_tile(name: str, value_role: str = "value") -> tuple[QFrame, QLabel]:
    """Small box with a name and a value (Tempo / 92 BPM)."""
    frame, box = card(inner=True)
    frame.setMinimumHeight(64)
    box.setContentsMargins(10, 12, 10, 9)
    box.setSpacing(4)
    box.addWidget(label(name, "tile-name"))
    value = label("—", value_role)
    box.addWidget(value)
    return frame, value


def cover(track, size: int = 40, radius: int = 6) -> QLabel:
    """Rounded album art thumbnail (or retro disc placeholder when no art exists)."""
    art = QLabel()
    art.setObjectName("Cover")
    art.setFixedSize(size, size)
    art.setAlignment(Qt.AlignCenter)
    path = getattr(track, "album_art_path", None) if track else None
    pix = QPixmap(path) if path and Path(path).is_file() else QPixmap()
    if not pix.isNull():
        scaled = pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x = max(0, (scaled.width() - size) // 2)
        y = max(0, (scaled.height() - size) // 2)
        rounded = QPixmap(size, size)
        rounded.fill(Qt.transparent)
        painter = QPainter(rounded)
        painter.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, scaled.copy(x, y, size, size))
        painter.end()
        art.setPixmap(rounded)
    else:
        art.setProperty("placeholder", True)
        art.setPixmap(qta.icon("mdi6.disc", color=current_palette().muted).pixmap(size // 2))
    return art


def wrap_scroll(page: QWidget) -> tuple[QWidget, QVBoxLayout]:
    """Put the page inside a borderless QScrollArea so tiny windows never clip."""
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea(page)
    scroll.setObjectName("PageScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    body = QWidget()
    body.setObjectName("PageBody")
    layout = QVBoxLayout(body)
    layout.setContentsMargins(32, 24, 32, 24)
    layout.setSpacing(24)
    scroll.setWidget(body)
    outer.addWidget(scroll)
    return body, layout


def time_text(seconds: float) -> str:
    seconds = int(max(0, seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


# --------------------------------------------------------------------------- #
# Audio math & PyQtGraph widgets
# --------------------------------------------------------------------------- #
def envelope(samples: np.ndarray, bars: int) -> np.ndarray:
    """Waveform -> `bars` heights (peak of each slice), 0..1."""
    if bars <= 0 or samples is None or len(samples) == 0:
        return np.zeros(max(1, bars))
    clean = np.nan_to_num(np.abs(samples), nan=0.0, posinf=1.0, neginf=0.0)
    chunks = np.array_split(clean, bars)
    return np.clip(np.array([c.max() if len(c) else 0.0 for c in chunks]) * 1.2, 0, 1)


def spectrum_bands(samples: np.ndarray, rate: int, bands: int = 11,
                   low: float = 20.0, high: float = 16000.0) -> np.ndarray:
    """FFT -> `bands` log-spaced frequency bands, scaled 0..1 (-70 dB .. 0 dB)."""
    if bands <= 0 or rate <= 0 or samples is None or len(samples) < 2:
        return np.zeros(max(1, bands))
    clean = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0)
    edges = np.geomspace(low, min(high, rate / 2 * 0.99), bands + 1)
    magnitude = np.abs(np.fft.rfft(clean * np.hanning(len(clean)))) / (len(clean) / 4)
    freqs = np.fft.rfftfreq(len(clean), 1 / rate)
    result = np.zeros(bands)
    for i in range(bands):
        inside = (freqs >= edges[i]) & (freqs < edges[i + 1])
        if inside.any():
            result[i] = magnitude[inside].max()
    return np.clip((20 * np.log10(result + 1e-9) + 70) / 70, 0, 1)


def bar_colors(heights: np.ndarray, quiet_gray: bool) -> list[str]:
    """Design colors: loudest bars tangerine, then brass, the rest olive, quiet ones gray."""
    colors = [OLIVE] * len(heights)
    order = np.argsort(heights)[::-1]
    for rank, i in enumerate(order[:3]):
        colors[i] = TANGERINE if rank < 2 else BRASS
    if quiet_gray:
        limit = 0.45 * max(heights.max(), 1e-6)
        colors = [QUIET if h < limit else c for h, c in zip(heights, colors)]
    return colors


class RoundedBarsItem(pg.GraphicsObject):
    """Vertical bars with rounded top corners and flat bottoms (like Figma's spectrum)."""

    def __init__(self, x: np.ndarray, width: float = 0.72) -> None:
        super().__init__()
        self.x = x
        self.width = width
        self.heights = np.zeros(len(x))
        self.colors = [OLIVE] * len(x)
        self._rect = QRectF(-0.6, 0.0, max(1.0, len(x) + 0.2), 1.05)

    def set_data(self, heights: np.ndarray, colors: list[str]) -> None:
        self.heights = np.asarray(heights, dtype=float)
        self.colors = colors
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        sx = abs(painter.transform().m11()) or 1.0
        sy = abs(painter.transform().m22()) or 1.0
        rx = min(6.0 / sx, self.width * 0.45)
        for xi, h, color in zip(self.x, self.heights, self.colors):
            if h <= 0:
                continue
            ry = min(6.0 / sy, h * 0.5)
            path = QPainterPath()
            x0, x1 = float(xi) - self.width / 2, float(xi) + self.width / 2
            path.moveTo(x0, 0.0)
            path.lineTo(x0, h - ry)
            path.quadTo(x0, h, x0 + rx, h)
            path.lineTo(x1 - rx, h)
            path.quadTo(x1, h, x1, h - ry)
            path.lineTo(x1, 0.0)
            path.closeSubpath()
            painter.fillPath(path, QBrush(QColor(color)))


class LiveBars(pg.PlotWidget):
    """Animated bars fed with real audio: mode 'waveform' (rounded bars) or 'spectrum'."""

    def __init__(self, mode: str = "waveform", bars: int = 20, bar_px: int = 8,
                 parent=None) -> None:
        super().__init__(parent, background=INNER_BG)
        self.mode, self.count = mode, bars
        self._palette = current_palette()
        self._bar_px = bar_px
        self.target = np.zeros(bars)
        self.shown = np.zeros(bars)
        self.last_feed = 0.0
        self._window = np.zeros(0, dtype=np.float32)       # recent ~0.4 s for varied beats
        for axis in ("left", "bottom"):
            self.hideAxis(axis)
        self.setMouseEnabled(False, False)
        self.setMenuEnabled(False)
        self.hideButtons()
        self.setFrameShape(QFrame.NoFrame)
        self.getPlotItem().setContentsMargins(0, 0, 0, 0)
        self.lines = {c: self.plot(pen=pg.mkPen(c, width=bar_px, cap=Qt.RoundCap))
                      for c in (OLIVE, TANGERINE, BRASS, QUIET)}
        self.spectrum = RoundedBarsItem(np.arange(bars), width=0.72)
        self.addItem(self.spectrum)
        self.set_mode(mode)
        self.apply_palette(self._palette)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(33)                       # 30 frames per second

    def apply_palette(self, p):
        self._palette = p
        self.setBackground(p.surface_alt)
        for key, line in self.lines.items():
            line.setPen(pg.mkPen(self._colors()[key], width=self._bar_px, cap=Qt.RoundCap))
        self._animate()

    def _colors(self):
        p = self._palette
        return {OLIVE: p.accent, TANGERINE: p.secondary, BRASS: p.accent_hover, QUIET: p.border}

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.spectrum.setVisible(mode == "spectrum")
        for line in self.lines.values():
            line.setVisible(mode == "waveform")
        self.setXRange(-0.7, self.count - 0.3, padding=0)
        self.setYRange(*((-0.56, 0.56) if mode == "waveform" else (0.0, 1.05)), padding=0)

    def feed(self, samples: np.ndarray, rate: int) -> None:
        if samples is None or len(samples) == 0 or rate <= 0:
            return
        self.last_feed = time.monotonic()
        if self.mode == "spectrum":
            bands = spectrum_bands(samples, rate, self.count)
            peak = bands.max()
            self.target = np.clip(bands / max(peak, 0.25) * 0.90, 0, 1) if peak > 0.05 else bands
            return
        keep = min(len(samples) + len(self._window), max(self.count * 64, int(rate * 0.45)))
        self._window = np.concatenate([self._window, samples])[-keep:]
        bars = envelope(self._window, self.count)
        peak = max(bars.max(), 0.02)
        # emphasize beat differences across the window so quiet bars fall below the gray cutoff
        self.target = np.clip((bars / peak) ** 1.6 * 0.92, 0, 1)

    def reset(self) -> None:
        """Zero out bar state on track change or stop (never shadows PlotItem.clear)."""
        self._window = np.zeros(0, dtype=np.float32)
        self.target = np.zeros(self.count)
        self.last_feed = 0.0

    def _animate(self) -> None:
        if time.monotonic() - self.last_feed > 0.3:       # paused: bars fall down
            self.target = np.zeros(self.count)
            self._window = np.zeros(0, dtype=np.float32)
        rising = self.target > self.shown                  # rise fast, fall slowly
        self.shown = np.where(rising, self.shown + (self.target - self.shown) * 0.6, self.shown * 0.88)
        if self.mode == "spectrum":
            heights = np.maximum(self.shown, 0.03)
            self.spectrum.set_data(heights, [self._colors()[c] for c in bar_colors(heights, quiet_gray=False)])
            return
        heights = np.maximum(self.shown, 0.14)
        colors = [QUIET] * self.count if self.shown.max() < 0.05 else bar_colors(heights, quiet_gray=True)
        x = np.arange(self.count)
        for color, line in self.lines.items():
            pick = np.array([c == color for c in colors])
            xs = np.repeat(x[pick], 2)
            ys = np.column_stack([-heights[pick] / 2, heights[pick] / 2]).ravel()
            line.setData(xs, ys, connect="pairs")


class CrossfadeCurve(pg.PlotWidget):
    """Deck A fade-out (olive) and Deck B fade-in (dashed tangerine) with a live marker."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent, background=INNER_BG)
        for axis in ("left", "bottom"):
            self.hideAxis(axis)
        self.setMouseEnabled(False, False)
        self.setMenuEnabled(False)
        self.hideButtons()
        self.setFrameShape(QFrame.NoFrame)
        self.getPlotItem().setContentsMargins(0, 0, 0, 0)
        t = np.linspace(0, 1, 120)
        old, new = np.array([crossfade_gains(x) for x in t]).T
        self.old_line = self.plot(t, old, pen=pg.mkPen(OLIVE, width=3, cap=Qt.RoundCap))
        dash = pg.mkPen(TANGERINE, width=3)
        dash.setDashPattern([3, 2.5])
        self.new_line = self.plot(t, new, pen=dash)
        self.marker = pg.InfiniteLine(angle=90, pen=pg.mkPen(BRASS, width=2))
        self.marker.hide()
        self.addItem(self.marker)
        self.setXRange(-0.20, 1.20, padding=0)
        self.setYRange(-0.18, 1.18, padding=0)

    def apply_palette(self, p):
        self.setBackground(p.surface_alt)
        self.old_line.setPen(pg.mkPen(p.accent, width=3, cap=Qt.RoundCap))
        dash = pg.mkPen(p.secondary, width=3)
        dash.setDashPattern([3, 2.5])
        self.new_line.setPen(dash)
        self.marker.setPen(pg.mkPen(p.accent_hover, width=2))

    def show_progress(self, t: float) -> None:
        self.marker.setVisible(0.0 < t < 1.0)
        self.marker.setValue(t)


# --------------------------------------------------------------------------- #
# The page
# --------------------------------------------------------------------------- #
FEATURES = [("Tempo", lambda f: f"{f.bpm:.1f} BPM"),
            ("Centroid", lambda f: f"{f.spectral_centroid:,.0f} Hz"),
            ("Zero-Crossing", lambda f: f"{f.zero_crossing_rate:.3f}"),
            ("RMS Energy", lambda f: f"{f.rms_energy:.2f}"),
            ("Valence", lambda f: f"{f.valence:.2f}"),
            ("Acousticness", lambda f: f"{f.acousticness:.2f}")]


class VisualizerPage(QWidget):
    back_requested = Signal()                     # "<- Now Playing" (main window switches page)

    def __init__(self, player, analyzer=None, parent=None) -> None:
        super().__init__(parent)
        load_fonts()
        self.player = player                      # AudioPlayer
        self.analyzer = analyzer                  # any AudioAnalyzer (Member 4) or None
        self.rate = 44100
        self.setMinimumSize(780, 560)
        self.setStyleSheet(themed_qss(current_palette()))

        _, page = wrap_scroll(self)
        back = pill_button("Now Playing", "mdi6.arrow-left")
        back.clicked.connect(self.back_requested)
        self.analyze_btn = pill_button("Re-Analyze Track", "mdi6.chart-box-outline", primary=True)
        self.analyze_btn.clicked.connect(self.reanalyze)
        self.analyze_btn.setEnabled(analyzer is not None and player.current_track is not None)
        page.addLayout(page_header(
            "Audio Analysis & Visualizer",
            "Librosa spectral extraction, PyQtGraph real-time waveform, and QtMultimedia "
            "crossfade curve.", [back, self.analyze_btn]))

        # live card: song + waveform + spectrum
        live, box = card(size="lg")
        box.setSpacing(16)
        top = QHBoxLayout()
        top.setSpacing(16)
        self.art_holder = QHBoxLayout()
        top.addLayout(self.art_holder)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.song = label("No Track Loaded", "card-title", elide=True)
        self.meta = label("—", "caps", elide=True)
        texts.addWidget(self.song)
        texts.addWidget(self.meta)
        top.addLayout(texts, 1)
        top.addWidget(label("PYQTGRAPH LIVE", "chip-mono"), 0, Qt.AlignVCenter)
        box.addLayout(top)

        plots = QHBoxLayout()
        plots.setSpacing(24)
        self.waveform = LiveBars("waveform", 20, bar_px=8)
        self.spectrum = LiveBars("spectrum", 11)
        for title, plot in (("TIME-DOMAIN WAVEFORM", self.waveform),
                            ("FFT FREQUENCY SPECTRUM (20 HZ – 16 KHZ)", self.spectrum)):
            frame, inner = card(inner=True, size="lg")
            inner.setSpacing(8)
            inner.addWidget(label(title, "scope-title"))
            plot.setFixedHeight(112)
            inner.addWidget(plot)
            plots.addWidget(frame, 1)
        box.addLayout(plots)
        page.addWidget(live)

        # bottom: Librosa features + crossfade transition
        bottom = QHBoxLayout()
        bottom.setSpacing(24)
        feats, box = card()
        box.setSpacing(16)
        box.addLayout(card_header("Librosa Feature Extraction",
                                  "Acoustic fingerprint used for mood classification"))
        self.feature_readout = AudioFeatureReadout()
        self.tiles = self.feature_readout.tiles  # preserve existing UI/test API
        box.addWidget(self.feature_readout)
        bottom.addWidget(feats, 1, Qt.AlignTop)

        fade, box = card()
        box.setSpacing(16)
        self.overlap = label("4.0s Overlap", "accent")
        self.transition = label("Queue is empty", "card-sub", elide=True)
        head = card_header("Crossfade Transition", right=self.overlap)
        head.itemAt(0).layout().addWidget(self.transition)
        box.addLayout(head)
        frame, inner = card(inner=True, size="lg")
        inner.setSpacing(4)
        self.curve = CrossfadeCurve()
        self.curve.setFixedHeight(96)
        inner.addWidget(self.curve)
        decks = QHBoxLayout()
        decks.addWidget(label("Deck A: Fade Out", "caps"))
        decks.addStretch()
        decks.addWidget(label("Deck B: Fade In", "caps"))
        inner.addLayout(decks)
        box.addWidget(frame)
        bottom.addWidget(fade, 1, Qt.AlignTop)
        page.addLayout(bottom)
        page.addStretch(1)

        # player -> page
        player.audio_buffer.connect(self._on_buffer)
        player.track_changed.connect(self._show_track)
        player.position_changed.connect(lambda _: self._show_meta())
        player.queue_changed.connect(lambda _: self._show_transition())
        player.crossfade_progress.connect(self.curve.show_progress)
        self._show_track(player.current_track)
        event_bus.theme_changed.connect(self.apply_theme)
        self.apply_theme(current_palette().mood)

    def apply_theme(self, mood):
        p = THEMES[mood]
        self.setStyleSheet(themed_qss(p))
        self.waveform.apply_palette(p)
        self.spectrum.apply_palette(p)
        self.curve.apply_palette(p)
        refresh_icons(self, p)

    def closeEvent(self, event) -> None:
        self.waveform._timer.stop()
        self.spectrum._timer.stop()
        super().closeEvent(event)

    # ---------------------------------------------------------------- updates
    def _on_buffer(self, samples: np.ndarray, rate: int) -> None:
        if samples is not None and len(samples) >= 64 and rate > 0:
            self.rate = rate
            self.waveform.feed(samples, rate)
            self.spectrum.feed(samples, rate)

    def _show_track(self, track) -> None:
        while self.art_holder.count():
            w = self.art_holder.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.art_holder.addWidget(cover(track, 48, radius=12))
        self.waveform.reset()
        self.spectrum.reset()
        self.curve.show_progress(0.0)
        self.analyze_btn.setEnabled(self.analyzer is not None and track is not None)
        if track is None:
            self.song.setText("No Track Loaded")
            self._show_features(None)
        else:
            self.song.setText(f"{track.title} — {track.artist}")
            self._show_features(track.features)
        self._show_meta()
        self._show_transition()

    def _show_meta(self) -> None:
        track = self.player.current_track
        if not track:
            self.meta.setText("—  ·  00:00 / 00:00")
            return
        kind = Path(track.file_path).suffix.lstrip(".").upper() or "AUDIO"
        dur = self.player.duration or track.duration_sec
        self.meta.setText(f"{self.rate / 1000:.1f} kHz  ·  {kind}  ·  "
                          f"{time_text(self.player.position)} / {time_text(dur)}")

    def _show_transition(self) -> None:
        current, upcoming = self.player.current_track, self.player.up_next
        seconds = self.player.crossfader.duration_ms / 1000
        self.overlap.setText(f"{seconds:.1f}s Overlap" if seconds else "Crossfade Off")
        if current:
            nxt = upcoming[0].title if upcoming else "End of queue"
            self.transition.setText(f"{current.title} → {nxt}")
        else:
            self.transition.setText("Queue is empty")

    def _show_features(self, features) -> None:
        self.feature_readout.set_features(features)

    def reanalyze(self) -> None:
        """Run Member 4's analyzer on the current file and refresh the tiles."""
        track = self.player.current_track
        if not (track and self.analyzer):
            return
        try:
            track.features = self.analyzer.analyze(track.file_path)
        except Exception:
            return
        self._show_features(track.features)


if __name__ == "__main__":
    from core.audio_player import AudioPlayer, sample_tracks
    from shared.mocks import MockAudioAnalyzer

    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    player = AudioPlayer(sample_tracks())
    page = VisualizerPage(player, MockAudioAnalyzer())
    page.setWindowTitle("Moodify - Audio Analysis & Visualizer")
    page.resize(1280, 959)
    page.show()
    player.play()
    QTimer.singleShot(8000, player.next)          # shows a crossfade after 8 seconds
    app.aboutToQuit.connect(player.shutdown)
    sys.exit(app.exec())