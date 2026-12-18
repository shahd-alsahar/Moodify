# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Small shared widgets for the shell, Home, Themes and Settings pages.
# ========================================

"""Small building blocks used by Member 1's pages.

Nothing here has a hard-coded colour: all colours come from the dynamic theme
(core/theme_manager.py) through widget properties such as role="title",
kind="primary", station="true".
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)


def repolish(widget: QWidget) -> None:
    """Re-apply the style sheet after a dynamic property changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


def button(text: str, slot=None, kind: str = "pill") -> QPushButton:
    """Pill button. kind: 'pill' (neutral) or 'primary' (accent colour)."""
    widget = QPushButton(text)
    widget.setProperty("kind", kind)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setMinimumHeight(36)
    if slot is not None:
        widget.clicked.connect(lambda *_: slot())
    return widget


def swatch(color: str, size: int = 22, radius: int = 6) -> QLabel:
    """A small coloured square. The colour is a fixed mood colour, not a theme colour."""
    box = QLabel()
    box.setFixedSize(size, size)
    box.setStyleSheet(f"background: {color}; border: 1px solid rgba(0, 0, 0, 40); "
                      f"border-radius: {radius}px;")
    return box


def divider() -> QFrame:
    line = QFrame()
    line.setProperty("divider", True)
    line.setFixedHeight(1)
    return line


def scroll_page(page: QWidget) -> QVBoxLayout:
    """Put `page` inside a borderless scroll area and return the layout to fill."""
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea(page)
    scroll.setObjectName("M1Scroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    body = QWidget()
    body.setObjectName("M1Body")
    body.setAttribute(Qt.WA_StyledBackground, True)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(32, 28, 32, 28)
    layout.setSpacing(24)
    scroll.setWidget(body)
    outer.addWidget(scroll)
    return layout


def card(spacing: int = 12, margins: int = 20) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setProperty("card", True)
    box = QVBoxLayout(frame)
    box.setContentsMargins(margins, margins, margins, margins)
    box.setSpacing(spacing)
    return frame, box


def setting_row(title: str, hint: str, control: QWidget) -> QHBoxLayout:
    """Left: title + hint. Right: the control."""
    row = QHBoxLayout()
    row.setSpacing(16)
    texts = QVBoxLayout()
    texts.setSpacing(2)
    texts.addWidget(label(title, "subtitle"))
    texts.addWidget(label(hint, "muted", wrap=True))
    row.addLayout(texts, 1)
    row.addWidget(control, 0, Qt.AlignVCenter)
    return row


class ClickableCard(QFrame):
    """A card that behaves like a button: click, Enter or Space emits `clicked`.

    Call `finish()` after adding children so the labels inside do not swallow clicks.
    """

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("station", True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def finish(self) -> "ClickableCard":
        for child in self.findChildren(QWidget):
            if not isinstance(child, QPushButton):
                child.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        return self

    def set_selected(self, selected: bool) -> None:
        if bool(self.property("selected")) != selected:
            self.setProperty("selected", selected)
            repolish(self)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(event)


class ToggleButton(QPushButton):
    """ON / OFF switch drawn by the theme (checked = accent colour)."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("kind", "toggle")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(32)
        self.toggled.connect(self._refresh)
        self.setChecked(checked)
        self._refresh(checked)

    def _refresh(self, checked: bool) -> None:
        self.setText("ON" if checked else "OFF")
