"""Shared readout tests; run with the project's existing PySide6 environment."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication
from core.theme_manager import THEMES
from shared.models import AudioFeatures, MoodState
from shared.event_bus import event_bus
from ui.audio_feature_widgets import AudioFeatureReadout, format_feature

app = QApplication.instance() or QApplication([])


@pytest.fixture
def features():
    return AudioFeatures(bpm=118.4, spectral_centroid=2900.0,
                         zero_crossing_rate=.083, rms_energy=.16,
                         valence=.75, acousticness=.42)


def test_full_readout_units(features):
    w = AudioFeatureReadout()
    w.set_features(features)
    assert {k: v.text() for k, v in w.tiles.items()} == {
        "Tempo": "118.4 BPM", "Centroid": "2,900 Hz", "Zero-Crossing": "0.083",
        "RMS Energy": "0.16", "Valence": "0.75", "Acousticness": "0.42",
    }
    w.deleteLater()


def test_compact_readout_compatibility(features):
    w = AudioFeatureReadout(compact=True)
    w.set_features(features, crossfade_seconds=4.0)
    assert {k: v.text() for k, v in w.tiles.items()} == {
        "Tempo": "118 BPM", "Valence": "0.75", "Energy": "0.16", "Crossfade": "4.0s",
    }
    w.set_features(features, crossfade_seconds=0)
    assert w.tiles["Crossfade"].text() == "Off"
    w.deleteLater()


def test_missing_features_clear_previous_values(features):
    w = AudioFeatureReadout()
    w.set_features(features)
    w.set_features(None)
    assert all(v.text() == "—" for v in w.tiles.values())
    w.deleteLater()


def test_invalid_and_zero_values(features):
    features.bpm = float("nan")
    features.spectral_centroid = float("inf")
    features.rms_energy = 0.0
    assert format_feature("Tempo", features) == "—"
    assert format_feature("Centroid", features) == "—"
    assert format_feature("RMS Energy", features) == "0.00"
    assert format_feature("Crossfade", None, crossfade_seconds=-1) == "—"


def test_track_features_can_be_replaced(features):
    w = AudioFeatureReadout(compact=True)
    w.set_features(features, crossfade_seconds=4)
    w.set_features(AudioFeatures(bpm=75, rms_energy=.09), crossfade_seconds=2)
    assert w.tiles["Tempo"].text() == "75 BPM"
    assert w.tiles["Energy"].text() == "0.09"
    assert w.tiles["Crossfade"].text() == "2.0s"
    w.deleteLater()


def test_all_four_themes_preserve_feature_values(features):
    w = AudioFeatureReadout()
    w.set_features(features)
    for mood, palette in THEMES.items():
        event_bus.theme_changed.emit(mood)
        assert palette.surface_alt in w.styleSheet()
        assert palette.ink in w.styleSheet()
        assert w.tiles["Tempo"].text() == "118.4 BPM"
    event_bus.theme_changed.emit(MoodState.CALM)
    w.deleteLater()