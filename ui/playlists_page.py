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
    QApplication, QFrame, QGridLayout, QInputDialog, QLabel, QListWidget, QMessageBox,
    QListWidgetItem, QTabWidget, QVBoxLayout, QHBoxLayout, QWidget,
)

from core.audio_player import is_playable
from config import QSS_TOKENS_PATH
from database.db_manager import DatabaseManager
from shared.event_bus import event_bus
from shared.models import GestureAction
from ui.library_page import button, label, compact, cover, song_row, scroll_rows, clear_rows, apply_collection_theme


class PlaylistsPage(QWidget):
    def __init__(self, repo, parent=None, *, player=None) -> None:
        super().__init__(parent)
        self.setObjectName("CollectionPage")
        event_bus.theme_changed.connect(self.apply_theme)
        self.repo = repo
        self.player = player
        self.playlist_id = None        # the opened playlist
        self.current_track = None      # the playing track, for gestures
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(10)
        layout.addWidget(label("My Playlists & Favorites", "title"))
        top = QHBoxLayout()
        top.addWidget(label("Your collection", "subtitle"))
        top.addStretch()
        top.addWidget(compact("+ New Playlist", self.new_playlist, True))
        layout.addLayout(top)
        from PySide6.QtWidgets import QScrollArea, QButtonGroup, QPushButton
        self.cards_scroll = QScrollArea()
        self.cards_scroll.setObjectName("CollectionScroll")
        self.cards_scroll.viewport().setObjectName("CollectionBody")
        self.cards_scroll.viewport().setAttribute(Qt.WA_StyledBackground, True)
        self.cards_scroll.setWidgetResizable(True)
        self.cards_scroll.setFrameShape(QFrame.NoFrame)
        self.cards_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cards_scroll.setFixedHeight(220)
        cards_body = QWidget()
        cards_body.setObjectName("CollectionBody")
        cards_body.setAttribute(Qt.WA_StyledBackground, True)
        self.cards = QHBoxLayout(cards_body)
        self.cards.setAlignment(Qt.AlignLeft)
        self.cards.setContentsMargins(0, 4, 0, 4)
        self.cards.setSpacing(12)
        self.cards_scroll.setWidget(cards_body)
        layout.addWidget(self.cards_scroll)
        self.favorites_mode = False
        self.opened = label("", "subtitle")
        layout.addWidget(self.opened)
        controls = QHBoxLayout()
        self.play_all_button = compact("▶ Play All", lambda: self.play_all(self.favorites_mode), True)
        self.add_button = compact("+ Add Songs", self.add_song)
        self.delete_button = compact("Delete Playlist", self.delete_playlist)
        controls.addWidget(self.play_all_button)
        controls.addWidget(self.add_button)
        controls.addStretch()
        controls.addWidget(self.delete_button)
        layout.addLayout(controls)
        scroll, self.rows = scroll_rows()
        layout.addWidget(scroll, 1)

        event_bus.track_selected.connect(self.on_track_selected)
        event_bus.gesture_triggered.connect(self.on_gesture)
        self.apply_theme()
        self.refresh()

    def apply_theme(self, mood=None):
        apply_collection_theme(self, mood)

    # -- display -----------------------------------------------------------
    def refresh(self) -> None:
        playlists = self.repo.list_playlists()
        if self.playlist_id not in [p.id for p in playlists]:
            self.playlist_id = playlists[0].id if playlists else None
        favorites = self.repo.list_favorites()
        clear_rows(self.cards)
        def card(title, count, callback, selected, track=None):
            frame = QFrame()
            frame.setObjectName("CollectionCard")
            frame.setProperty("card", True)
            frame.setProperty("selected", selected)
            frame.setFixedWidth(210)
            box = QVBoxLayout(frame)
            box.addWidget(cover(None, 104), 0, Qt.AlignHCenter)
            b = compact(title, callback, selected)
            b.setToolTip(title)
            box.addWidget(b, 0, Qt.AlignHCenter)
            box.addWidget(label(f"{count} songs", "muted"), 0, Qt.AlignHCenter)
            self.cards.addWidget(frame)
        card("♥ Liked Songs", len(favorites), self.open_favorites, self.favorites_mode, favorites[0] if favorites else None)
        for playlist in playlists:
            tracks = self.repo.get_playlist_tracks(playlist.id)
            card(playlist.name[:18], len(tracks), lambda i=playlist.id: self.open_playlist(i), not self.favorites_mode and self.playlist_id == playlist.id, tracks[0] if tracks else None)
        selected = next((p for p in playlists if p.id == self.playlist_id), None)
        tracks = favorites if self.favorites_mode else (self.repo.get_playlist_tracks(selected.id) if selected else [])
        title = "Liked Songs" if self.favorites_mode else (selected.name if selected else "Create a playlist to get started")
        self.opened.setText(f"{title} · {len(tracks)} songs")
        self.add_button.setVisible(not self.favorites_mode and selected is not None)
        self.delete_button.setVisible(not self.favorites_mode and selected is not None)
        self.play_all_button.setEnabled(bool(tracks))
        clear_rows(self.rows)
        if not tracks:
            self.rows.addWidget(label("No songs yet. Add songs from your library.", "muted"))
        for track in tracks:
            tid = track.id
            fav = self.favorites_mode
            action = ("Remove from Favorites", lambda i=tid: self.remove_favorite(i)) if fav else ("Remove from Playlist", lambda i=tid: self.remove_song(i))
            self.rows.addWidget(song_row(track, lambda i=tid, f=fav: self.play_all(f, i), [action], self.player))

    def open_favorites(self):
        self.favorites_mode = True
        self.refresh()

    def showEvent(self, event) -> None:
        self.refresh()
        super().showEvent(event)

    # -- actions -----------------------------------------------------------
    def open_playlist(self, playlist_id: int) -> None:
        self.favorites_mode = False
        self.playlist_id = playlist_id
        self.refresh()

    def new_playlist(self) -> None:
        name, ok = QInputDialog.getText(self, "New Playlist", "Playlist name:")
        if ok and name.strip():
            self.open_playlist(self.repo.create_playlist(name.strip()).id)

    def delete_playlist(self) -> None:
        if self.playlist_id and QMessageBox.question(self, "Delete Playlist", "Delete this playlist? Songs stay in the library.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.repo.delete_playlist(self.playlist_id)
            self.refresh()

    def remove_song(self, track_id):
        if self.playlist_id is not None:
            self.repo.remove_from_playlist(self.playlist_id, track_id)
            self.refresh()

    def remove_favorite(self, track_id):
        self.repo.set_favorite(track_id, False)
        self.refresh()

    def add_song(self):
        if self.playlist_id is None:
            QMessageBox.information(self, "Add Song", "Create a playlist first.")
            return
        existing = {t.id for t in self.repo.get_playlist_tracks(self.playlist_id)}
        tracks = [t for t in self.repo.list_tracks() if t.id not in existing]
        if not tracks:
            QMessageBox.information(self, "Add Song", "No additional songs available.")
            return
        names = [f"{t.title} - {t.artist} [{t.id}]" for t in tracks]
        name, ok = QInputDialog.getItem(self, "Add Song", "Choose a song:", names, 0, False)
        if ok:
            self.repo.add_to_playlist(self.playlist_id, tracks[names.index(name)].id)
            self.refresh()

    def play_all(self, favorites, track_id=None):
        tracks = self.repo.list_favorites() if favorites else (self.repo.get_playlist_tracks(self.playlist_id) if self.playlist_id is not None else [])
        tracks = [t for t in tracks if is_playable(t)]
        index = 0 if track_id is None else next((i for i,t in enumerate(tracks) if t.id == track_id), None)
        if not tracks or index is None:
            QMessageBox.information(self, "Playback", "No playable song selected.")
            return
        if self.player is not None:
            self.player.set_queue(tracks, start_index=index, autoplay=True)
        else:
            event_bus.track_selected.emit(tracks[index])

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