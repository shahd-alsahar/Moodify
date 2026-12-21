# Moodify Team Assignment
# ========================================
# Owner: Member 4
# Branch: member-4-analysis-recs
# Task: Audio Feature Extraction & AI Recommendations
# Responsibility: Extract audio features using Librosa.
# ========================================
"""Real audio features and rule-based mood classification.

Valence and acousticness are heuristic estimates, not trained predictions.
Tempo is zero when no usable beat is found.
"""
from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np

from config import BASE_DIR
from shared.models import AudioFeatures, MoodState


def _unit(value: float) -> float:
    return float(np.clip(value, 0.0, 1.0))


def classify_mood(features: AudioFeatures) -> MoodState:
    """Initial heuristic thresholds, to be calibrated on real songs."""
    bpm, energy = features.bpm, features.rms_energy
    if ((bpm >= 135 and energy >= 0.10)
            or (energy >= 0.25 and features.spectral_centroid >= 2200)):
        return MoodState.ENERGETIC
    if features.valence >= 0.62 and (bpm >= 90 or energy >= 0.12):
        return MoodState.HAPPY
    if features.valence <= 0.38:
        return MoodState.SAD
    return MoodState.CALM


def _estimate_valence(chroma: np.ndarray, bpm: float, centroid: float) -> float:
    """Tonal brightness proxy using rotated major/minor pitch profiles."""
    major = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09,
                      2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minor = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
                      2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

    def normalized(values):
        centered = values - np.mean(values)
        return centered / max(float(np.linalg.norm(centered)), 1e-9)

    observed = normalized(np.mean(chroma, axis=1))
    major, minor = normalized(major), normalized(minor)
    major_match = max(float(observed @ np.roll(major, i)) for i in range(12))
    minor_match = max(float(observed @ np.roll(minor, i)) for i in range(12))
    tonal = _unit(0.5 + 1.8 * (major_match - minor_match))
    tempo = _unit((bpm - 55) / 110) if bpm > 0 else 0.5
    brightness = _unit((centroid - 800) / 3200)
    return _unit(0.75 * tonal + 0.15 * tempo + 0.10 * brightness)


class LibrosaAnalyzer:
    """Implements the shared AudioAnalyzer protocol."""

    def __init__(self, sample_rate: int = 22050, max_duration: float = 60.0):
        if sample_rate < 8000 or not np.isfinite(max_duration) or max_duration <= 0:
            raise ValueError("Invalid analysis sample rate or duration")
        self.sample_rate = int(sample_rate)
        self.max_duration = float(max_duration)

    def analyze(self, file_path: str) -> AudioFeatures:
        path = Path(file_path).expanduser()
        if not path.is_absolute():
            path = Path(BASE_DIR) / path
        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")

        # Bound startup cost: analyze the first 60 seconds by default.
        y, sr = librosa.load(str(path), sr=self.sample_rate, mono=True,
                             duration=self.max_duration)
        y = np.asarray(y, dtype=np.float32)
        if y.size < max(2048, int(sr * 0.25)):
            raise ValueError("Audio is empty or too short to analyze")
        if not np.all(np.isfinite(y)):
            raise ValueError("Audio contains invalid samples")
        if float(np.max(np.abs(y))) < 1e-5:
            raise ValueError("Audio is silent")

        hop = 512
        magnitude = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
        centroid = float(np.mean(librosa.feature.spectral_centroid(S=magnitude, sr=sr)))
        zcr = _unit(float(np.mean(librosa.feature.zero_crossing_rate(
            y, frame_length=2048, hop_length=hop))))
        rms = _unit(float(np.mean(librosa.feature.rms(
            y=y, frame_length=2048, hop_length=hop))))
        onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
        tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr,
                                               hop_length=hop)
        # Librosa versions may return a scalar or a one-element array.
        values = np.asarray(tempo).reshape(-1)
        bpm = float(values[0]) if values.size and len(beats) >= 2 else 0.0
        if not np.isfinite(bpm) or bpm < 0:
            bpm = 0.0

        harmonic, percussive = librosa.effects.hpss(y)
        chroma = librosa.feature.chroma_stft(y=harmonic, sr=sr, hop_length=hop)
        valence = _estimate_valence(chroma, bpm, centroid)
        he = float(np.mean(harmonic ** 2))
        pe = float(np.mean(percussive ** 2))
        harmonic_ratio = he / max(he + pe, 1e-12)
        flatness = _unit(float(np.mean(librosa.feature.spectral_flatness(S=magnitude))))
        # Harmonic, less noisy sounds score higher. Not an instrument detector.
        acousticness = _unit(0.55 * harmonic_ratio + 0.25 * (1.0 - flatness)
                             + 0.20 * (1.0 - _unit(centroid / 5000.0)))
        features = AudioFeatures(
            bpm=round(bpm, 2), spectral_centroid=round(centroid, 2),
            zero_crossing_rate=round(zcr, 4), rms_energy=round(rms, 4),
            valence=round(valence, 4), acousticness=round(acousticness, 4),
            mood=None,
        )
        features.mood = classify_mood(features)
        return features