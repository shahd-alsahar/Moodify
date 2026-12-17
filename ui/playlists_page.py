# Moodify Team Assignment
# ========================================
# Owner: Member 5
# Branch: member-5-library-db
# Task: Music Library, Playlists & SQLite Database
# Responsibility: Saved playlists and favorites interface.
# ========================================

"""My Playlists & Favorites page. Run:  python -m ui.playlists_page"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QInputDialog, QLabel, QListWidget,
    QListWidgetItem, QTabWidget, QVBoxLayout, QHBoxLayout, QWidget,
)

from config import QSS_TOKENS_PATH
from database.db_manager import DatabaseManager
from shared.event_bus import event_bus
from shared.models import GestureAction
from ui.library_page import button, label


class PlaylistsPage(QWidget):
    def __init__(self, repo, parent=None) -> None:
        super().__init__(parent)
        self.repo = repo
        self.playlist_id = None        # the opened playlist
        self.current_track = None      # the playing track, for gestures
        layout = QVBoxLayout(self)
        layout.addWidget(label("My Playlists & Favorites", "title"))
        tabs = QTabWidget()
        layout.addWidget(tabs)

        # Playlists tab
        playlists_tab = QWidget()
        box = QVBoxLayout(playlists_tab)
        top = QHBoxLayout()
        top.addStretch()
        top.addWidget(button("New Playlist", self.new_playlist, "primary"))
        box.addLayout(top)
        self.cards = QGridLayout()
        box.addLayout(self.cards)
        self.opened = label("", "subtitle")
        box.addWidget(self.opened)
        self.playlist_list = QListWidget()
        self.playlist_list.itemDoubleClicked.connect(self.play)
        box.addWidget(self.playlist_list)
        bottom = QHBoxLayout()
        bottom.addWidget(button("Remove Song", self.remove_song))
        bottom.addStretch()
        bottom.addWidget(button("Delete Playlist", self.delete_playlist))
        box.addLayout(bottom)
        tabs.addTab(playlists_tab, "Playlists")

        # Favorites tab
        favorites_tab = QWidget()
        box = QVBoxLayout(favorites_tab)
        self.favorites_list = QListWidget()
        self.favorites_list.itemDoubleClicked.connect(self.play)
        box.addWidget(self.favorites_list)
        box.addWidget(button("Remove from Favorites", self.remove_favorite), 0, Qt.AlignLeft)
        tabs.addTab(favorites_tab, "Favorites")

        event_bus.track_selected.connect(self.on_track_selected)
        event_bus.gesture_triggered.connect(self.on_gesture)
        self.refresh()

    # -- display -----------------------------------------------------------
    def fill(self, widget: QListWidget, tracks) -> None:
        widget.clear()
        for track in tracks:
            item = QListWidgetItem(f"{track.title}  -  {track.artist}")
            item.setData(Qt.UserRole, track.id)
            widget.addItem(item)

    def refresh(self) -> None:
        playlists = self.repo.list_playlists()
        if self.playlist_id not in [p.id for p in playlists]:
            self.playlist_id = playlists[0].id if playlists else None

        while self.cards.count():                      # rebuild the cards
            old = self.cards.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        opened = "No playlists yet - create one"
        for index, playlist in enumerate(playlists):
            card = QFrame()
            card.setProperty("card", True)
            card.setProperty("selected", playlist.id == self.playlist_id)
            box = QVBoxLayout(card)
            name = label(playlist.name, "subtitle")
            name.setTextFormat(Qt.PlainText)
            box.addWidget(name)
            box.addWidget(label(f"{len(playlist.track_ids)} tracks", "muted"))
            box.addWidget(button("Open", lambda i=playlist.id: self.open_playlist(i)))
            self.cards.addWidget(card, index // 4, index % 4)
            if playlist.id == self.playlist_id:
                opened = playlist.name
        self.opened.setText(opened)

        tracks = self.repo.get_playlist_tracks(self.playlist_id) if self.playlist_id else []
        self.fill(self.playlist_list, tracks)
        self.fill(self.favorites_list, self.repo.list_favorites())

    def showEvent(self, event) -> None:
        self.refresh()
        super().showEvent(event)

    # -- actions -----------------------------------------------------------
    def open_playlist(self, playlist_id: int) -> None:
        self.playlist_id = playlist_id
        self.refresh()

    def new_playlist(self) -> None:
        name, ok = QInputDialog.getText(self, "New Playlist", "Playlist name:")
        if ok and name.strip():
            self.open_playlist(self.repo.create_playlist(name.strip()).id)

    def delete_playlist(self) -> None:
        if self.playlist_id:
            self.repo.delete_playlist(self.playlist_id)
            self.refresh()

    def remove_song(self) -> None:
        item = self.playlist_list.currentItem()
        if item:
            self.repo.remove_from_playlist(self.playlist_id, item.data(Qt.UserRole))
            self.refresh()

    def remove_favorite(self) -> None:
        item = self.favorites_list.currentItem()
        if item:
            self.repo.set_favorite(item.data(Qt.UserRole), False)
            self.refresh()

    def play(self, item: QListWidgetItem) -> None:
        track = self.repo.get_track(item.data(Qt.UserRole))
        event_bus.track_selected.emit(track)            # Member 3 plays it

    # -- signals from other members ----------------------------------------
    def on_track_selected(self, track) -> None:
        self.current_track = track

    def on_gesture(self, event) -> None:
        """Thumbs Up adds the playing song to Favorites."""
        if event.action is GestureAction.FAVORITE and self.current_track:
            self.repo.set_favorite(self.current_track.id, True)
            self.refresh()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    page = PlaylistsPage(DatabaseManager())
    page.setWindowTitle("Moodify - Playlists & Favorites")
    page.resize(900, 600)
    page.show()
    sys.exit(app.exec())
