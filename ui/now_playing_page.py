# Moodify Team Assignment
# ========================================
# Owner: Member 3
# Branch: member-3-player-visualizer
# Task: Turntable Player, Crossfade & Audio Visualizer
# Responsibility: Now playing page with spinning vinyl and transport controls.
# ========================================

"""Now Playing page, built from the Figma design:

    left    Active Mood card + Audio Analysis tiles (Tempo, Valence, Energy, Crossfade)
    middle  spinning vinyl + brass tonearm, song title, live PyQtGraph bars
            (Waveform / Spectrum), seek bar and transport controls
    right   Up Next queue, Browse Full Crate, Save Playlist

Keyboard: Space play/pause, Left/Right seek 5 s, Up/Down volume, M mute.
Run from the project root:  python -m ui.now_playing_page
"""
from __future__ import annotations

import sys

import qtawesome as qta
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QInputDialog,
    QPushButton, QSizePolicy, QSlider, QStyle, QVBoxLayout, QWidget,
)

from config import QSS_TOKENS_PATH
from shared.event_bus import event_bus
from core.theme_manager import THEMES
from shared.models import MoodState, PlaybackState
from ui.audio_feature_widgets import AudioFeatureReadout
from ui.visualizer_page import (
    OLIVE, PAGE_QSS, current_palette, themed_qss, refresh_icons, LiveBars, card, card_header, cover, label, load_fonts,
    page_header, pill_button, stat_tile, time_text, wrap_scroll,
)

INK, BRASS, CREAM = QColor("#1D1B18"), QColor("#C88A2B"), QColor("#FCF9EF")
UP_NEXT_ROWS = 4                       # current song + the next 3, like the design

# theme names from the Dynamic Mood Themes design (Member 1 applies the colors)
THEME_TEXT = {MoodState.CALM: "Warm Parchment & Studio Olive",
              MoodState.HAPPY: "Sunlit Cream & Burnt Tangerine",
              MoodState.ENERGETIC: "Antique Brass & Deep Copper",
              MoodState.SAD: "Vintage Plum & Muted Linen"}

SEEK_QSS = f"""
QSlider#SeekBar {{ min-height: 12px; max-height: 12px; }}
QSlider#SeekBar::groove:horizontal {{ height: 8px; background: #E4E3D9; border-radius: 4px; }}
QSlider#SeekBar::sub-page:horizontal {{ background: {OLIVE}; border-radius: 4px; }}
QSlider#SeekBar::handle:horizontal {{ width: 0px; margin: 0; border: none; }}
"""


class SeekBar(QSlider):
    """Thick progress bar from the design. Click or drag anywhere to seek."""

    def __init__(self) -> None:
        super().__init__(Qt.Horizontal)
        self.setObjectName("SeekBar")
        self.setCursor(Qt.PointingHandCursor)

    def _value_at(self, x: float) -> int:
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), int(x), max(1, self.width()))

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self.maximum() <= self.minimum():
            return
        value = self._value_at(event.position().x())
        self.setValue(value)
        self.sliderPressed.emit()
        self.sliderMoved.emit(value)

    def mouseMoveEvent(self, event) -> None:
        if not (event.buttons() & Qt.LeftButton) or self.maximum() <= self.minimum():
            return
        value = self._value_at(event.position().x())
        self.setValue(value)
        self.sliderMoved.emit(value)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self.maximum() <= self.minimum():
            return
        self.setValue(self._value_at(event.position().x()))
        self.sliderReleased.emit()


class VinylWidget(QWidget):
    """Turntable drawn with QPainter. The record spins at 33 1/3 RPM while playing
    (with motor inertia), and the tonearm moves from the outer groove to the label
    as the song plays."""

    DEG_PER_SEC = 200.0                       # 33.33 RPM = 200 degrees per second
    ARM_REST, ARM_START, ARM_END = -6.0, 0.0, 18.0

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self.setMaximumSize(320, 320)
        policy = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.angle = 0.0
        self.speed = 0.0                      # 0..1
        self.playing = False
        self.progress = 0.0                   # 0..1 position in the song
        self.arm = self.ARM_REST
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(16)                 # about 60 fps

    def sizeHint(self) -> QSize:
        return QSize(320, 320)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return max(200, min(320, width))

    def _animate(self) -> None:
        self.speed += ((1.0 if self.playing else 0.0) - self.speed) * 0.06
        self.angle = (self.angle + self.DEG_PER_SEC * self.speed * 0.016) % 360
        target = (self.ARM_START + (self.ARM_END - self.ARM_START) * self.progress
                  if self.playing or self.progress > 0 else self.ARM_REST)
        moving = abs(target - self.arm) > 0.01
        self.arm += (target - self.arm) * 0.08
        if self.speed > 0.001 or moving:
            self.update()

    def paintEvent(self, event) -> None:
        palette = current_palette()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        p.translate((self.width() - side) / 2, (self.height() - side) / 2)
        p.scale(side / 320, side / 320)                     # draw on Figma's 320 x 320 canvas

        p.setPen(QPen(QColor(palette.border), 1.0))
        p.setBrush(QColor(palette.surface_alt))
        p.drawRoundedRect(QRectF(0.5, 0.5, 319, 319), 20, 20)

        center = QPointF(160, 160)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 26))                     # soft shadow
        p.drawEllipse(center + QPointF(0, 4), 120, 120)
        p.save()
        p.translate(center)
        p.rotate(self.angle)
        p.setPen(QPen(QColor("#30312A"), 4.0))
        p.setBrush(INK)
        p.drawEllipse(QPointF(0, 0), 118, 118)
        p.setBrush(Qt.NoBrush)
        for r, alpha in ((106, 76), (90, 64), (74, 51)):    # grooves (#737970)
            p.setPen(QPen(QColor(115, 121, 112, alpha), 1.0))
            p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(QPen(QColor(255, 255, 255, 14), 1.0))      # subtle sheen to show spinning
        p.drawLine(QPointF(0, -52), QPointF(0, -112))
        p.setPen(QPen(QColor(palette.secondary), 2.0))                          # brass label ring (96 px)
        p.setBrush(QColor("#1D1B18"))
        p.drawEllipse(QPointF(0, 0), 47, 47)
        p.setPen(QPen(QColor(palette.accent), 1.0))
        p.setBrush(QColor(palette.surface))
        p.drawEllipse(QPointF(0, 0), 6, 6)                  # spindle (12 px)
        p.restore()

        pivot = QPointF(287.2, 31.2)                        # Figma tonearm geometry
        p.setPen(QPen(QColor(palette.accent), 1.6))
        p.setBrush(QColor(palette.secondary))
        p.drawEllipse(pivot, 11.2, 11.2)
        p.setPen(Qt.NoPen)
        p.setBrush(INK)
        p.drawEllipse(pivot, 4.0, 4.0)
        p.save()
        p.translate(pivot)
        p.rotate(self.arm)
        arm = QPainterPath(QPointF(0, 0))
        arm.lineTo(QPointF(-4.8, 96.8))
        arm.lineTo(QPointF(-24.0, 128.8))
        p.setPen(QPen(QColor(palette.accent), 4.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(arm)
        p.setPen(QPen(QColor(palette.secondary), 1.2))
        p.setBrush(INK)
        p.save()
        p.translate(-26.4, 134.0)
        p.rotate(24)
        p.drawRoundedRect(QRectF(-4.5, -8.5, 9, 17), 2.2, 2.2)  # headshell
        p.restore()
        p.restore()


class NowPlayingPage(QWidget):
    browse_requested = Signal()          # "Browse Full Crate" -> main window opens the Library
    rescan_requested = Signal()          # "Re-Scan Mood" -> Member 2's mood sensor

    def __init__(self, player, repo=None, parent=None) -> None:
        super().__init__(parent)
        load_fonts()
        self.player = player                     # AudioPlayer
        self.repo = repo                         # any TrackRepository (for Save Playlist)
        self._dragging = False
        self.setMinimumSize(780, 560)
        self.setStyleSheet(themed_qss(current_palette()) + SEEK_QSS.replace(OLIVE, current_palette().accent).replace("#E4E3D9", current_palette().border))

        _, page = wrap_scroll(self)
        rescan = pill_button("Re-Scan Mood", "mdi6.emoticon-happy-outline")
        rescan.clicked.connect(self.rescan_requested)
        page.addLayout(page_header(
            "Now Playing",
            "QtMultimedia turntable deck with real-time Librosa waveform and spectrum analysis.",
            [rescan]))

        columns = QHBoxLayout()
        columns.setSpacing(24)
        columns.addLayout(self._left_column(), 286)
        columns.addWidget(self._deck_card(), 493, Qt.AlignTop)
        columns.addLayout(self._queue_column(), 389)
        page.addLayout(columns)
        page.addStretch(1)

        # player -> page
        player.track_changed.connect(self._show_track)
        player.state_changed.connect(self._show_state)
        player.position_changed.connect(self._show_position)
        player.duration_changed.connect(self._show_duration)
        player.queue_changed.connect(lambda _: self._fill_queue())
        player.shuffle_changed.connect(self._show_shuffle)
        player.repeat_changed.connect(self._show_repeat)
        player.audio_buffer.connect(self.bars.feed)
        event_bus.mood_detected.connect(self._on_mood_detected)

        # keyboard shortcuts (the design has no volume slider)
        for key, action in (("Space", player.toggle), ("M", player.toggle_mute),
                            ("Up", lambda: player.change_volume(10)),
                            ("Down", lambda: player.change_volume(-10)),
                            ("Right", lambda: player.seek(player.position + 5)),
                            ("Left", lambda: player.seek(player.position - 5))):
            QShortcut(QKeySequence(key), self, activated=action)

        self._show_track(player.current_track)
        self._show_state(player.state)
        self._show_shuffle(player.shuffle)
        self._show_repeat(player.repeat)
        event_bus.theme_changed.connect(self.apply_theme)
        self.apply_theme(current_palette().mood)

    def apply_theme(self, mood):
        p = THEMES[mood]
        self.setStyleSheet(themed_qss(p) + SEEK_QSS.replace(OLIVE, p.accent).replace("#E4E3D9", p.border))
        self.bars.apply_palette(p)
        self.vinyl.update()
        refresh_icons(self, p)
        self.play_btn.setIcon(qta.icon("ph.pause" if self.player.state is PlaybackState.PLAYING else "mdi6.play-outline", color=p.on_accent))
        self._show_shuffle(self.player.shuffle)
        self._show_repeat(self.player.repeat)

    def closeEvent(self, event) -> None:
        self.vinyl._timer.stop()
        self.bars._timer.stop()
        try:
            event_bus.mood_detected.disconnect(self._on_mood_detected)
        except RuntimeError:
            pass
        super().closeEvent(event)

    # ------------------------------------------------------------- layout
    def _left_column(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setSpacing(24)
        mood, box = card()
        box.setSpacing(16)
        self.mood_chip = label("Calm", "chip")
        box.addLayout(card_header("Active Mood", "Gramophone Sensor", self.mood_chip))
        self.mood_text = label("", "card-sub")
        self.mood_text.setWordWrap(True)
        box.addWidget(self.mood_text)
        column.addWidget(mood)

        analysis, box = card()
        box.setSpacing(16)
        box.addLayout(card_header("Audio Analysis", "Librosa Feature Extraction"))
        self.feature_readout = AudioFeatureReadout(compact=True)
        self.tiles = self.feature_readout.tiles  # preserve existing UI/test API
        box.addWidget(self.feature_readout)
        column.addWidget(analysis)
        column.addStretch()
        self._show_mood(MoodState.CALM)
        return column

    def _deck_card(self) -> QFrame:
        deck, box = card(size="lg")
        box.setSpacing(0)
        self.vinyl = VinylWidget()
        box.addWidget(self.vinyl, 0, Qt.AlignHCenter)
        box.addSpacing(16)
        self.title = label("No Track Loaded", "song", elide=True)
        self.title.setAlignment(Qt.AlignCenter)
        self.subtitle = label("Select a track to play", "card-sub", elide=True)
        self.subtitle.setAlignment(Qt.AlignCenter)
        box.addWidget(self.title)
        box.addSpacing(4)
        box.addWidget(self.subtitle)
        box.addSpacing(16)

        row = QHBoxLayout()                              # visualizer header + toggle
        row.addWidget(label("PYQTGRAPH VISUALIZER", "scope-title"))
        row.addStretch()
        segments = QFrame()
        segments.setObjectName("Segments")
        segments.setFixedHeight(34)
        seg_row = QHBoxLayout(segments)
        seg_row.setContentsMargins(4, 4, 4, 4)
        seg_row.setSpacing(4)
        group = QButtonGroup(self)
        for mode in ("Waveform", "Spectrum"):
            button = QPushButton(mode)
            button.setProperty("segment", True)
            button.setCheckable(True)
            button.setChecked(mode == "Waveform")
            button.setFixedHeight(24)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, m=mode.lower(): self.bars.set_mode(m))
            group.addButton(button)
            seg_row.addWidget(button)
        row.addWidget(segments)
        box.addLayout(row)
        box.addSpacing(8)
        frame, inner = card(inner=True)
        frame.setFixedHeight(64)
        inner.setContentsMargins(16, 7, 16, 7)
        self.bars = LiveBars("waveform", 20, bar_px=8)
        self.bars.setFixedHeight(48)
        inner.addWidget(self.bars)
        box.addWidget(frame)
        box.addSpacing(16)

        times = QHBoxLayout()                            # seek bar
        self.elapsed, self.total = label("00:00", "caps"), label("00:00", "caps")
        times.addWidget(self.elapsed)
        times.addStretch()
        times.addWidget(self.total)
        box.addLayout(times)
        box.addSpacing(8)
        self.seek = SeekBar()
        self.seek.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        self.seek.sliderMoved.connect(lambda ms: self.elapsed.setText(time_text(ms / 1000)))
        self.seek.sliderReleased.connect(self._seek_released)
        box.addWidget(self.seek)
        box.addSpacing(12)

        controls = QHBoxLayout()                         # transport
        controls.setSpacing(16)
        controls.addStretch()
        self.shuffle_btn = self._round("mdi6.shuffle-variant", lambda: self.player.set_shuffle(
            not self.player.shuffle), size="sm", checkable=True)
        self.prev_btn = self._round("mdi6.skip-previous-outline", self.player.previous, size="md")
        self.play_btn = self._round("mdi6.play-outline", self.player.toggle, size="big")
        self.next_btn = self._round("mdi6.skip-next-outline", self.player.next, size="md")
        self.repeat_btn = self._round("mdi6.repeat", self.player.cycle_repeat,
                                      size="sm", checkable=True)
        for button in (self.shuffle_btn, self.prev_btn, self.play_btn, self.next_btn,
                       self.repeat_btn):
            controls.addWidget(button, 0, Qt.AlignVCenter)
        controls.addStretch()
        box.addLayout(controls)
        return deck

    def _queue_column(self) -> QVBoxLayout:
        column = QVBoxLayout()
        queue, box = card()
        box.setSpacing(16)
        self.queue_total = label("00:00 TOTAL", "caps")
        self.queue_title = label("Up Next", "card-title", elide=True)
        self.queue_sub = label("", "card-sub", elide=True)
        head = QHBoxLayout()
        head.setSpacing(8)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(self.queue_title)
        texts.addWidget(self.queue_sub)
        head.addLayout(texts, 1)
        head.addWidget(self.queue_total, 0, Qt.AlignTop)
        box.addLayout(head)

        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        box.addLayout(self.rows)

        line = QFrame()
        line.setFixedHeight(1)
        line.setProperty("divider", True)
        box.addWidget(line)
        footer = QHBoxLayout()
        browse = QPushButton("Browse Full Crate")
        browse.setProperty("link", True)
        browse.setCursor(Qt.PointingHandCursor)
        browse.clicked.connect(self.browse_requested)
        self.save_btn = pill_button("Save Playlist", small=True)
        self.save_btn.clicked.connect(self.save_playlist)
        self.save_btn.setEnabled(self.repo is not None and bool(self.player.queue))
        footer.addWidget(browse)
        footer.addStretch()
        footer.addWidget(self.save_btn)
        box.addLayout(footer)
        column.addWidget(queue)
        column.addStretch()
        return column

    def _round(self, icon: str, slot, size: str = "sm", checkable: bool = False) -> QPushButton:
        button = QPushButton()
        button.setProperty("round", size)
        button.setCheckable(checkable)
        button.setCursor(Qt.PointingHandCursor)
        px = 22 if size == "big" else (18 if size == "md" else 15)
        button.setProperty("themeIcon", icon)
        p = current_palette()
        color = p.on_accent if size == "big" else p.ink
        button.setIcon(qta.icon(icon, color=color))
        button.setIconSize(QSize(px, px))
        button.clicked.connect(lambda *_: slot())
        return button

    # ------------------------------------------------------------ updates
    def _on_mood_detected(self, reading) -> None:
        if reading and getattr(reading, "mood", None):
            self._show_mood(reading.mood)

    def _show_mood(self, mood: MoodState) -> None:
        self.mood_chip.setText(mood.value)
        self.mood_text.setText(f"Dynamic UI theme tuned to {THEME_TEXT[mood]} "
                               "based on your facial expression.")

    def _refresh_feature_readout(self, track) -> None:
        self.feature_readout.set_features(
            track.features if track else None,
            crossfade_seconds=self.player.crossfader.duration_ms / 1000,
        )

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Pick up reanalysis of the same Track in Visualizer and settings changes.
        self._refresh_feature_readout(self.player.current_track)

    def _show_track(self, track) -> None:
        self.bars.reset()
        self._refresh_feature_readout(track)
        if track is None:
            self.title.setText("No Track Loaded")
            self.subtitle.setText("Select a track from the library")
            self.elapsed.setText("00:00")
            self.total.setText("00:00")
            self.seek.setRange(0, 0)
            self.vinyl.progress = 0.0
            self._fill_queue()
            return
        self.title.setText(track.title)
        self.subtitle.setText(f"{track.artist} · {track.album}" if track.album else track.artist)
        if track.mood:
            self._show_mood(track.mood)
        self._fill_queue()

    def _fill_queue(self) -> None:
        while self.rows.count():                         # remove old rows immediately
            w = self.rows.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        queue, index = self.player.queue, max(self.player.index, 0)
        self.save_btn.setEnabled(self.repo is not None and bool(queue))
        if not queue:
            self.queue_title.setText("Up Next")
            self.queue_sub.setText("Queue is empty")
            self.queue_total.setText("00:00 TOTAL")
            empty, box = card(inner=True)
            box.setContentsMargins(12, 16, 12, 16)
            msg = label("No tracks queued yet.", "card-sub")
            msg.setAlignment(Qt.AlignCenter)
            box.addWidget(msg)
            self.rows.addWidget(empty)
            return
        current = self.player.current_track
        mood = current.mood.value if current and current.mood else "Mood"
        seconds = self.player.crossfader.duration_ms / 1000
        self.queue_title.setText(f"Up Next · {mood} Mix")
        self.queue_sub.setText(f"{seconds:.0f}s Crossfade Enabled" if seconds else "Crossfade Off")
        upcoming = queue[index:]
        self.queue_total.setText(f"{time_text(sum(t.duration_sec for t in upcoming))} TOTAL")
        for offset, track in enumerate(upcoming[:UP_NEXT_ROWS]):
            self.rows.addWidget(self._queue_row(track, index + offset, playing=offset == 0))

    def _queue_row(self, track, position: int, playing: bool) -> QFrame:
        row, box = card(inner=True)
        row.setProperty("inner", False)
        row.setProperty("row", True)
        row.setProperty("selected", playing)
        box.setContentsMargins(9, 9, 9, 9)
        row.setCursor(Qt.PointingHandCursor)
        line = QHBoxLayout()
        line.setSpacing(16)
        line.addWidget(cover(track, 40, radius=6))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(label(track.title, "row-title", elide=True))
        detail = "Playing" if playing else (f"{track.features.bpm:.0f} BPM" if track.features else "")
        texts.addWidget(label(f"{track.artist} · {detail}" if detail else track.artist,
                              "card-sub", elide=True))
        line.addLayout(texts, 1)
        line.addWidget(label(time_text(track.duration_sec), "caps-olive" if playing else "caps"))
        box.addLayout(line)
        row.mousePressEvent = lambda event, i=position: (
            self.player.play_index(i) if event.button() == Qt.LeftButton else None)
        return row

    def _show_state(self, state) -> None:
        playing = state is PlaybackState.PLAYING
        self.vinyl.playing = playing
        if state is PlaybackState.STOPPED:
            self.vinyl.progress = 0.0
            self.bars.reset()
        icon = "ph.pause" if playing else "mdi6.play-outline"
        self.play_btn.setIcon(qta.icon(icon, color=current_palette().on_accent))

    def _show_position(self, seconds: float) -> None:
        if not self._dragging:
            self.seek.setValue(int(seconds * 1000))
            self.elapsed.setText(time_text(seconds))
        duration = self.player.duration
        self.vinyl.progress = min(1.0, seconds / duration) if duration else 0.0

    def _show_duration(self, seconds: float) -> None:
        self.seek.setRange(0, int(seconds * 1000))
        self.total.setText(time_text(seconds))

    def _show_shuffle(self, enabled: bool) -> None:
        self.shuffle_btn.setChecked(enabled)
        p = current_palette()
        color = p.accent if enabled else p.muted
        self.shuffle_btn.setIcon(qta.icon("mdi6.shuffle-variant", color=color))

    def _show_repeat(self, mode: str) -> None:
        self.repeat_btn.setChecked(mode != "off")
        self.repeat_btn.setToolTip(f"Repeat: {mode}")
        icon = "mdi6.repeat-once" if mode == "one" else "mdi6.repeat"
        p = current_palette()
        color = p.secondary if mode == "one" else (p.accent if mode == "all" else p.muted)
        self.repeat_btn.setIcon(qta.icon(icon, color=color))

    def _seek_released(self) -> None:
        self._dragging = False
        self.player.seek(self.seek.value() / 1000)

    def save_playlist(self) -> None:
        """Save the current queue as a playlist (through Member 5's repository)."""
        if not self.repo or not self.player.queue:
            return
        name, ok = QInputDialog.getText(self, "Save Playlist", "Playlist name:")
        if ok and name.strip():
            playlist = self.repo.create_playlist(name.strip(), "Saved from Now Playing")
            for track in self.player.queue:
                if track.id > 0:
                    self.repo.add_to_playlist(playlist.id, track.id)


if __name__ == "__main__":
    from core.audio_player import AudioPlayer, sample_tracks
    from shared.mocks import MockEmotionStream, MockTrackRepository

    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    tracks = sample_tracks()
    player = AudioPlayer(tracks)
    page = NowPlayingPage(player, MockTrackRepository(tracks))
    emotions = MockEmotionStream(interval_ms=6000)       # fake camera moods for the demo
    page.rescan_requested.connect(emotions.emit_once)
    emotions.start()
    page.setWindowTitle("Moodify - Now Playing")
    page.resize(1280, 959)
    page.show()
    app.aboutToQuit.connect(player.shutdown)
    sys.exit(app.exec())