"""Shared pytest setup: create ONE QApplication before any test module is imported.

GUI pages (QWidget) need a QApplication. If a test file creates a QCoreApplication
first (tests/test_contracts.py does), every later GUI test crashes, because Qt allows
only one application object per process. Creating a QApplication here fixes that
for every member's tests.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
