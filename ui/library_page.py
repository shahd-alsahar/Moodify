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

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QFrame, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from config import QSS_TOKENS_PATH
from database.db_manager import DatabaseManager
from database.metadata_scanner import scan_library
from shared.event_bus import event_bus
from shared.models import MoodState

COLUMNS = ["♥", "Title", "Artist", "Album", "Mood", "Length"]


def label(text: str, role: str) -> QLabel:
    widget = QLabel(text)
    widget.setProperty("role", role)          # styled by retro_tokens.qss
    return widget


def button(text: str, slot, variant: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setProperty("variant", variant)
    widget.clicked.connect(lambda *_: slot())
    return widget


class LibraryPage(QWidget):
    def __init__(self, repo, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo              # any TrackRepository (database or mock)
        self.mood = None              # None means "All"
        self.tracks = []
        layout = QVBoxLayout(self)
        layout.addWidget(label("Music Library", "title"))

        # search box
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title, artist or album...")
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.search)

        # mood filter chips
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
        chips.addStretch()
        layout.addLayout(chips)

        # featured crates: one card per mood
        layout.addWidget(label("Featured Crates", "subtitle"))
        crates = QHBoxLayout()
        self.crate_counts = {}
        for index, mood in enumerate(MoodState, start=1):
            card = QFrame()
            card.setProperty("card", True)
            box = QVBoxLayout(card)
            box.addWidget(label(f"{mood.value} Crate", "subtitle"))
            self.crate_counts[mood] = label("", "muted")
            box.addWidget(self.crate_counts[mood])
            box.addWidget(button("Open", self.chips.buttons()[index].click))
            crates.addWidget(card)
        layout.addLayout(crates)

        # track catalog
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(lambda row, _: self.play(row))
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        actions.addWidget(button("♥ Favorite", self.toggle_favorite))
        actions.addWidget(button("Add to Playlist", self.add_to_playlist))
        actions.addStretch()
        actions.addWidget(button("Scan Music Folder", self.scan, "primary"))
        layout.addLayout(actions)
        self.refresh()

    # -- actions -----------------------------------------------------------
    def set_mood(self, mood) -> None:
        self.mood = mood
        self.refresh()

    def refresh(self) -> None:
        self.tracks = self.repo.search(self.search.text(), self.mood)
        self.table.setRowCount(len(self.tracks))
        for row, t in enumerate(self.tracks):
            minutes, seconds = divmod(int(t.duration_sec), 60)
            values = ["♥" if t.is_favorite else "", t.title, t.artist, t.album,
                      t.mood.value if t.mood else "-", f"{minutes}:{seconds:02d}"]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        for mood, widget in self.crate_counts.items():
            widget.setText(f"{len(self.repo.list_tracks(mood))} tracks")

    def showEvent(self, event) -> None:
        self.refresh()                # pick up changes made on other pages
        super().showEvent(event)

    def selected_track(self):
        row = self.table.currentRow()
        return self.tracks[row] if 0 <= row < len(self.tracks) else None

    def play(self, row: int) -> None:
        event_bus.track_selected.emit(self.tracks[row])   # Member 3 plays it

    def toggle_favorite(self) -> None:
        track = self.selected_track()
        if track:
            self.repo.toggle_favorite(track.id)
            self.refresh()

    def add_to_playlist(self) -> None:
        track = self.selected_track()
        playlists = self.repo.list_playlists()
        if not track or not playlists:
            return
        names = [f"{p.id}. {p.name}" for p in playlists]
        name, ok = QInputDialog.getItem(self, "Add to Playlist", "Playlist:", names, 0, False)
        if ok:
            self.repo.add_to_playlist(playlists[names.index(name)].id, track.id)

    def scan(self) -> None:
        scan_library(self.repo)
        self.refresh()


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
