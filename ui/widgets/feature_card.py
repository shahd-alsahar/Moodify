# Moodify Team Assignment
# ========================================
# Owner: Member 4
# Branch: member-4-analysis-recs
# Task: Audio Feature Extraction & AI Recommendations
# Responsibility: Librosa feature readout card widget.
# ========================================

"""Librosa Feature Card — owned by Member 4 (member-4-analysis-recs).

Standalone run (from the repo root):  python -m ui.widgets.feature_card
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH


class FeatureCard(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Librosa Feature Card")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
        # TODO(Member 4): build this page.


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    page = FeatureCard()
    page.resize(1100, 720)
    page.show()
    sys.exit(app.exec())
