"""Deterministic history tests: no Qt event loop, speakers or real songs."""
from dataclasses import replace

import pytest

from ai.recommender import rank_tracks
from core.listening_history import ListeningHistoryTracker
from database.db_manager import DatabaseManager
from shared.models import AudioFeatures, MoodState, PlaybackState, Track


class Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def disconnect(self, slot):
        self.slots.remove(slot)

    def emit(self, value):
        for slot in list(self.slots):
            slot(value)


class FakePlayer:
    def __init__(self):
        self.track_changed = Signal()
        self.state_changed = Signal()
        self.position_changed = Signal()
        self.current_track = None
        self.state = PlaybackState.STOPPED
        self.position = 0.0
        self.now = 0.0

    def select(self, track):
        self.current_track = track
        self.position = 0.0
        self.track_changed.emit(track)
        self.position_changed.emit(0.0)

    def set_state(self, state):
        self.state = state
        self.state_changed.emit(state)

    def advance(self, seconds):
        self.now += seconds
        self.position += seconds
        self.position_changed.emit(self.position)

    def listen(self, seconds):
        for _ in range(seconds * 2):
            self.advance(0.5)

    def seek(self, position):
        self.position = position
        self.position_changed.emit(position)


@pytest.fixture
def setup():
    db = DatabaseManager(':memory:')
    tracks = [db.add_track(Track(0, title, 'Test', f'music/{title}.wav',
                                mood=MoodState.CALM,
                                features=AudioFeatures(bpm=70, spectral_centroid=1800)))
              for title in ('A', 'B')]
    player = FakePlayer()
    tracker = ListeningHistoryTracker(player, db, clock=lambda: player.now)
    player.select(tracks[0])
    yield db, tracks, player, tracker
    tracker.close()
    db.close()


def count(db, track):
    return db.get_track(track.id).play_count


def test_no_play_while_stopped(setup):
    db, tracks, p, _ = setup
    p.listen(20)
    assert count(db, tracks[0]) == 0


def test_threshold_and_no_double_count(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.listen(9)
    assert count(db, tracks[0]) == 0
    p.listen(1)
    assert count(db, tracks[0]) == tracks[0].play_count == 1
    p.listen(30)
    assert count(db, tracks[0]) == 1


def test_pause_resume_excludes_paused_time(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.listen(4)
    p.set_state(PlaybackState.PAUSED)
    p.now += 60
    p.set_state(PlaybackState.PLAYING)
    p.listen(5)
    assert count(db, tracks[0]) == 0
    p.listen(1)
    assert count(db, tracks[0]) == 1
    p.set_state(PlaybackState.PAUSED)
    p.set_state(PlaybackState.PLAYING)
    p.listen(15)
    assert count(db, tracks[0]) == 1


def test_seek_does_not_credit_jump(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.listen(3)
    p.now += 0.1
    p.seek(100)
    p.seek(1)
    p.listen(6)
    assert count(db, tracks[0]) == 0
    p.listen(1)
    assert count(db, tracks[0]) == 1


def test_switch_track_resets_partial_session(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.listen(9)
    p.select(tracks[1])
    p.listen(1)
    assert [count(db, t) for t in tracks] == [0, 0]
    p.listen(9)
    assert [count(db, t) for t in tracks] == [0, 1]


def test_stop_and_replay_counts_new_session(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.listen(10)
    p.set_state(PlaybackState.STOPPED)
    p.seek(0)
    p.set_state(PlaybackState.PLAYING)
    p.listen(10)
    assert count(db, tracks[0]) == 2


def test_long_gap_not_counted(setup):
    db, tracks, p, _ = setup
    p.set_state(PlaybackState.PLAYING)
    p.advance(20)
    assert count(db, tracks[0]) == 0
    p.listen(10)
    assert count(db, tracks[0]) == 1


def test_history_changes_real_repository_ranking(setup):
    db, tracks, p, _ = setup
    assert rank_tracks(db.list_tracks(), MoodState.CALM)[0].track.id == tracks[0].id
    p.select(tracks[1])
    p.set_state(PlaybackState.PLAYING)
    p.listen(10)
    ranked = rank_tracks(db.list_tracks(), MoodState.CALM)
    assert ranked[0].track.id == tracks[1].id
    assert ranked[0].history == 1.0
    assert ranked[1].history == 0.0


def test_close_disconnects(setup):
    db, tracks, p, tracker = setup
    tracker.close()
    tracker.close()
    p.set_state(PlaybackState.PLAYING)
    p.listen(20)
    assert count(db, tracks[0]) == 0


def test_unknown_track_not_written(setup):
    db, tracks, p, _ = setup
    p.select(replace(tracks[0], id=999))
    p.set_state(PlaybackState.PLAYING)
    p.listen(20)
    assert [count(db, t) for t in tracks] == [0, 0]