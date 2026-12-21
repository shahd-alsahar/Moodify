# Moodify Team Assignment
# ========================================
# Owner: Member 4
# Branch: member-4-analysis-recs
# Task: Audio Feature Extraction & AI Recommendations
# Responsibility: Test audio feature extraction.
# ========================================
import math

import numpy as np
import pytest
import soundfile as sf

from core.audio_analyzer import LibrosaAnalyzer, classify_mood
from shared.models import AudioFeatures, MoodState


@pytest.fixture(scope="module")
def analyzed_tone(tmp_path_factory):
    """A temporary real WAV fixture; never added to the music database."""
    sr = 22050
    t = np.arange(sr * 3) / sr
    path = tmp_path_factory.mktemp("audio") / "tone.wav"
    sf.write(path, 0.2 * np.sin(2 * np.pi * 440 * t), sr)
    return LibrosaAnalyzer().analyze(str(path))


def test_extracts_real_features(analyzed_tone):
    f = analyzed_tone
    assert isinstance(f, AudioFeatures)
    assert 350 < f.spectral_centroid < 550
    assert f.rms_energy == pytest.approx(0.2 / math.sqrt(2), abs=0.02)
    assert f.zero_crossing_rate == pytest.approx(2 * 440 / 22050, abs=0.005)
    assert math.isfinite(f.bpm) and f.bpm >= 0
    for value in (f.rms_energy, f.zero_crossing_rate, f.valence, f.acousticness):
        assert 0 <= value <= 1
    assert isinstance(f.mood, MoodState)


def test_tempo_from_rhythmic_wav(tmp_path):
    sr = 22050
    y = np.zeros(sr * 12, dtype=np.float32)
    t = np.arange(int(sr * 0.08)) / sr
    pulse = 0.6 * np.sin(2 * np.pi * 160 * t) * np.exp(-45 * t)
    for beat in range(1, 24):
        start = int(beat * sr * 0.5)
        y[start:start + len(pulse)] = pulse
    path = tmp_path / "rhythm.wav"
    sf.write(path, y, sr)
    f = LibrosaAnalyzer().analyze(str(path))
    assert 105 <= f.bpm <= 135


@pytest.mark.parametrize("bpm,energy,valence,centroid,mood", [
    (70, 0.08, 0.50, 1500, MoodState.CALM),
    (115, 0.15, 0.80, 2800, MoodState.HAPPY),
    (150, 0.25, 0.70, 3500, MoodState.ENERGETIC),
    (65, 0.08, 0.20, 1400, MoodState.SAD),
])
def test_classifies_four_moods(bpm, energy, valence, centroid, mood):
    f = AudioFeatures(bpm=bpm, rms_energy=energy, valence=valence,
                      spectral_centroid=centroid, zero_crossing_rate=0.05,
                      acousticness=0.5, mood=None)
    assert classify_mood(f) is mood


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        LibrosaAnalyzer().analyze(str(tmp_path / "missing.wav"))


def test_silence(tmp_path):
    path = tmp_path / "silence.wav"
    sf.write(path, np.zeros(22050), 22050)
    with pytest.raises(ValueError, match="silent"):
        LibrosaAnalyzer().analyze(str(path))


def test_short_audio(tmp_path):
    path = tmp_path / "short.wav"
    sf.write(path, np.ones(100), 22050)
    with pytest.raises(ValueError, match="too short"):
        LibrosaAnalyzer().analyze(str(path))