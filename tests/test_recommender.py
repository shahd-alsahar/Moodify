# Moodify Team Assignment
# Owner: Member 4 | Branch: member-4-analysis-recs
import pytest

from ai.recommender import rank_tracks
from shared.models import AudioFeatures, MoodState, Track


def song(id, bpm=70.0, centroid=1800.0, plays=0, mood=MoodState.CALM,
         analyzed=True):
    f = AudioFeatures(bpm=bpm, spectral_centroid=centroid,
                      zero_crossing_rate=0.05, rms_energy=0.10,
                      valence=0.50, acousticness=0.80, mood=mood) if analyzed else None
    return Track(id=id, title=f'Track {id}', artist='Test',
                 file_path=f'track{id}.wav', duration_sec=10.0,
                 mood=mood, features=f, play_count=plays)


def test_rank_by_acoustic_match():
    near, far = song(1), song(2, bpm=145, centroid=4200)
    results = rank_tracks([far, near], MoodState.CALM)
    assert [r.track.id for r in results] == [1, 2]
    assert results[0].acoustic == pytest.approx(1)
    assert results[0].match_percent == 90


def test_weighted_breakdown():
    r = rank_tracks([song(1, plays=5)], MoodState.CALM, confidence=0.8)[0]
    assert (r.emotion, r.acoustic, r.history) == pytest.approx((0.8, 1, 1))
    assert r.score == pytest.approx(0.9)


def test_history_changes_order():
    low, high = song(1, plays=1), song(2, plays=5)
    results = rank_tracks([low, high], MoodState.CALM)
    assert [r.track.id for r in results] == [2, 1]
    assert [r.history for r in results] == pytest.approx([1, 0.2])


def test_no_history_is_neutral():
    assert rank_tracks([song(1)], MoodState.CALM)[0].history == 0.5


def test_emotion_confidence_and_mismatch():
    match, mismatch = song(1), song(2, mood=MoodState.SAD)
    a, b = rank_tracks([mismatch, match], MoodState.CALM, 0.7)
    assert a.emotion == pytest.approx(0.7)
    assert b.emotion == 0


def test_missing_features():
    r = rank_tracks([song(1, analyzed=False)], MoodState.CALM)[0]
    assert r.acoustic == 0
    assert 'Audio not analyzed' in r.reasons


def test_double_tempo_is_discounted():
    exact, doubled = song(1), song(2, bpm=140)
    a, b = rank_tracks([doubled, exact], MoodState.CALM)
    assert 0 < b.acoustic < a.acoustic
    assert b.acoustic > 0.8


def test_empty_list():
    assert rank_tracks([], MoodState.CALM) == []