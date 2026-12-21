"""Member 4 — shared, theme-aware audio feature readouts.

The widgets only display analyzed data; they never create a player, run Librosa,
or change the frozen shared models. Crossfade is a player setting, not a feature.
"""
from __future__ import annotations

from math import isfinite

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from core.theme_manager import THEMES
from shared.event_bus import event_bus
from shared.models import MoodState

EMPTY = "—"
COMPACT_FEATURES = ("Tempo", "Valence", "Energy", "Crossfade")
FULL_FEATURES = ("Tempo", "Centroid", "Zero-Crossing", "RMS Energy", "Valence", "Acousticness")
# Keep the existing display labels and units in both Member 3 pages.
FORMATS = {
    "Tempo": ("bpm", ".1f", " BPM"),
    "Centroid": ("spectral_centroid", ",.0f", " Hz"),
    "Zero-Crossing": ("zero_crossing_rate", ".3f", ""),
    "RMS Energy": ("rms_energy", ".2f", ""),
    "Energy": ("rms_energy", ".2f", ""),
    "Valence": ("valence", ".2f", ""),
    "Acousticness": ("acousticness", ".2f", ""),
}


def format_feature(name, features, *, compact=False, crossfade_seconds=None):
    """Format existing values; unknown or nonfinite data is never shown as zero."""
    if name == "Crossfade":
        value = crossfade_seconds
        spec, suffix = ".1f", "s"
    else:
        attr, spec, suffix = FORMATS[name]
        value = getattr(features, attr, None)
        if compact and name == "Tempo":
            spec = ".0f"
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return EMPTY
    if not isfinite(value) or value < 0:
        return EMPTY
    if name == "Crossfade" and value == 0:
        return "Off"
    return format(value, spec) + suffix


class AudioFeatureReadout(QWidget):
    """A compact or detailed feature grid. `tiles` retains the existing label API."""

    def __init__(self, *, compact=False, parent=None):
        super().__init__(parent)
        self.compact = compact
        self.names = COMPACT_FEATURES if compact else FULL_FEATURES
        self.setObjectName("SharedAudioFeatureReadout")
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        self.tiles = {}
        cols = 2 if compact else 3
        for i, name in enumerate(self.names):
            tile = QFrame()
            tile.setObjectName("AudioFeatureTile")
            tile.setMinimumHeight(64)
            box = QVBoxLayout(tile)
            box.setContentsMargins(10, 12, 10, 9)
            box.setSpacing(4)
            heading = QLabel(name)
            heading.setObjectName("AudioFeatureName")
            heading.setWordWrap(True)
            box.addWidget(heading)
            value = QLabel(EMPTY)
            value.setObjectName("AudioFeatureValue")
            value.setProperty("highlight", name in ("Crossfade", "Acousticness"))
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            value.setAccessibleName(name)
            box.addWidget(value)
            self.tiles[name] = value
            grid.addWidget(tile, i // cols, i % cols)
        for col in range(cols):
            grid.setColumnStretch(col, 1)
        self.tiles["Valence"].setToolTip("Heuristic positivity estimate (not a measured emotion).")
        if not compact:
            self.tiles["Acousticness"].setToolTip("Heuristic acousticness estimate, not a calibrated probability.")
        event_bus.theme_changed.connect(self.apply_theme)
        app = QApplication.instance()
        try:
            mood = MoodState.from_str(str(app.property("mood"))) if app else MoodState.CALM
        except ValueError:
            mood = MoodState.CALM
        self.apply_theme(mood)

    def set_features(self, features, *, crossfade_seconds=None):
        for name, label in self.tiles.items():
            label.setText(format_feature(name, features, compact=self.compact,
                                         crossfade_seconds=crossfade_seconds))

    @Slot(object)
    def apply_theme(self, mood):
        if mood not in THEMES:
            return
        p = THEMES[mood]
        # Local QSS overrides Member 3's static page palette for these tiles only.
        self.setStyleSheet(f"""
            QWidget#SharedAudioFeatureReadout {{ background: transparent; }}
            QFrame#AudioFeatureTile {{ background: {p.surface_alt};
                border: 1px solid {p.border}; border-radius: 12px; }}
            QLabel#AudioFeatureName {{ background: transparent; border: none;
                color: {p.muted}; font-size: 11px; font-weight: 600; }}
            QLabel#AudioFeatureValue {{ background: transparent; border: none;
                color: {p.ink}; font-family: 'Consolas'; font-size: 13px; font-weight: 500; }}
            QLabel#AudioFeatureValue[highlight="true"] {{ color: {p.accent}; }}
        """)