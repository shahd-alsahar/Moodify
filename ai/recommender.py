# Moodify Team Assignment
# Owner: Member 4 | Branch: member-4-analysis-recs
"""Deterministic mood recommendation scoring (heuristic, not trained ML)."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Iterable

from shared.models import MoodState, Track

# Initial reference profiles: BPM and spectral centroid in Hz.
# These are configurable heuristics, not learned from a labelled corpus.
PROFILES = {
    MoodState.CALM: (70.0, 1800.0),
    MoodState.HAPPY: (118.0, 2900.0),
    MoodState.ENERGETIC: (150.0, 4200.0),
    MoodState.SAD: (65.0, 1500.0),
}
EMOTION_WEIGHT = 0.50
ACOUSTIC_WEIGHT = 0.30
HISTORY_WEIGHT = 0.20


def _unit(value: float) -> float:
    value = float(value)
    return max(0.0, min(1.0, value)) if isfinite(value) else 0.0


def _tempo_similarity(bpm: float, target: float) -> float:
    if not isfinite(bpm) or bpm <= 0:
        return 0.0
    # Beat tracking sometimes reports half/double tempo. Prefer the direct
    # reading but allow a discounted octave match.
    return max(_unit(1 - abs(bpm * factor - target) / 75 - penalty)
               for factor, penalty in ((1, 0), (0.5, 0.15), (2, 0.15)))


@dataclass(frozen=True)
class Recommendation:
    track: Track
    emotion: float
    acoustic: float
    history: float
    reasons: tuple[str, ...]

    @property
    def score(self) -> float:
        return (EMOTION_WEIGHT * self.emotion + ACOUSTIC_WEIGHT * self.acoustic
                + HISTORY_WEIGHT * self.history)

    @property
    def match_percent(self) -> int:
        return round(100 * self.score)


def rank_tracks(tracks: Iterable[Track], mood: MoodState,
                confidence: float = 1.0) -> list[Recommendation]:
    """Rank the supplied candidates. Manual choices use confidence=1.

    play_count is the available history signal. With no plays in the candidate
    set all tracks get the same neutral 0.5 history score, not invented history.
    Missing acoustic features earn no acoustic points.
    """
    candidates = list(tracks)
    max_plays = max((max(0, t.play_count) for t in candidates), default=0)
    target_bpm, target_centroid = PROFILES[mood]
    confidence = _unit(confidence)
    results = []
    for track in candidates:
        features = track.features
        emotion = confidence if track.mood == mood else 0.0
        reasons = [f'{mood.value} mood match'] if track.mood == mood else []
        acoustic = 0.0
        if features is not None:
            tempo = _tempo_similarity(features.bpm, target_bpm)
            centroid = features.spectral_centroid
            spectral = (_unit(1 - abs(centroid - target_centroid) / 2500)
                        if isfinite(centroid) and centroid > 0 else 0.0)
            acoustic = (tempo + spectral) / 2
            if tempo >= 0.70:
                reasons.append('Tempo match')
            if spectral >= 0.70:
                reasons.append('Spectral match')
        else:
            reasons.append('Audio not analyzed')
        plays = max(0, track.play_count)
        history = _unit(plays / max_plays) if max_plays else 0.5
        if plays > 0:
            reasons.append(f'Played {plays} time(s)')
        results.append(Recommendation(track, emotion, acoustic, history, tuple(reasons)))
    return sorted(results, key=lambda r: (-r.score, r.track.title.casefold(), r.track.id))