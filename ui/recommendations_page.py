# Moodify Team Assignment
# Owner: Member 4 | Branch: member-4-analysis-recs
"""Ranked mood recommendations using the existing repository and player."""
from __future__ import annotations

import logging
import sys
from math import isfinite
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ai.recommender import ACOUSTIC_WEIGHT, EMOTION_WEIGHT, HISTORY_WEIGHT, rank_tracks
from config import BASE_DIR
from core.audio_player import is_playable
from core.theme_manager import THEMES
from shared.event_bus import event_bus
from shared.models import MoodState, PlaybackState

log = logging.getLogger(__name__)
WEIGHTS = (("Emotion", "emotion", EMOTION_WEIGHT),
           ("Tempo + spectral", "acoustic", ACOUSTIC_WEIGHT),
           ("Listening history", "history", HISTORY_WEIGHT))


def text(value, role="", wrap=False):
    widget = QLabel(str(value))
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty("recRole", role)
    widget.setWordWrap(wrap)
    return widget


def panel(kind="card"):
    frame = QFrame()
    frame.setProperty("recPanel", kind)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    return frame, layout


def button(title, primary=False):
    widget = QPushButton(title)
    widget.setProperty("recPrimary", primary)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setMinimumHeight(34)
    return widget


def progress(value):
    widget = QProgressBar()
    widget.setRange(0, 1000)
    widget.setValue(round(1000 * max(0, min(1, value))))
    widget.setTextVisible(False)
    widget.setFixedHeight(7)
    return widget


def artwork(track):
    widget = text("♫", "cover")
    widget.setFixedSize(64, 64)
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    if track.album_art_path:
        path = Path(track.album_art_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        if path.is_file():
            pix = QPixmap(str(path))
            if not pix.isNull():
                widget.setPixmap(pix.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
    return widget


def stylesheet(p):
    # Scoped to this page only. Explicit text colours avoid Windows dark-mode leakage.
    return f"""
    QWidget#RecommendationsPage, QWidget#RecBody, QScrollArea#RecScroll {{
        background: {p.bg}; border: none; color: {p.ink};
    }}
    QLabel {{ color: {p.ink}; background: transparent; border: none; }}
    QLabel[recRole="heading"] {{ font-family: "Fraunces", "Georgia"; font-size: 30px; font-weight: 700; }}
    QLabel[recRole="section"] {{ font-size: 18px; font-weight: 700; }}
    QLabel[recRole="song"] {{ font-size: 17px; font-weight: 700; }}
    QLabel[recRole="muted"] {{ color: {p.muted}; font-size: 12px; }}
    QLabel[recRole="score"] {{ color: {p.accent}; font-size: 26px; font-weight: 700; }}
    QLabel[recRole="accent"] {{ color: {p.accent}; font-size: 13px; font-weight: 700; }}
    QLabel[recRole="cover"] {{ background: {p.surface_alt}; color: {p.accent}; border-radius: 9px; font-size: 28px; }}
    QFrame[recPanel="card"] {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 14px; }}
    QFrame[recPanel="inner"] {{ background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: 10px; }}
    QPushButton {{ background: {p.surface_alt}; color: {p.ink}; border: 1px solid {p.border};
        border-radius: 16px; padding: 7px 15px; font-weight: 600; }}
    QPushButton:hover {{ border-color: {p.accent}; }}
    QPushButton[recPrimary="true"] {{ background: {p.accent}; color: {p.on_accent}; border-color: {p.accent}; }}
    QPushButton[recPrimary="true"]:hover {{ background: {p.accent_hover}; }}
    QPushButton:disabled, QPushButton[recPrimary="true"]:disabled {{
        background: {p.surface_alt}; color: {p.muted}; border-color: {p.border}; }}
    QProgressBar {{ background: {p.border}; border: none; border-radius: 3px; }}
    QProgressBar::chunk {{ background: {p.accent}; border-radius: 3px; }}
    QScrollBar:vertical {{ background: {p.bg}; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 5px; min-height: 30px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    """


class RecommendationsPage(QWidget):
    """For You. Mood updates rank cards; only explicit Play actions replace the queue."""

    def __init__(self, parent=None, repo=None, player=None, theme_manager=None):
        super().__init__(parent)
        self.setObjectName("RecommendationsPage")
        self.repo, self.player, self.theme_manager = repo, player, theme_manager
        self.palette_data = getattr(theme_manager, "palette", THEMES[MoodState.CALM])
        self.mood = self.palette_data.mood
        self.confidence = 1.0
        self.source = "theme"
        self._reading_received = False
        self.results = []
        self._signature = None
        self._build()
        self._apply_theme(self.palette_data)
        event_bus.mood_detected.connect(self.on_mood_detected)
        event_bus.theme_changed.connect(self.on_theme_changed)
        if player is not None:
            player.track_changed.connect(self._show_current)
            player.state_changed.connect(self._show_current)
        # The tracker currently has no change signal. Re-read only while visible;
        # unchanged rankings do not rebuild the cards or touch the audio queue.
        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self.refresh)
        self.refresh()
        self._show_current()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("RecScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(self.scroll)
        body = QWidget()
        body.setObjectName("RecBody")
        self.scroll.setWidget(body)
        page = QVBoxLayout(body)
        page.setContentsMargins(26, 20, 26, 22)
        page.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(text("Made For You", "heading"))
        titles.addWidget(text("Your mood, acoustic matches and listening history — tuned together.", "muted", True))
        head.addLayout(titles, 1)
        refresh_btn = button("Refresh")
        refresh_btn.clicked.connect(lambda: self.refresh(force=True))
        self.play_all = button("▶ Play All", True)
        self.play_all.clicked.connect(lambda: self.play_ranked())
        head.addWidget(refresh_btn)
        head.addWidget(self.play_all)
        page.addLayout(head)
        overview = QHBoxLayout()
        mood_card, mood_box = panel()
        mood_box.addWidget(text("ACTIVE MOOD", "accent"))
        self.mood_label = text("", "section", True)
        self.source_label = text("", "muted", True)
        mood_box.addWidget(self.mood_label)
        mood_box.addWidget(self.source_label)
        self.now_label = text("", "muted", True)
        mood_box.addWidget(self.now_label)
        overview.addWidget(mood_card, 1)
        weights_card, weights_box = panel()
        weights_box.addWidget(text("How we rank", "section"))
        for name, _, weight in WEIGHTS:
            row = QHBoxLayout()
            row.addWidget(text(name))
            row.addStretch()
            row.addWidget(text(f"{weight:.0%}", "accent"))
            weights_box.addLayout(row)
            weights_box.addWidget(progress(weight))
        overview.addWidget(weights_card, 2)
        page.addLayout(overview)
        self.summary = text("", "section", True)
        page.addWidget(self.summary)
        self.status = text("", "muted", True)
        page.addWidget(self.status)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(10)
        page.addLayout(self.rows)
        page.addWidget(text("Match is a weighted heuristic score, not a calibrated probability. "
                            "Manual choices use full mood weight; no history uses a neutral baseline.",
                            "muted", True))
        page.addStretch(1)

    def _apply_theme(self, palette):
        self.palette_data = palette
        self.setStyleSheet(stylesheet(palette))

    @Slot(object)
    def on_theme_changed(self, mood):
        if mood not in THEMES:
            return
        self._apply_theme(THEMES[mood])
        if not self._reading_received:
            self.mood = mood
            self.refresh()

    @Slot(object)
    def on_mood_detected(self, reading):
        if reading is None or getattr(reading, "mood", None) not in THEMES:
            return
        source = getattr(reading, "source", "camera")
        value = float(reading.confidence)
        self.confidence = 1.0 if source == "manual" else (max(0.0, min(1.0, value)) if isfinite(value) else 0.0)
        self.mood = reading.mood
        self.source = source
        self._reading_received = True
        if self.isVisible():
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        if self.theme_manager is not None:
            self._apply_theme(self.theme_manager.palette)
            if not self._reading_received:
                self.mood = self.palette_data.mood
        self.refresh()
        self._show_current()
        self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    @Slot(object)
    def _show_current(self, _ignored=None):
        track = self.player.current_track if self.player is not None else None
        state = self.player.state if self.player is not None else PlaybackState.STOPPED
        self.now_label.setText(f"{state.value.title()}: {track.title}" if track and state != PlaybackState.STOPPED
                               else "No song playing")

    def _clear_rows(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _load_results(self):
        tracks = self.repo.list_tracks(self.mood) if self.repo is not None else []
        available = [track for track in tracks if is_playable(track)]
        return rank_tracks(available, self.mood, self.confidence), len(tracks) - len(available)

    def refresh(self, force=False):
        self.mood_label.setText(self.mood.value)
        self.source_label.setText({"manual": "Manually selected mood — no camera confidence",
                                   "theme": "Current theme — no mood reading yet",
                                   "mock": f"Demo confidence: {self.confidence:.0%}"}.get(
                                       self.source, f"Camera confidence: {self.confidence:.0%}"))
        error = None
        try:
            results, skipped = self._load_results()
        except Exception:
            log.exception("Could not load recommendations")
            results, skipped = [], 0
            error = "Could not read the music library. Try Refresh."
        signature = (self.mood, self.confidence, self.source, skipped, error,
                     tuple((r.track.id, r.track.title, r.track.artist, r.track.file_path,
                            r.track.album_art_path, r.track.duration_sec, r.track.play_count,
                            r.track.features, r.emotion, r.acoustic, r.history, r.reasons)
                           for r in results))
        self.results = results
        self.play_all.setEnabled(bool(results) and self.player is not None)
        if not force and signature == self._signature:
            return
        self._signature = signature
        scroll_at = self.scroll.verticalScrollBar().value()
        self._clear_rows()
        self.summary.setText(f"Recommended for {self.mood.value} · {len(results)} tracks")
        if error:
            message = error
        elif self.repo is None:
            message = "Music library is not connected."
        elif not results:
            message = f"No playable {self.mood.value} songs yet. Add songs to the library."
        else:
            message = "Ranked highest first. Play a card to start there in the ranked queue."
        if skipped:
            message += f" {skipped} missing or unsupported file(s) excluded."
        if self.player is None:
            message += " Audio player is not connected."
        self.status.setText(message)
        for index, result in enumerate(results, 1):
            self.rows.addWidget(self._card(index, result))
        self.scroll.verticalScrollBar().setValue(scroll_at)

    def _card(self, rank, result):
        track = result.track
        frame, box = panel()
        head = QHBoxLayout()
        head.addWidget(artwork(track), 0, Qt.AlignmentFlag.AlignTop)
        details = QVBoxLayout()
        details.addWidget(text(f"#{rank:02d}  ·  {self.mood.value.upper()}", "accent"))
        details.addWidget(text(track.title or "Unknown title", "song", True))
        duration = max(0, int(track.duration_sec))
        details.addWidget(text(f"{track.artist or 'Unknown artist'}  ·  {duration // 60:02d}:{duration % 60:02d}  ·  {track.play_count} plays", "muted", True))
        features = track.features
        if features is not None:
            details.addWidget(text(f"{features.bpm:.1f} BPM  ·  {features.spectral_centroid:,.0f} Hz centroid", "muted", True))
        head.addLayout(details, 1)
        match = QVBoxLayout()
        match.addWidget(text(f"{result.match_percent}%", "score"), 0, Qt.AlignmentFlag.AlignRight)
        match.addWidget(text("MATCH SCORE", "muted"), 0, Qt.AlignmentFlag.AlignRight)
        play = button("▶ Play", True)
        play.setEnabled(self.player is not None)
        play.setObjectName(f"recPlay_{track.id}")
        play.clicked.connect(lambda _checked=False, tid=track.id: self.play_ranked(tid))
        match.addWidget(play)
        head.addLayout(match)
        box.addLayout(head)
        box.addWidget(text("  •  ".join(result.reasons) or "Limited match signals", "accent", True))
        breakdown, inner = panel("inner")
        inner.addWidget(text("Score breakdown · weighted points", "muted"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        for col, (name, key, weight) in enumerate(WEIGHTS):
            raw = getattr(result, key)
            grid.addWidget(text(name, "muted"), 0, col)
            grid.addWidget(text(f"{raw * weight * 100:.1f} / {weight * 100:.0f} pts", "accent"), 1, col)
            grid.addWidget(progress(raw), 2, col)
            grid.setColumnStretch(col, 1)
        inner.addLayout(grid)
        box.addWidget(breakdown)
        return frame

    def play_ranked(self, track_id=None):
        if self.player is None:
            return
        # Keep the displayed order, re-check files before computing start_index.
        # Refresh may later reorder cards but never interrupts the active queue.
        tracks = [t for r in self.results if (t := self.repo.get_track(r.track.id)) is not None and is_playable(t)]
        if not tracks:
            self.refresh(force=True)
            self.status.setText("No playable files in this recommendation list.")
            return
        index = 0 if track_id is None else next((i for i, t in enumerate(tracks) if t.id == track_id), None)
        if index is None:
            self.refresh(force=True)
            self.status.setText("This song is no longer available. Choose another track.")
            return
        try:
            self.player.set_queue(tracks, start_index=index, autoplay=True)
            self.status.setText(f"Playback requested: {tracks[index].title}")
        except Exception:
            log.exception("Could not play ranked recommendations")
            self.status.setText("Playback could not start. Check the music files.")


if __name__ == "__main__":
    from core.audio_player import AudioPlayer, sample_tracks
    from core.theme_manager import ThemeManager
    from shared.mocks import MockTrackRepository

    app = QApplication(sys.argv)
    theme = ThemeManager(app, persist=False)
    tracks = sample_tracks()
    player = AudioPlayer(tracks)
    page = RecommendationsPage(repo=MockTrackRepository(tracks), player=player, theme_manager=theme)
    theme.apply()
    page.resize(1100, 720)
    page.show()
    app.aboutToQuit.connect(player.shutdown)
    app.aboutToQuit.connect(theme.shutdown)
    sys.exit(app.exec())