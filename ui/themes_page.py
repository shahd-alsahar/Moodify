# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Dynamic mood themes page.
# ========================================

"""Dynamic Mood Themes — owned by Member 1 (member-1-home-themes).

Standalone run (from the repo root):  python -m ui.themes_page
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from config import QSS_TOKENS_PATH


class ThemesPage(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title = QLabel("Dynamic Mood Themes")
        title.setProperty("role", "title")
        layout.addWidget(title)
        layout.addStretch(1)
        # TODO(Member 1): build this page.


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_TOKENS_PATH.read_text(encoding="utf-8"))
    page = ThemesPage()
    page.resize(1100, 720)
    page.show()
    sys.exit(app.exec())
