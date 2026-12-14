# Moodify Team Assignment
# ========================================
# Owner: Member 2
# Branch: member-2-camera-ai
# Task: Gramophone Camera, Emotion & Gesture AI
# Responsibility: Hand gesture control page with landmark overlay and action map.
# ========================================

"""Hand Gesture Control — owned by Member 2 (member-2-camera-ai).

Standalone run (from the repo root):  python -m ui.gesture_page
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH


class GesturePage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Hand Gesture Control")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
        # TODO(Member 2): build this page.


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    page = GesturePage()
    page.resize(1100, 720)
    page.show()
    sys.exit(app.exec())
