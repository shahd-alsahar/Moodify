# Moodify Team Assignment
# ========================================
# Owner: Shared
# Branch: main (Pull Request only, frozen Day-0 contracts)
# Task: Shared Contracts, Design Tokens & Contract Tests
# Responsibility: Test shared contracts, event bus and mock providers.
# ========================================

"""Day-0 contract sanity checks. Run: pytest"""
from PySide6.QtCore import QCoreApplication

from shared.event_bus import event_bus
from shared.mocks import (
    AudioAnalyzer, EmotionStream, MockAudioAnalyzer, MockEmotionStream,
    MockPlayer, MockTrackRepository, Player, TrackRepository,
)
from shared.models import (
    GESTURE_ACTION_MAP, GestureEvent, GestureType, MoodState, PlaybackState,
)

_app = QCoreApplication.instance() or QCoreApplication([])


def test_mocks_satisfy_protocols():
    assert isinstance(MockEmotionStream(), EmotionStream)
    assert isinstance(MockTrackRepository(), TrackRepository)
    assert isinstance(MockAudioAnalyzer(), AudioAnalyzer)
    assert isinstance(MockPlayer(), Player)


def test_mood_parse():
    assert MoodState.from_str("happy") is MoodState.HAPPY
    assert MoodState.CALM.key == "calm"


def test_every_gesture_has_an_action():
    assert set(GESTURE_ACTION_MAP) == set(GestureType)

    expected_actions = {
        GestureType.THUMBS_UP: "volume_up",
        GestureType.THUMBS_DOWN: "volume_down",
        GestureType.SWIPE_RIGHT: "next",
        GestureType.SWIPE_LEFT: "previous",
        GestureType.VICTORY: "stop",
        GestureType.OPEN_PALM: "pause",
        GestureType.CLOSED_FIST: "play",
        GestureType.POINT_UP: "volume_up",
    }

    for gesture, expected in expected_actions.items():
        event = GestureEvent.from_gesture(gesture)
        assert event.action.value == expected


def test_mood_stream_publishes_to_bus():
    got = []
    event_bus.mood_detected.connect(got.append)
    MockEmotionStream(seed=1).set_mood(MoodState.SAD)
    assert got and got[-1].mood is MoodState.SAD
    assert abs(sum(got[-1].scores.values()) - 1.0) < 0.01


def test_repository_filters_search_favorites():
    repo = MockTrackRepository()
    assert all(t.mood is MoodState.CALM for t in repo.list_tracks(MoodState.CALM))
    assert repo.search("brass")
    n = len(repo.list_favorites())
    tid = repo.list_tracks()[0].id
    repo.toggle_favorite(tid)
    assert len(repo.list_favorites()) == n + 1


def test_player_flow_and_bus():
    states, tracks = [], []
    event_bus.playback_state_changed.connect(states.append)
    event_bus.track_selected.connect(tracks.append)
    p = MockPlayer(MockTrackRepository().list_tracks())
    p.play(); p.next(); p.pause()
    assert states[-2:] == [PlaybackState.PLAYING, PlaybackState.PAUSED]
    assert tracks and p.current_track is tracks[-1]
    p.set_volume(95); p.change_volume(10)
    assert p.volume == 100


def test_analyzer_is_deterministic():
    a = MockAudioAnalyzer()
    assert a.analyze("music/x.mp3") == a.analyze("music/x.mp3")
