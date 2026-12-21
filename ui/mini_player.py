# Moodify — shared mini player (Member 4 integration)
"""Single persistent transport widget for the main window's existing player.
No camera, database, or second playback engine is created here.
"""
from __future__ import annotations

import re
from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QFrame, QVBoxLayout, QHBoxLayout,
    QSizePolicy, QSlider, QStyle,
)
from core.theme_manager import THEMES
from shared.event_bus import event_bus
from shared.models import MoodState, PlaybackState

PARCHMENT = "#FCF9F0"
SURFACE = "#F6F4EB"
SURFACE_ALT = "#F0EEE5"
OLIVE = "#2C412A"
INK = "#1D1B18"
MUTED = "#6F6E6B"
BRASS = "#BF8D3F"
TANGERINE = "#C7793D"
BORDER = "#E3E3DA"
PLUM = "#6B4A5E"

# Additional theme colors (input fields and disabled states).
FIELD = "#FFFDF8"
DISABLED_BG = "#DDD9CB"
DISABLED_TEXT = "#5F5E5A"


def shared_theme_colors(palette):
    """Adapt the shared theme palette to this page's existing design roles."""
    def color(names, fallback):
        for name in names:
            value = getattr(palette, name, None)
            if value is not None:
                candidate = QColor(value)
                if candidate.isValid():
                    return candidate.name()
        return fallback

    alt = color(("surface_alt",), SURFACE_ALT)
    bg = color(("background", "bg", "base", "window", "parchment"), alt)
    surface = color(("surface", "card", "panel"), alt)
    accent = color(("accent",), OLIVE)
    secondary = color(("secondary",), BRASS)
    border = color(("border",), BORDER)
    muted = color(("muted",), MUTED)
    ink = color(("text", "ink", "foreground", "fg", "text_primary"), INK)

    def contrast_on(value):
        # WCAG relative luminance: pick whichever of black/white is more legible.
        c = QColor(value)
        def linear(v):
            return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        lum = sum(w * linear(v) for w, v in zip(
            (0.2126, 0.7152, 0.0722), (c.redF(), c.greenF(), c.blueF())))
        return "#000000" if lum > 0.179 else "#FFFFFF"

    # The original olive was used as both an accent background and a text color.
    # Keep text on neutral surfaces readable, and use contrast text on accents.
    on_accent = contrast_on(accent)
    return {
        PARCHMENT: bg, SURFACE: surface, SURFACE_ALT: alt, OLIVE: accent,
        INK: ink, MUTED: muted, BRASS: secondary, BORDER: border,
        FIELD: color(("field", "input_bg"), surface),
        DISABLED_BG: alt, DISABLED_TEXT: muted,
        "#405D3D": accent, "#E8DFC8": alt, "#CFCBBD": border,
        "#E6CDB2": on_accent, "#F6E7C1": on_accent,
        "#FFFFFF": on_accent,
    }, on_accent


def themed_stylesheet(style, colors, on_accent):
    # Replace from the original style in one pass; do not recolor already
    # recolored styles. Distinguish text on accents from page backgrounds.
    # Also replace colors in border declarations and other multi-token values.
    # All replacements are made against the original block to prevent cascades.
    def recolor_block(match):
        block = match.group(0)
        on_solid = bool(re.search(
            r"background(?:-color)?\s*:\s*(?:#2C412A|#405D3D)\s*;", block, re.I))
        def repl(m):
            value = m.group(0).upper()
            prefix = block[:m.start()]
            if re.search(r"(?<![\w-])color\s*:\s*$", prefix, re.I):
                if on_solid or value == PARCHMENT:
                    return on_accent
                if value == OLIVE:
                    return colors[INK]
            return colors.get(value, value)
        return re.sub(r"#[0-9a-fA-F]{6}\b", repl, block)

    if "{" not in style:
        return recolor_block(re.match(r"[\s\S]*", style))
    return re.sub(r"\{[^{}]*\}", recolor_block, style)


def make_label(text, size=12, bold=False, color=INK, parent=None):
    label = QLabel(text, parent)
    label.setStyleSheet(
        f"""
        color: {color};
        font-size: {size}px;
        font-weight: {'bold' if bold else 'normal'};
        background: transparent;
        border: none;
        """
    )
    return label


def make_card():
    card = QFrame()
    card.setObjectName("RetroCard")
    card.setStyleSheet(
        f"""
        QFrame#RetroCard {{
            background-color: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 12px;
        }}
        """
    )
    return card


def make_button(text, primary=False):
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setMinimumHeight(34)

    if primary:
        button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {OLIVE};
                color: {PARCHMENT};
                border: 1px solid {OLIVE};
                border-radius: 18px;
                padding: 7px 17px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #405D3D;
            }}
            QPushButton:disabled {{
                background-color: {DISABLED_BG};
                color: {DISABLED_TEXT};
                border: 1px solid {BORDER};
            }}
            """
        )
    else:
        button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {SURFACE};
                color: {INK};
                border: 1px solid {BORDER};
                border-radius: 18px;
                padding: 7px 15px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {SURFACE_ALT};
                border: 1px solid {BRASS};
            }}
            QPushButton:disabled {{
                background-color: {SURFACE_ALT};
                color: {DISABLED_TEXT};
                border: 1px solid {BORDER};
            }}
            """
        )

    return button


def make_pill(text, background=SURFACE_ALT, color=OLIVE):
    pill = QLabel(text)
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setStyleSheet(
        f"""
        QLabel {{
            background-color: {background};
            color: {color};
            border: 1px solid {BORDER};
            border-radius: 10px;
            padding: 5px 9px;
            font-size: 9px;
            font-weight: bold;
        }}
        """
    )
    return pill


class MiniSeekSlider(QSlider):
    """Click anywhere or drag; hold sliderDown until the release commits seek."""

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(22)

    def _value_at(self, x):
        # Allow for the 14px handle so the full audio range is reachable.
        span = max(1, self.width() - 14)
        offset = max(0, min(span, round(x - 7)))
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), offset, span)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > self.minimum():
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown() and event.buttons() & Qt.MouseButton.LeftButton:
            self.setSliderPosition(self._value_at(event.position().x()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self.setSliderPosition(self._value_at(event.position().x()))
            self.setSliderDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class GlobalMiniPlayer(QWidget):
    """Footer bound to the existing shared player; stays outside the page stack."""

    def __init__(self, player, theme_manager=None, parent=None):
        super().__init__(parent)
        self.player = player
        self.theme_manager = theme_manager
        self._mini_connections = []
        self.setObjectName("GlobalMiniPlayer")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 4, 16, 10)
        outer.setSpacing(0)
        self.mini_player = self.build_mini_player()
        outer.addWidget(self.mini_player)
        self._connect_mini_player()
        event_bus.theme_changed.connect(self.on_theme_changed)
        self._apply_theme(getattr(theme_manager, "palette", THEMES[MoodState.CALM]))

    def _apply_theme(self, palette):
        colors, on_accent = shared_theme_colors(palette)
        for widget in [self.mini_player, *self.mini_player.findChildren(QWidget)]:
            original = widget.property("globalMiniOriginalStyle")
            if original is None:
                original = widget.styleSheet()
                if not original:
                    continue
                widget.setProperty("globalMiniOriginalStyle", original)
            widget.setStyleSheet(themed_stylesheet(original, colors, on_accent))

    @Slot(object)
    def on_theme_changed(self, mood):
        if mood in THEMES:
            self._apply_theme(THEMES[mood])

    def showEvent(self, event):
        super().showEvent(event)
        if self.theme_manager is not None:
            self._apply_theme(self.theme_manager.palette)
        self._refresh_mini_player()

    def closeEvent(self, event):
        for signal, slot in [*self._mini_connections,
                             (event_bus.theme_changed, self.on_theme_changed)]:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._mini_connections.clear()
        super().closeEvent(event)

    def build_mini_player(self):
        card = make_card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 8, 14, 10)
        layout.setSpacing(5)

        head = QHBoxLayout()
        head.setSpacing(10)
        disc = make_pill("♫", OLIVE, PARCHMENT)
        head.addWidget(disc)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.mini_title = make_label("No track loaded", 12, True)
        self.mini_artist = make_label("Select a mood or song to start", 10, False, MUTED)
        for label in (self.mini_title, self.mini_artist):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            info.addWidget(label)
        head.addLayout(info, 1)
        self.mini_status = make_pill("STOPPED", SURFACE_ALT, OLIVE)
        head.addWidget(self.mini_status)
        layout.addLayout(head)

        timeline = QHBoxLayout()
        timeline.setSpacing(8)
        self.mini_elapsed = make_label("00:00", 10, False, MUTED)
        self.mini_total = make_label("00:00", 10, False, MUTED)
        self.mini_seek = MiniSeekSlider()
        self.mini_seek.setRange(0, 0)
        self.mini_seek.setSingleStep(1000)
        self.mini_seek.setPageStep(5000)
        self.mini_seek.setToolTip("Seek through the current track")
        self.mini_seek.sliderMoved.connect(self._preview_mini_seek)
        self.mini_seek.valueChanged.connect(self._mini_seek_changed)
        self.mini_seek.sliderReleased.connect(self._commit_mini_seek)
        timeline.addWidget(self.mini_elapsed)
        timeline.addWidget(self.mini_seek, 1)
        timeline.addWidget(self.mini_total)
        layout.addLayout(timeline)

        controls = QHBoxLayout()
        controls.setSpacing(5)
        self.mini_shuffle = make_button("Shuffle: Off")
        self.mini_previous = make_button("Previous")
        self.mini_play = make_button("▶ Play", True)
        self.mini_stop = make_button("■ Stop")
        self.mini_next = make_button("Next")
        self.mini_repeat = make_button("Repeat: Off")
        self.mini_mute = make_button("Mute")
        buttons = (self.mini_shuffle, self.mini_previous, self.mini_play,
                   self.mini_stop, self.mini_next, self.mini_repeat, self.mini_mute)
        actions = ("shuffle", "previous", "toggle", "stop", "next", "cycle_repeat", "toggle_mute")
        for button, action in zip(buttons, actions):
            # Compact buttons retain the original theme-aware styles.
            button.setStyleSheet(button.styleSheet().replace("7px 15px", "5px 8px")
                                 .replace("7px 17px", "5px 10px"))
            button.setMinimumHeight(30)
            button.clicked.connect(lambda checked=False, a=action: self._mini_action(a))
        for button in buttons[:-1]:
            controls.addWidget(button)
        controls.addStretch(1)
        controls.addWidget(self.mini_mute)
        self.mini_volume = QSlider(Qt.Orientation.Horizontal)
        self.mini_volume.setRange(0, 100)
        self.mini_volume.setMaximumWidth(105)
        self.mini_volume.setMinimumWidth(45)
        self.mini_volume.setToolTip("Volume")
        self.mini_volume.valueChanged.connect(self._set_mini_volume)
        self.mini_volume_text = make_label("--%", 10, True, MUTED)
        controls.addWidget(self.mini_volume)
        controls.addWidget(self.mini_volume_text)
        layout.addLayout(controls)

        slider_style = f"""
            QSlider::groove:horizontal {{
                height: 6px; background: {BORDER}; border-radius: 3px;
            }}
            QSlider::sub-page:horizontal {{
                background: {OLIVE}; border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                width: 12px; height: 12px; margin: -4px 0;
                background: {OLIVE}; border: 1px solid {OLIVE}; border-radius: 6px;
            }}
            QSlider::handle:horizontal:disabled {{
                background: {DISABLED_BG}; border-color: {BORDER};
            }}
        """
        self.mini_seek.setStyleSheet(slider_style)
        self.mini_volume.setStyleSheet(slider_style)
        self.mini_repeat.setToolTip("Cycle repeat: Off → One → All")
        self.mini_shuffle.setToolTip("Shuffle the current queue")
        return card

    def _connect_mini_player(self):
        if self.player is not None:
            for name in ("track_changed", "state_changed", "queue_changed",
                         "repeat_changed", "shuffle_changed", "volume_changed", "muted_changed"):
                signal = getattr(self.player, name, None)
                if signal is not None:
                    signal.connect(self._refresh_mini_player)
                    self._mini_connections.append((signal, self._refresh_mini_player))
            for name, slot in (("position_changed", self._on_mini_position),
                               ("duration_changed", self._on_mini_duration)):
                signal = getattr(self.player, name, None)
                if signal is not None:
                    signal.connect(slot)
                    self._mini_connections.append((signal, slot))
            # The frozen Player protocol also has a bus-based mock provider.
            for name, signal in (("track_changed", event_bus.track_selected),
                                 ("state_changed", event_bus.playback_state_changed)):
                if getattr(self.player, name, None) is None:
                    signal.connect(self._refresh_mini_player)
                    self._mini_connections.append((signal, self._refresh_mini_player))
        self._refresh_mini_player()

    @staticmethod
    def _mini_time(seconds):
        seconds = max(0, int(seconds or 0))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    @staticmethod
    def _mini_slider_value(slider, value, maximum=None):
        # Programmatic updates must never call seek/set_volume again.
        blocked = slider.blockSignals(True)
        try:
            if maximum is not None:
                slider.setRange(0, max(0, int(maximum)))
            slider.setValue(int(value))
        finally:
            slider.blockSignals(blocked)

    def _refresh_mini_player(self, *_):
        player = self.player
        track = getattr(player, "current_track", None)
        queue = getattr(player, "queue", []) or []
        state = getattr(player, "state", PlaybackState.STOPPED)
        self.mini_title.setText((track.title or "Unknown title") if track else "No track loaded")
        self.mini_artist.setText((track.artist or "Unknown artist") if track else
                                 ("Select a mood or song to start" if player is not None else
                                  "Audio player is not connected"))
        playing = state is PlaybackState.PLAYING
        paused = state is PlaybackState.PAUSED
        self.mini_status.setText("PLAYING" if playing else "PAUSED" if paused else "STOPPED")
        self.mini_play.setText("Ⅱ Pause" if playing else "▶ Resume" if paused else "▶ Play")
        repeat = getattr(player, "repeat", "off")
        self.mini_repeat.setText("Repeat: " + {"off": "Off", "one": "One", "all": "All"}.get(repeat, "Off"))
        self.mini_shuffle.setText("Shuffle: On" if getattr(player, "shuffle", False) else "Shuffle: Off")
        muted = bool(getattr(player, "muted", False))
        self.mini_mute.setText("Unmute" if muted else "Mute")
        volume = max(0, min(100, int(getattr(player, "volume", 0))))
        self.mini_volume_text.setText(f"{volume}%" if player is not None else "--%")
        if not self.mini_volume.isSliderDown():
            self._mini_slider_value(self.mini_volume, volume)
        available = bool(track is not None or queue)
        self.mini_play.setEnabled(player is not None and available)
        self.mini_stop.setEnabled(player is not None and (playing or paused))
        self.mini_previous.setEnabled(len(queue) > 1 or track is not None)
        self.mini_next.setEnabled(len(queue) > 1)
        self.mini_shuffle.setEnabled(len(queue) > 1 and callable(getattr(player, "set_shuffle", None)))
        self.mini_repeat.setEnabled(available and callable(getattr(player, "cycle_repeat", None)))
        self.mini_mute.setEnabled(callable(getattr(player, "toggle_mute", None)))
        self.mini_volume.setEnabled(callable(getattr(player, "set_volume", None)))
        self._refresh_mini_position()

    def _on_mini_position(self, seconds):
        self._refresh_mini_position(position=seconds)

    def _on_mini_duration(self, seconds):
        self._refresh_mini_position(duration=seconds)

    def _refresh_mini_position(self, *, position=None, duration=None):
        player = self.player
        track = getattr(player, "current_track", None)
        if duration is None:
            duration = getattr(player, "duration", 0)
        duration = max(0.0, float(duration or getattr(track, "duration_sec", 0) or 0)) if track else 0.0
        if position is None:
            position = getattr(player, "position", 0)
        position = min(duration, max(0.0, float(position or 0))) if track else 0.0
        self.mini_total.setText(self._mini_time(duration))
        self.mini_seek.setEnabled(track is not None and duration > 0 and callable(getattr(player, "seek", None)))
        if not self.mini_seek.isSliderDown() or track is None:
            self._mini_slider_value(self.mini_seek, round(position * 1000), round(duration * 1000))
            self.mini_elapsed.setText(self._mini_time(position))

    def _preview_mini_seek(self, milliseconds):
        self.mini_elapsed.setText(self._mini_time(milliseconds / 1000))

    def _mini_seek_changed(self, milliseconds):
        # Keyboard changes commit immediately; dragging only previews.
        self._preview_mini_seek(milliseconds)
        if not self.mini_seek.isSliderDown():
            self._seek_mini_player(milliseconds)

    def _commit_mini_seek(self):
        self._seek_mini_player(self.mini_seek.sliderPosition())

    def _seek_mini_player(self, milliseconds):
        if self.player is not None and self.mini_seek.isEnabled():
            self._preview_mini_seek(milliseconds)
            self.player.seek(milliseconds / 1000)

    def _set_mini_volume(self, value):
        if self.player is not None:
            self.player.set_volume(value)
            self.mini_volume_text.setText(f"{value}%")

    def _mini_action(self, action):
        if self.player is None:
            return
        try:
            if action == "shuffle":
                self.player.set_shuffle(not self.player.shuffle)
            else:
                getattr(self.player, action)()
        except Exception as error:
            print(f"[MOOD MINI PLAYER] {error}")
            self._refresh_mini_player()
            self.mini_status.setText("PLAYER ERROR")
            return
        self._refresh_mini_player()