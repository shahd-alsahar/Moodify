# Moodify Team Assignment
# ========================================
# Owner: Member 4
# Branch: member-4-analysis-recs
# Task: Audio Feature Extraction & AI Recommendations
# Responsibility: AI mood recommendations page with ranked match cards.
# ========================================

"""AI Mood Recommendations — owned by Member 4 (member-4-analysis-recs).

Standalone run (from the repo root):  python -m ui.recommendations_page
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH


class RecommendationsPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("AI Mood Recommendations")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
        # TODO(Member 4): build this page.


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    page = RecommendationsPage()
    page.resize(1100, 720)
    page.show()
    sys.exit(app.exec())
