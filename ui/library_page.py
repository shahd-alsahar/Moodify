# Moodify Team Assignment
# ========================================
# Owner: Member 5
# Branch: member-5-library-db
# Task: Music Library, Playlists & SQLite Database
# Responsibility: Music library, search and mood filters.
# ========================================

"""Music Library page. Run from the project root:  python -m ui.library_page"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtWidgets import QScrollArea, QMenu, QSizePolicy
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QFrame, QHBoxLayout, QHeaderView,
    QFileDialog, QMessageBox, QInputDialog, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from core.theme_manager import THEMES
from config import BASE_DIR, QSS_TOKENS_PATH, SUPPORTED_AUDIO_EXTENSIONS
from database.db_manager import DatabaseManager
from database.metadata_scanner import scan_library, import_track
from shared.event_bus import event_bus
from shared.models import MoodState, PlaybackState

COLUMNS = ["♥", "Title", "Artist", "Album", "Mood", "Length"]


def apply_collection_theme(page, mood=None):
    if mood not in THEMES:
        app = QApplication.instance()
        mood = MoodState.from_str(str(app.property("mood") or "calm"))
    p = THEMES[mood]
    def blend(a, b, fraction):
        return '#' + ''.join(f'{round(int(a[i:i+2], 16)*(1-fraction)+int(b[i:i+2], 16)*fraction):02x}' for i in (1, 3, 5))
    backdrop = blend(p.bg, p.accent, .13)
    selected = blend(p.surface_alt, p.accent, .20)
    page.setAttribute(Qt.WA_StyledBackground, True)
    page.setStyleSheet(f"""
        QWidget#CollectionPage {{ background: {backdrop}; color: {p.ink}; }}
        QScrollArea#CollectionScroll, QWidget#CollectionBody {{ background: {backdrop}; border: none; }}
        QFrame#CollectionCard {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 12px; }}
        QFrame#CollectionCard[selected="true"] {{ background: {selected}; border: 2px solid {p.accent}; }}
        QLabel {{ background: transparent; color: {p.ink}; border: none; }}
        QLabel[role="muted"] {{ color: {p.muted}; font-size: 12px; }}
        QLabel[role="card-name"] {{ font-size: 15px; font-weight: 700; }}
        QWidget#CollectionPage QPushButton {{ background: {p.surface_alt}; color: {p.ink}; border: 1px solid {p.border}; border-radius: 9px; padding: 6px 12px; }}
        QWidget#CollectionPage QPushButton:hover {{ border-color: {p.accent}; background: {p.surface}; }}
        QWidget#CollectionPage QPushButton[kind="primary"], QWidget#CollectionPage QPushButton[variant="primary"], QWidget#CollectionPage QPushButton:checked {{ background: {p.accent}; color: {p.on_accent}; border: 1px solid {p.accent}; }}
        QPushButton:disabled {{ color: {p.muted}; background: {p.surface}; }}
        QPushButton::menu-indicator {{ image: none; width: 0px; }}
        QLineEdit {{ background: {p.surface_alt}; color: {p.ink}; border: 1px solid {p.border}; border-radius: 10px; padding: 8px; }}
        QMenu {{ background: {p.surface}; color: {p.ink}; border: 1px solid {p.border}; }}
        QMenu::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
    """)


def label(text: str, role: str) -> QLabel:
    widget = QLabel(text)
    widget.setProperty("role", role)          # styled by retro_tokens.qss
    return widget


def button(text: str, slot, variant: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setProperty("variant", variant)
    widget.clicked.connect(lambda *_: slot())
    return widget


def cover(track=None, size=48):
    art = QLabel()
    art.setFixedSize(size, size)
    art.setAlignment(Qt.AlignCenter)
    pix = QPixmap()
    if track and track.album_art_path:
        pix.load(str(BASE_DIR / track.album_art_path))
    if pix.isNull():
        pix = QPixmap(size, size)
        pix.fill(QColor("#B99B69"))
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#29241F"))
        painter.drawEllipse(4, 4, size-8, size-8)
        painter.setBrush(QColor("#D9BC85"))
        painter.drawEllipse(size//3, size//3, size//3, size//3)
        painter.end()
    art.setPixmap(pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    return art


def compact(text, slot, primary=False):
    b = button(text, slot, "primary" if primary else "")
    b.setProperty("kind", "primary" if primary else "pill")
    b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return b


def song_row(track, play, actions, player=None, favorite=None):
    frame = QFrame()
    frame.setObjectName("CollectionCard")
    frame.setProperty("card", True)
    row = QHBoxLayout(frame)
    row.setContentsMargins(14, 8, 14, 8)
    row.setSpacing(12)
    row.addWidget(cover(track, 52))
    info = QVBoxLayout()
    info.setSpacing(2)
    name = label(track.title, "card-name")
    name.setWordWrap(True)
    info.addWidget(name)
    artist = label(track.artist or "Unknown artist", "muted")
    artist.setWordWrap(True)
    info.addWidget(artist)
    row.addLayout(info, 1)
    frame.setMaximumWidth(1100)
    frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    row.addWidget(label(track.mood.value if track.mood else "—", "muted"))
    m, sec = divmod(int(track.duration_sec), 60)
    row.addWidget(label(f"{m}:{sec:02d}", "muted"))
    def active():
        return player is not None and player.current_track is not None and player.current_track.id == track.id
    def click():
        if active() and player.state == PlaybackState.PLAYING:
            player.pause()
        elif active() and player.state == PlaybackState.PAUSED:
            player.play()
        else:
            play()
    play_button = compact("Play", click, True)
    row.addWidget(play_button)
    def sync(*_):
        selected = active()
        play_button.setText("Pause" if selected and player.state == PlaybackState.PLAYING else "Resume" if selected and player.state == PlaybackState.PAUSED else "Play")
        frame.setProperty("selected", selected)
        frame.style().unpolish(frame)
        frame.style().polish(frame)
    if player is not None:
        # QObject-bound slots are disconnected automatically with the row.
        class RowSync(QWidget):
            def update_state(self, *_):
                sync()
        listener = RowSync(frame)
        listener.hide()
        player.track_changed.connect(listener.update_state)
        player.state_changed.connect(listener.update_state)
    sync()
    if favorite is not None:
        heart = compact("♥" if track.is_favorite else "♡", favorite)
        heart.setToolTip("Toggle favorite")
        row.addWidget(heart)
    menu_button = compact("⋯", lambda: None)
    menu = QMenu(menu_button)
    for title, callback in actions:
        menu.addAction(title, callback)
    menu_button.setMenu(menu)
    menu_button.setToolTip("More actions")
    row.addWidget(menu_button)
    return frame


def scroll_rows():
    scroll = QScrollArea()
    scroll.setObjectName("CollectionScroll")
    scroll.viewport().setObjectName("CollectionBody")
    scroll.viewport().setAttribute(Qt.WA_StyledBackground, True)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    body = QWidget()
    body.setObjectName("CollectionBody")
    body.setAttribute(Qt.WA_StyledBackground, True)
    rows = QVBoxLayout(body)
    rows.setContentsMargins(0, 0, 4, 0)
    rows.setSpacing(7)
    rows.setAlignment(Qt.AlignTop)
    scroll.setWidget(body)
    return scroll, rows


def clear_rows(rows):
    while rows.count():
        item = rows.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


class LibraryPage(QWidget):
    def __init__(self, repo, parent=None, *, player=None, analyzer=None) -> None:
        super().__init__(parent)
        self.setObjectName("CollectionPage")
        event_bus.theme_changed.connect(self.apply_theme)
        self.player = player
        self.analyzer = analyzer
        self.repo = repo              # any TrackRepository (database or mock)
        self.mood = None              # None means "All"
        self.tracks = []
        self.favorites_only = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(10)
        layout.addWidget(label("Music Library", "title"))

        layout.addWidget(label("Find, play and organize your music.", "muted"))
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title, artist or album...")
        self.search.textChanged.connect(self.refresh)
        top.addWidget(self.search, 1)
        top.addWidget(button("+ Add Music", self.add_music, "primary"))
        top.addWidget(button("Rescan Folder", self.scan))
        layout.addLayout(top)
        chips = QHBoxLayout()
        self.chips = QButtonGroup(self)
        for mood in [None, *MoodState]:
            chip = QPushButton(mood.value if mood else "All")
            chip.setProperty("chip", True)
            chip.setCheckable(True)
            chip.setChecked(mood is None)
            chip.clicked.connect(lambda _=False, m=mood: self.set_mood(m))
            self.chips.addButton(chip)
            chips.addWidget(chip)
        fav = QPushButton("Favorites")
        fav.setCheckable(True)
        fav.setProperty("chip", True)
        fav.toggled.connect(self.set_favorites_only)
        chips.addWidget(fav)
        chips.addStretch()
        layout.addLayout(chips)
        self.count = label("", "muted")
        layout.addWidget(self.count)

        scroll, self.rows = scroll_rows()
        layout.addWidget(scroll, 1)
        self.apply_theme()
        self.refresh()

    def apply_theme(self, mood=None):
        apply_collection_theme(self, mood)

    # -- actions -----------------------------------------------------------
    def set_mood(self, mood) -> None:
        self.mood = mood
        self.refresh()

    def set_favorites_only(self, enabled):
        self.favorites_only = enabled
        self.refresh()

    def refresh(self) -> None:
        self.tracks = self.repo.search(self.search.text(), self.mood)
        if self.favorites_only:
            self.tracks = [t for t in self.tracks if t.is_favorite]
        self.count.setText(f"{len(self.tracks)} songs")
        clear_rows(self.rows)
        if not self.tracks:
            self.rows.addWidget(label("No songs match. Try another filter or Add Music.", "muted"))
        for track in self.tracks:
            tid = track.id
            self.rows.addWidget(song_row(track, lambda i=tid: self.play(i), [
                ("Add to Playlist", lambda i=tid: self.add_to_playlist(i)),
                ("Remove from Library", lambda i=tid: self.delete_selected(i)),
            ], self.player, lambda i=tid: self.toggle_favorite(i)))

    def showEvent(self, event) -> None:
        self.refresh()                # pick up changes made on other pages
        super().showEvent(event)

    def play(self, track_id):
        track = self.repo.get_track(track_id)
        if track is not None:
            event_bus.track_selected.emit(track)

    def toggle_favorite(self, track_id):
        if self.repo.get_track(track_id):
            self.repo.toggle_favorite(track_id)
            self.refresh()

    def add_to_playlist(self, track_id):
        track = self.repo.get_track(track_id)
        playlists = self.repo.list_playlists()
        if not track:
            return
        if not playlists:
            QMessageBox.information(self, "Playlists", "Create a playlist first.")
            return
        names = [f"{p.id}. {p.name}" for p in playlists]
        name, ok = QInputDialog.getItem(self, "Add to Playlist", "Playlist:", names, 0, False)
        if ok:
            self.repo.add_to_playlist(playlists[names.index(name)].id, track.id)

    def add_music(self) -> None:
        patterns = " ".join("*" + ext for ext in SUPPORTED_AUDIO_EXTENSIONS)
        paths, _ = QFileDialog.getOpenFileNames(self, "Add Music", "", f"Audio ({patterns})")
        if not paths:
            return
        before = {t.id for t in self.repo.list_tracks()}
        errors = []
        added = 0
        existing = []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for path in paths:
                try:
                    track = import_track(self.repo, Path(path), analyzer=self.analyzer)
                    if track.id in before:
                        existing.append(f"{Path(path).name} → {track.title} ({track.file_path})")
                    else:
                        added += 1
                        before.add(track.id)
                except Exception as error:
                    errors.append(f"{Path(path).name}: {error}")
        finally:
            QApplication.restoreOverrideCursor()
            self.refresh()
        message = f"Added: {added}\nAlready in library: {len(existing)}"
        if existing:
            message += "\n" + "\n".join(existing)
        if errors:
            QMessageBox.warning(self, "Import results", message + "\nFailed:\n" + "\n".join(errors))
        else:
            QMessageBox.information(self, "Import results", message)

    def delete_selected(self, track_id) -> None:
        track = self.repo.get_track(track_id)
        if track is None:
            return
        answer = QMessageBox.question(
            self, "Remove from Library",
            f"Remove {track.title} from the library, favorites and playlists?\n"
            "The audio file will be kept on disk.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            if self.repo.delete_track(track.id) and self.player is not None:
                self.player.remove_track(track.id)
        except Exception as error:
            QMessageBox.warning(self, "Remove from Library", str(error))
        finally:
            self.refresh()

    def scan(self) -> None:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            added = scan_library(self.repo, analyzer=self.analyzer)
        except Exception as error:
            QMessageBox.warning(self, "Scan Music Folder", str(error))
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.refresh()
        QMessageBox.information(self, "Scan Music Folder", f"Added {added} tracks.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    database = DatabaseManager()
    scan_library(database)
    page = LibraryPage(database)
    page.setWindowTitle("Moodify - Music Library")
    page.resize(900, 600)
    page.show()
    sys.exit(app.exec())