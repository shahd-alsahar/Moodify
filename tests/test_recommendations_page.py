"""For You integration tests; no camera, real speakers or production DB needed."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QPushButton

from database.db_manager import DatabaseManager
from shared.models import AudioFeatures, MoodReading, MoodState, PlaybackState, Track
from shared.event_bus import event_bus
from core.theme_manager import THEMES
from ui.recommendations_page import RecommendationsPage

app = QApplication.instance() or QApplication([])


class FakePlayer(QObject):
    track_changed = Signal(object)
    state_changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.current_track = None
        self.state = PlaybackState.STOPPED
        self.requests = []

    def set_queue(self, tracks, start_index=0, autoplay=False):
        self.requests.append((list(tracks), start_index, autoplay))
        self.current_track = tracks[start_index]
        self.state = PlaybackState.PLAYING if autoplay else PlaybackState.STOPPED
        self.track_changed.emit(self.current_track)
        self.state_changed.emit(self.state)


@pytest.fixture
def setup(tmp_path):
    db = DatabaseManager(":memory:")
    def add(title, mood, bpm, centroid):
        path = tmp_path / f"{title}.wav"
        path.write_bytes(b"test placeholder")  # only path validation, fake player never decodes
        return db.add_track(Track(0, title, "Artist", str(path), duration_sec=120,
                                  mood=mood, features=AudioFeatures(bpm=bpm,
                                  spectral_centroid=centroid, mood=mood)))
    a = add("Close", MoodState.HAPPY, 118, 2900)
    b = add("Near", MoodState.HAPPY, 110, 2800)
    c = add("Calm", MoodState.CALM, 70, 1800)
    p = FakePlayer()
    page = RecommendationsPage(repo=db, player=p)
    page.show()
    event_bus.mood_detected.emit(MoodReading(MoodState.HAPPY, 1, source="manual"))
    app.processEvents()
    yield page, p, db, a, b, c
    page.close()
    page.deleteLater()
    # Disconnect the global event bus through QObject destruction before next test.
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    db.close()


def test_ranked_cards_and_manual_confidence(setup):
    page, p, _, a, b, _ = setup
    assert [r.track.id for r in page.results] == [a.id, b.id]
    assert page.results[0].match_percent == 90
    assert "Manually" in page.source_label.text()
    assert page.rows.count() == 2 and not p.requests


def test_camera_mood_updates_without_autoplay(setup):
    page, p, _, _, _, c = setup
    event_bus.mood_detected.emit(MoodReading(MoodState.CALM, .82, source="camera"))
    assert [r.track.id for r in page.results] == [c.id]
    assert page.results[0].emotion == .82
    assert "82%" in page.source_label.text()
    assert not p.requests


def test_play_card_and_play_all_use_shared_queue(setup):
    page, p, _, a, b, _ = setup
    page.findChild(QPushButton, f"recPlay_{b.id}").click()
    tracks, index, autoplay = p.requests[-1]
    assert [t.id for t in tracks] == [a.id, b.id]
    assert index == 1 and autoplay and p.current_track.id == b.id
    page.play_all.click()
    assert p.current_track.id == a.id and p.requests[-1][1] == 0


def test_history_refresh_reranks_without_interrupting(setup):
    page, p, db, a, b, _ = setup
    page.play_all.click()
    db.record_play(b.id)
    page.refresh()
    assert [r.track.id for r in page.results] == [b.id, a.id]
    assert page.results[0].history == 1
    assert p.current_track.id == a.id and len(p.requests) == 1


def test_missing_file_does_not_shift_selected_track(setup):
    from pathlib import Path
    page, p, _, a, b, _ = setup
    Path(a.file_path).unlink()
    page.play_ranked(b.id)
    tracks, index, autoplay = p.requests[-1]
    assert [t.id for t in tracks] == [b.id] and index == 0 and autoplay
    page.refresh()
    assert "excluded" in page.status.text()


def test_empty_mood_and_no_unexpected_play(setup):
    page, p, _, _, _, _ = setup
    event_bus.mood_detected.emit(MoodReading(MoodState.SAD, .9, source="camera"))
    assert not page.results and not page.play_all.isEnabled()
    assert "No playable" in page.status.text() and not p.requests


def test_theme_changes_do_not_override_latest_reading(setup):
    page, p, _, _, _, _ = setup
    for mood in MoodState:
        event_bus.theme_changed.emit(mood)
        assert THEMES[mood].accent in page.styleSheet()
        assert page.mood == MoodState.HAPPY
    assert not p.requests


def test_unchanged_refresh_preserves_cards(setup):
    page, _, _, _, _, _ = setup
    card = page.rows.itemAt(0).widget()
    page.refresh()
    assert page.rows.itemAt(0).widget() is card