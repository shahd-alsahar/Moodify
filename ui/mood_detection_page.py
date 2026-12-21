from __future__ import annotations

import time
import re
import cv2
import mediapipe as mp

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Slot, Signal
from PySide6.QtGui import (
    QImage,
    QPixmap,
    QPainter,
    QPainterPath,
    QPen,
    QBrush,
    QColor,
    QLinearGradient,
    QRadialGradient,
    QPalette,
)
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QComboBox,
    QLineEdit,
    QProgressBar,
    QScrollArea,
    QMessageBox,
    QSizePolicy,
)

from config import CAMERA_INDEX
from ai.camera_manager import CameraManager
from ai.emotion_detector import EmotionDetector
from ai.recommender import rank_tracks
from core.theme_manager import THEMES
from shared.event_bus import event_bus
from shared.models import (
    MoodState,
    MoodReading,
    GestureType,
    GestureEvent,
)


# ---------------------------------------------------------
# COLORS
# ---------------------------------------------------------

PARCHMENT = "#FCF9F0"
SURFACE = "#F6F4EB"
SURFACE_ALT = "#F0EEE5"
OLIVE = "#2C412A"
INK = "#1D1B18"
MUTED = "#6F6E6B"
BRASS = "#BF8D3F"
TANGERINE = "#C7793D"
BORDER = "#E3E3DA"
PLUM = "#6B4A5E"

# Additional theme colors (input fields and disabled states).
FIELD = "#FFFDF8"
DISABLED_BG = "#DDD9CB"
DISABLED_TEXT = "#5F5E5A"


# ---------------------------------------------------------
# GESTURE SETTINGS
# ---------------------------------------------------------

GESTURE_CONFIRMATION_FRAMES = 3
GESTURE_RELEASE_FRAMES = 5
GESTURE_COOLDOWN_SECONDS = 1.3

# Static pointing settings (aspect-corrected image coordinates).
POINT_MIN_HORIZONTAL_RATIO = 0.75
POINT_MIN_LENGTH_RATIO = 0.30
POINT_DEBUG = False
# +1 = right on the displayed camera image; -1 reverses directions.
POINT_DIRECTION_SIGN = 1


# ---------------------------------------------------------
# THEME (PALETTE + PAGE STYLESHEET)
# ---------------------------------------------------------

def shared_theme_colors(palette):
    """Adapt the shared theme palette to this page's existing design roles."""
    def color(names, fallback):
        for name in names:
            value = getattr(palette, name, None)
            if value is not None:
                candidate = QColor(value)
                if candidate.isValid():
                    return candidate.name()
        return fallback

    alt = color(("surface_alt",), SURFACE_ALT)
    bg = color(("background", "bg", "base", "window", "parchment"), alt)
    surface = color(("surface", "card", "panel"), alt)
    accent = color(("accent",), OLIVE)
    secondary = color(("secondary",), BRASS)
    border = color(("border",), BORDER)
    muted = color(("muted",), MUTED)
    ink = color(("text", "ink", "foreground", "fg", "text_primary"), INK)

    def contrast_on(value):
        # WCAG relative luminance: pick whichever of black/white is more legible.
        c = QColor(value)
        def linear(v):
            return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        lum = sum(w * linear(v) for w, v in zip(
            (0.2126, 0.7152, 0.0722), (c.redF(), c.greenF(), c.blueF())))
        return "#000000" if lum > 0.179 else "#FFFFFF"

    # The original olive was used as both an accent background and a text color.
    # Keep text on neutral surfaces readable, and use contrast text on accents.
    on_accent = contrast_on(accent)
    return {
        PARCHMENT: bg, SURFACE: surface, SURFACE_ALT: alt, OLIVE: accent,
        INK: ink, MUTED: muted, BRASS: secondary, BORDER: border,
        FIELD: color(("field", "input_bg"), surface),
        DISABLED_BG: alt, DISABLED_TEXT: muted,
        "#405D3D": accent, "#E8DFC8": alt, "#CFCBBD": border,
        "#E6CDB2": on_accent, "#F6E7C1": on_accent,
        "#FFFFFF": on_accent,
    }, on_accent


def themed_stylesheet(style, colors, on_accent):
    # Replace from the original style in one pass; do not recolor already
    # recolored styles. Distinguish text on accents from page backgrounds.
    # Also replace colors in border declarations and other multi-token values.
    # All replacements are made against the original block to prevent cascades.
    def recolor_block(match):
        block = match.group(0)
        on_solid = bool(re.search(
            r"background(?:-color)?\s*:\s*(?:#2C412A|#405D3D)\s*;", block, re.I))
        def repl(m):
            value = m.group(0).upper()
            prefix = block[:m.start()]
            if re.search(r"(?<![\w-])color\s*:\s*$", prefix, re.I):
                if on_solid or value == PARCHMENT:
                    return on_accent
                if value == OLIVE:
                    return colors[INK]
            return colors.get(value, value)
        return re.sub(r"#[0-9a-fA-F]{6}\b", repl, block)

    if "{" not in style:
        return recolor_block(re.match(r"[\s\S]*", style))
    return re.sub(r"\{[^{}]*\}", recolor_block, style)


def build_light_palette() -> QPalette:
    """
    Explicit light palette for the whole page.

    Qt 6 follows the Windows dark/light app setting. When Windows is in
    dark mode the default palette has WindowText/Text/ButtonText = white.
    Any widget that does not get an explicit stylesheet color (QComboBox,
    QLineEdit, popup lists, QMessageBox, tooltips ...) falls back to that
    white text. Setting every role here removes that dependency.
    """

    palette = QPalette()

    ink = QColor(INK)
    muted = QColor(MUTED)
    white = QColor("#FFFFFF")

    roles = {
        QPalette.ColorRole.Window: QColor(PARCHMENT),
        QPalette.ColorRole.WindowText: ink,
        QPalette.ColorRole.Base: QColor(FIELD),
        QPalette.ColorRole.AlternateBase: QColor(SURFACE_ALT),
        QPalette.ColorRole.Text: ink,
        QPalette.ColorRole.Button: QColor(SURFACE),
        QPalette.ColorRole.ButtonText: ink,
        QPalette.ColorRole.BrightText: white,
        QPalette.ColorRole.ToolTipBase: QColor(OLIVE),
        QPalette.ColorRole.ToolTipText: white,
        QPalette.ColorRole.PlaceholderText: muted,
        QPalette.ColorRole.Highlight: QColor(OLIVE),
        QPalette.ColorRole.HighlightedText: white,
        QPalette.ColorRole.Link: QColor(BRASS),
    }

    for role, color in roles.items():
        palette.setColor(QPalette.ColorGroup.Active, role, color)
        palette.setColor(QPalette.ColorGroup.Inactive, role, color)
        palette.setColor(QPalette.ColorGroup.Disabled, role, color)

    # Disabled controls stay readable (medium brown/gray, never white).
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            role,
            QColor(DISABLED_TEXT)
        )

    return palette


def build_page_stylesheet() -> str:
    """
    One page-level stylesheet. It only uses type selectors for
    text/inputs (so every present and future widget inherits readable
    colors) and object-name selectors for anything that has a background
    or border, so those rules can never leak into child widgets.
    """

    return f"""
        /* ---- Base: readable text everywhere ---- */
        QWidget {{
            color: {INK};
            font-family: "Segoe UI", sans-serif;
        }}

        QWidget#PageContent {{
            background-color: {PARCHMENT};
        }}

        QScrollArea#PageScroll {{
            background-color: {PARCHMENT};
            border: none;
        }}

        /* Labels: never inherit a border or background from a parent frame */
        QLabel {{
            color: {INK};
            background-color: transparent;
            border: none;
        }}

        QLabel:disabled {{
            color: {DISABLED_TEXT};
        }}

        /* ---- Buttons (default = secondary look) ---- */
        QPushButton {{
            color: {INK};
        }}

        QPushButton:disabled {{
            color: {DISABLED_TEXT};
        }}

        /* ---- Inputs ---- */
        QLineEdit {{
            background-color: {FIELD};
            color: {INK};
            border: 1px solid {BRASS};
            border-radius: 8px;
            padding: 7px;
            selection-background-color: {OLIVE};
            selection-color: #FFFFFF;
            placeholder-text-color: {MUTED};
        }}

        QLineEdit:disabled {{
            background-color: {SURFACE_ALT};
            color: {DISABLED_TEXT};
            border: 1px solid {BORDER};
        }}

        QComboBox {{
            background-color: {FIELD};
            color: {INK};
            border: 1px solid {BRASS};
            border-radius: 8px;
            padding: 6px 10px;
            min-height: 20px;
            selection-background-color: {OLIVE};
            selection-color: #FFFFFF;
        }}

        QComboBox:disabled {{
            background-color: {SURFACE_ALT};
            color: {DISABLED_TEXT};
            border: 1px solid {BORDER};
        }}

        QComboBox QAbstractItemView {{
            background-color: {FIELD};
            color: {INK};
            border: 1px solid {BORDER};
            outline: 0;
            selection-background-color: {OLIVE};
            selection-color: #FFFFFF;
        }}

        QComboBox QAbstractItemView::item {{
            color: {INK};
            padding: 6px 10px;
            min-height: 22px;
        }}

        QComboBox QAbstractItemView::item:selected,
        QComboBox QAbstractItemView::item:hover {{
            background-color: {OLIVE};
            color: #FFFFFF;
        }}

        /* ---- Progress bars ---- */
        QProgressBar {{
            color: {INK};
        }}

        /* ---- Scrollbars ---- */
        QScrollBar:vertical {{
            background: {PARCHMENT};
            width: 12px;
            margin: 0;
        }}

        QScrollBar::handle:vertical {{
            background: #CFCBBD;
            border-radius: 5px;
            min-height: 30px;
        }}

        QScrollBar::handle:vertical:hover {{
            background: {BRASS};
        }}

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{
            height: 0;
        }}

        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{
            background: none;
        }}

        /* ---- Tooltips ---- */
        QToolTip {{
            background-color: {OLIVE};
            color: #FFFFFF;
            border: 1px solid {BRASS};
            padding: 5px;
        }}

        /* ---- Message boxes (dialogs opened with this page as parent) ---- */
        QMessageBox {{
            background-color: {PARCHMENT};
        }}

        QMessageBox QLabel {{
            color: {INK};
            background-color: transparent;
        }}

        QMessageBox QPushButton {{
            background-color: {SURFACE};
            color: {INK};
            border: 1px solid {BORDER};
            border-radius: 14px;
            padding: 6px 16px;
            min-width: 80px;
            font-weight: bold;
        }}

        QMessageBox QPushButton:hover {{
            background-color: {SURFACE_ALT};
            border: 1px solid {BRASS};
        }}
    """


# ---------------------------------------------------------
# REUSABLE UI HELPERS
# ---------------------------------------------------------

def make_label(text, size=12, bold=False, color=INK, parent=None):
    label = QLabel(text, parent)
    label.setStyleSheet(
        f"""
        color: {color};
        font-size: {size}px;
        font-weight: {'bold' if bold else 'normal'};
        background: transparent;
        border: none;
        """
    )
    return label


def make_card():
    card = QFrame()
    card.setObjectName("RetroCard")
    card.setStyleSheet(
        f"""
        QFrame#RetroCard {{
            background-color: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 12px;
        }}
        """
    )
    return card


def make_button(text, primary=False):
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setMinimumHeight(34)

    if primary:
        button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {OLIVE};
                color: {PARCHMENT};
                border: 1px solid {OLIVE};
                border-radius: 18px;
                padding: 7px 17px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #405D3D;
            }}
            QPushButton:disabled {{
                background-color: {DISABLED_BG};
                color: {DISABLED_TEXT};
                border: 1px solid {BORDER};
            }}
            """
        )
    else:
        button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {SURFACE};
                color: {INK};
                border: 1px solid {BORDER};
                border-radius: 18px;
                padding: 7px 15px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {SURFACE_ALT};
                border: 1px solid {BRASS};
            }}
            QPushButton:disabled {{
                background-color: {SURFACE_ALT};
                color: {DISABLED_TEXT};
                border: 1px solid {BORDER};
            }}
            """
        )

    return button


def make_pill(text, background=SURFACE_ALT, color=OLIVE):
    pill = QLabel(text)
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setStyleSheet(
        f"""
        QLabel {{
            background-color: {background};
            color: {color};
            border: 1px solid {BORDER};
            border-radius: 10px;
            padding: 5px 9px;
            font-size: 9px;
            font-weight: bold;
        }}
        """
    )
    return pill


# ---------------------------------------------------------
# GRAMOPHONE CAMERA
# ---------------------------------------------------------

class GramophoneCamera(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.frame_pixmap = None
        self.face_box = None

        self.setMinimumSize(280, 280)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

    def set_frame(self, pixmap):
        self.frame_pixmap = pixmap
        self.update()

    def set_detection(self, face_box):
        self.face_box = face_box
        self.update()

    def clear_frame(self):
        self.frame_pixmap = None
        self.face_box = None
        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform
        )

        side = min(self.width(), self.height())
        cx = self.width() / 2
        cy = self.height() / 2

        outer_radius = side * 0.43

        brass_gradient = QRadialGradient(
            QPointF(
                cx - outer_radius * 0.25,
                cy - outer_radius * 0.35
            ),
            outer_radius * 1.6
        )

        brass_gradient.setColorAt(0.0, QColor("#F8D98C"))
        brass_gradient.setColorAt(0.35, QColor("#D8A94F"))
        brass_gradient.setColorAt(0.72, QColor("#A86F26"))
        brass_gradient.setColorAt(1.0, QColor("#E9C477"))

        painter.setPen(QPen(QColor("#98651F"), 2))
        painter.setBrush(QBrush(brass_gradient))

        painter.drawEllipse(
            QRectF(
                cx - outer_radius,
                cy - outer_radius,
                outer_radius * 2,
                outer_radius * 2
            )
        )

        for factor, color, width in [
            (0.93, "#F6D88E", 2),
            (0.88, "#996A28", 2),
            (0.82, "#EBC16E", 3),
            (0.76, "#98651F", 1),
        ]:
            radius = outer_radius * factor

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(color), width))

            painter.drawEllipse(
                QRectF(
                    cx - radius,
                    cy - radius,
                    radius * 2,
                    radius * 2
                )
            )

        aperture_radius = outer_radius * 0.68

        aperture_rect = QRectF(
            cx - aperture_radius,
            cy - aperture_radius,
            aperture_radius * 2,
            aperture_radius * 2
        )

        aperture_gradient = QRadialGradient(
            QPointF(cx, cy),
            aperture_radius
        )

        aperture_gradient.setColorAt(0, QColor("#172519"))
        aperture_gradient.setColorAt(1, QColor("#070B08"))

        painter.setPen(QPen(QColor("#E7C477"), 3))
        painter.setBrush(QBrush(aperture_gradient))
        painter.drawEllipse(aperture_rect)

        if self.frame_pixmap is not None:

            diameter = int(aperture_radius * 1.72)

            scaled = self.frame_pixmap.scaled(
                diameter,
                diameter,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )

            crop_x = (scaled.width() - diameter) // 2
            crop_y = (scaled.height() - diameter) // 2

            cropped = scaled.copy(
                crop_x,
                crop_y,
                diameter,
                diameter
            )

            image_rect = QRectF(
                cx - diameter / 2,
                cy - diameter / 2,
                diameter,
                diameter
            )

            clip = QPainterPath()
            clip.addEllipse(image_rect)

            painter.save()
            painter.setClipPath(clip)

            painter.drawPixmap(
                image_rect,
                cropped,
                QRectF(cropped.rect())
            )

            if self.face_box is not None:

                x, y, w, h = self.face_box

                source_w = self.frame_pixmap.width()
                source_h = self.frame_pixmap.height()

                scale = max(
                    diameter / source_w,
                    diameter / source_h
                )

                crop_x = (source_w * scale - diameter) / 2
                crop_y = (source_h * scale - diameter) / 2

                left = image_rect.left() + x * scale - crop_x
                top = image_rect.top() + y * scale - crop_y

                right = left + w * scale
                bottom = top + h * scale

                corner = min(
                    22,
                    w * scale * 0.25,
                    h * scale * 0.25
                )

                pen = QPen(QColor("#F5D27C"), 3)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)

                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)

                painter.drawLine(
                    QPointF(left, top),
                    QPointF(left + corner, top)
                )
                painter.drawLine(
                    QPointF(left, top),
                    QPointF(left, top + corner)
                )

                painter.drawLine(
                    QPointF(right, top),
                    QPointF(right - corner, top)
                )
                painter.drawLine(
                    QPointF(right, top),
                    QPointF(right, top + corner)
                )

                painter.drawLine(
                    QPointF(left, bottom),
                    QPointF(left + corner, bottom)
                )
                painter.drawLine(
                    QPointF(left, bottom),
                    QPointF(left, bottom - corner)
                )

                painter.drawLine(
                    QPointF(right, bottom),
                    QPointF(right - corner, bottom)
                )
                painter.drawLine(
                    QPointF(right, bottom),
                    QPointF(right, bottom - corner)
                )

            painter.restore()

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#F0D28A"), 3))
            painter.drawEllipse(image_rect)

        else:

            painter.setPen(QPen(QColor("#E7C477"), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)

            painter.drawEllipse(
                QRectF(
                    cx - aperture_radius * 0.45,
                    cy - aperture_radius * 0.45,
                    aperture_radius * 0.9,
                    aperture_radius * 0.9
                )
            )

            painter.setPen(QColor(PARCHMENT))
            painter.drawText(
                aperture_rect,
                Qt.AlignmentFlag.AlignCenter,
                "CAMERA OFF"
            )

        painter.setPen(Qt.PenStyle.NoPen)

        connector_gradient = QLinearGradient(
            cx - 15,
            cy + outer_radius * 0.85,
            cx + 15,
            cy + outer_radius * 1.1
        )

        connector_gradient.setColorAt(0, QColor("#98651F"))
        connector_gradient.setColorAt(0.5, QColor("#F1CC78"))
        connector_gradient.setColorAt(1, QColor("#98651F"))

        painter.setBrush(QBrush(connector_gradient))

        painter.drawRoundedRect(
            QRectF(
                cx - side * 0.055,
                cy + outer_radius * 0.85,
                side * 0.11,
                side * 0.18
            ),
            5,
            5
        )

        painter.end()


# ---------------------------------------------------------
# MAIN PAGE
# ---------------------------------------------------------

class MatchedTrackRow(QFrame):
    """Double-click anywhere on the row to start its song."""
    activated = Signal()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class MoodDetectionPage(QWidget):

    def __init__(self, parent=None, repo=None, player=None):
        super().__init__(parent)

        # Use the existing services from main.py; never create another player or DB.
        self.repo = repo
        self.player = player
        self.matched_tracks = []
        self.matched_scores = {}
        self.current_mood_source = None
        self._theme_palette = THEMES[MoodState.CALM]
        self._theme_colors, self._on_accent = shared_theme_colors(self._theme_palette)

        self.camera_manager = CameraManager(
            camera_index=CAMERA_INDEX,
            width=640,
            height=480
        )

        self.emotion_detector = EmotionDetector(
            self.camera_manager,
            interval=0.7,
            scan_samples=3
        )

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades
            + "haarcascade_frontalface_default.xml"
        )

        self.preview_frame_count = 0
        self.face_box = None

        # Gesture recognition state.
        self.gesture_active = False
        self.hands = None
        self.mp_hands = None

        self.hand_points = []
        self.hand_connections = []

        self.gesture_frame_count = 0

        self.gesture_candidate = None
        self.gesture_candidate_count = 0

        self.last_emitted_gesture = None
        self.gesture_release_count = 0
        self.last_gesture_time = 0.0
        self.gesture_aspect_ratio = 4 / 3

        self.camera_timer = QTimer(self)
        self.camera_timer.timeout.connect(
            self.update_camera_preview
        )

        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(
            self.check_scan_status
        )

        self.feed_paused = False
        self.scan_in_progress = False
        self.mood_detected = False
        self._camera_autoplay_pending = False

        self.current_mood = None
        self.current_confidence = 0.0

        event_bus.mood_detected.connect(
            self.on_mood_detected
        )

        self.build_ui()
        event_bus.theme_changed.connect(self.on_theme_changed)
        self.update_controls()

    # -----------------------------------------------------
    # PAGE BUILD
    # -----------------------------------------------------

    def build_ui(self):

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("PageScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)

        outer_layout.addWidget(self.scroll)

        self.content = QWidget()
        self.content.setObjectName("PageContent")

        self.scroll.setWidget(self.content)

        page = QVBoxLayout(self.content)
        page.setContentsMargins(24, 16, 24, 24)
        page.setSpacing(14)

        self.build_heading(page)
        self.build_main_columns(page)

        self.apply_theme()

    def apply_theme(self):
        """Recolor local styles with the palette used by the main window."""
        colors, on_accent = self._theme_colors, self._on_accent
        palette = build_light_palette()
        roles = {
            QPalette.ColorRole.Window: colors[PARCHMENT],
            QPalette.ColorRole.WindowText: colors[INK],
            QPalette.ColorRole.Base: colors[FIELD],
            QPalette.ColorRole.AlternateBase: colors[SURFACE_ALT],
            QPalette.ColorRole.Text: colors[INK],
            QPalette.ColorRole.Button: colors[SURFACE],
            QPalette.ColorRole.ButtonText: colors[INK],
            QPalette.ColorRole.ToolTipBase: colors[OLIVE],
            QPalette.ColorRole.ToolTipText: on_accent,
            QPalette.ColorRole.PlaceholderText: colors[MUTED],
            QPalette.ColorRole.Highlight: colors[OLIVE],
            QPalette.ColorRole.HighlightedText: on_accent,
            QPalette.ColorRole.Link: colors[BRASS],
        }
        for role, color in roles.items():
            for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive,
                          QPalette.ColorGroup.Disabled):
                palette.setColor(group, role, QColor(color))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                     QPalette.ColorRole.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors[MUTED]))
        self.setPalette(palette)
        self.scroll.viewport().setPalette(palette)
        self.scroll.viewport().setAutoFillBackground(True)
        self.setStyleSheet(themed_stylesheet(build_page_stylesheet(), colors, on_accent))
        self._theme_subtree(self.content)
        self._apply_camera_source_theme(palette)
        for mood, bar in self.mood_bars.items():
            mood_accent = QColor(THEMES[mood].accent).name()
            bar.setStyleSheet(
                f"QProgressBar {{background: {colors[BORDER]}; border: none; border-radius: 3px;}}"
                f"QProgressBar::chunk {{background: {mood_accent}; border-radius: 3px;}}")
        self.gramophone_camera.update()

    def _apply_camera_source_theme(self, palette):
        """Keep the selected camera label readable in every shared theme."""
        colors = self._theme_colors
        background = colors[FIELD]

        def luminance(value):
            c = QColor(value)
            def linear(v):
                return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
            return sum(w * linear(v) for w, v in zip(
                (0.2126, 0.7152, 0.0722), (c.redF(), c.greenF(), c.blueF())))

        def readable_text(bg, preferred):
            a, b = sorted((luminance(bg), luminance(preferred)))
            if (b + 0.05) / (a + 0.05) >= 4.5:
                return preferred
            return "#000000" if luminance(bg) >= 0.179 else "#FFFFFF"

        foreground = readable_text(background, colors[INK])
        disabled_bg = colors[SURFACE_ALT]
        disabled_fg = readable_text(disabled_bg, colors[MUTED])
        combo_palette = QPalette(palette)
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive,
                      QPalette.ColorGroup.Disabled):
            disabled = group == QPalette.ColorGroup.Disabled
            fg = disabled_fg if disabled else foreground
            bg = disabled_bg if disabled else background
            for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                         QPalette.ColorRole.WindowText):
                combo_palette.setColor(group, role, QColor(fg))
            for role in (QPalette.ColorRole.Base, QPalette.ColorRole.Button,
                         QPalette.ColorRole.Window):
                combo_palette.setColor(group, role, QColor(bg))

        self.source_combo.setPalette(combo_palette)
        self.source_combo.view().setPalette(combo_palette)
        # Explicit local text/base colors override inherited/global QSS.
        self.ip_input.setPalette(combo_palette)
        self.ip_input.setStyleSheet(f"""
            QLineEdit#MoodCameraIP {{
                color: {foreground}; background-color: {background};
                border: 1px solid {colors[BORDER]}; border-radius: 8px;
                padding: 7px 10px;
                selection-color: {self._on_accent};
                selection-background-color: {colors[OLIVE]};
                placeholder-text-color: {colors[MUTED]};
            }}
            QLineEdit#MoodCameraIP:focus {{ border: 1px solid {colors[OLIVE]}; }}
            QLineEdit#MoodCameraIP:disabled {{
                color: {disabled_fg}; background-color: {disabled_bg};
            }}
        """)
        # Apply last, directly to this widget, so app-level QSS cannot hide
        # the closed combo box's current text.
        self.source_combo.setStyleSheet(f"""
            QComboBox#MoodCameraSource {{
                color: {foreground};
                background-color: {background};
                border: 1px solid {colors[BORDER]};
                border-radius: 8px;
                padding: 6px 30px 6px 10px;
                min-height: 20px;
                selection-color: {foreground};
                selection-background-color: {background};
            }}
            QComboBox#MoodCameraSource:disabled {{
                color: {disabled_fg};
                background-color: {disabled_bg};
            }}
            QComboBox#MoodCameraSource::drop-down {{
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                border: none;
            }}
            QComboBox#MoodCameraSource QAbstractItemView {{
                color: {foreground};
                background-color: {background};
                border: 1px solid {colors[BORDER]};
                selection-color: {self._on_accent};
                selection-background-color: {colors[OLIVE]};
            }}
            QComboBox#MoodCameraSource QAbstractItemView::item {{
                color: {foreground};
                padding: 6px 10px;
            }}
            QComboBox#MoodCameraSource QAbstractItemView::item:selected,
            QComboBox#MoodCameraSource QAbstractItemView::item:hover {{
                color: {self._on_accent};
                background-color: {colors[OLIVE]};
            }}
        """)

    def _theme_subtree(self, root):
        for widget in [root, *root.findChildren(QWidget)]:
            if (widget is self.ip_input or widget is self.source_combo
                    or widget is self.source_combo.view() or self.source_combo.isAncestorOf(widget)):
                continue  # Camera inputs receive their own contrast-safe theme.
            original = widget.property("moodifyOriginalStyle")
            if original is None:
                original = widget.styleSheet()
                if not original:
                    continue
                widget.setProperty("moodifyOriginalStyle", original)
            widget.setStyleSheet(themed_stylesheet(
                original, self._theme_colors, self._on_accent))

    def _set_theme_palette(self, palette):
        self._theme_palette = palette
        self._theme_colors, self._on_accent = shared_theme_colors(palette)
        self.apply_theme()

    @Slot(object)
    def on_theme_changed(self, mood):
        if mood in THEMES:
            self._set_theme_palette(THEMES[mood])

    def showEvent(self, event):
        super().showEvent(event)
        # The shell supplies the persisted/selected theme, even if its first
        # theme_changed signal happened before this page was registered.
        manager = getattr(self.window(), "theme_manager", None)
        palette = getattr(manager, "palette", None)
        if palette is not None:
            self._set_theme_palette(palette)

    # -----------------------------------------------------
    # HEADING
    # -----------------------------------------------------

    def build_heading(self, parent_layout):

        row = QHBoxLayout()

        left = QVBoxLayout()
        left.setSpacing(3)

        left.addWidget(
            make_label("Gramophone Mood Sensor", 23, True, INK)
        )

        left.addWidget(
            make_label(
                "Real-time facial emotion and hand gesture recognition framed inside the acoustic horn.",
                10,
                False,
                MUTED
            )
        )

        # Keep page-local camera and mood indicators without a second navbar.
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.top_camera_status = make_pill(
            "● CAM OFF", SURFACE_ALT, MUTED
        )
        self.top_mood_status = make_pill(
            "MOOD: --", SURFACE_ALT, MUTED
        )
        status_row.addWidget(self.top_camera_status)
        status_row.addWidget(self.top_mood_status)
        status_row.addStretch()
        left.addLayout(status_row)

        row.addLayout(left)
        row.addStretch()

        self.pause_button = make_button("Ⅱ  Pause Feed", False)
        self.pause_button.clicked.connect(self.toggle_feed)

        self.scan_button = make_button("◎  Scan Mood", True)
        self.scan_button.clicked.connect(self.scan_mood)

        row.addWidget(self.pause_button)
        row.addWidget(self.scan_button)

        parent_layout.addLayout(row)

    # -----------------------------------------------------
    # THREE COLUMNS
    # -----------------------------------------------------

    def build_main_columns(self, parent_layout):

        columns = QGridLayout()
        columns.setHorizontalSpacing(14)
        columns.setVerticalSpacing(12)

        columns.setColumnStretch(0, 4)
        columns.setColumnStretch(1, 7)
        columns.setColumnStretch(2, 5)

        columns.addWidget(self.build_emotion_card(), 0, 0)
        columns.addWidget(self.build_camera_card(), 0, 1)
        columns.addWidget(self.build_songs_card(), 0, 2)
        columns.addWidget(self.build_gesture_card(), 1, 0)

        parent_layout.addLayout(columns)
        parent_layout.addStretch()

    # -----------------------------------------------------
    # LEFT: EMOTION READOUT
    # -----------------------------------------------------

    def build_emotion_card(self):

        card = make_card()
        card.setMinimumWidth(210)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(9)

        layout.addWidget(make_label("Emotion Readout", 13, True))
        layout.addWidget(make_label("DeepFace · OpenCV", 9, False, MUTED))

        self.readout_confidence = make_label(
            " --%", 20, True, BRASS
        )
        layout.addWidget(self.readout_confidence)

        self.readout_status = make_label(
            "Waiting for scan", 9, False, MUTED
        )
        layout.addWidget(self.readout_status)
        layout.addSpacing(4)

        self.mood_bars = {}
        self.mood_percentages = {}

        mood_colors = {
            MoodState.CALM: OLIVE,
            MoodState.HAPPY: BRASS,
            MoodState.ENERGETIC: TANGERINE,
            MoodState.SAD: PLUM,
        }

        for mood in MoodState:

            name_row = QHBoxLayout()

            name = make_label(mood.value, 10, True)
            percentage = make_label("0%", 9, True, MUTED)

            name_row.addWidget(name)
            name_row.addStretch()
            name_row.addWidget(percentage)

            layout.addLayout(name_row)

            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(6)

            bar.setStyleSheet(
                f"""
                QProgressBar {{
                    background: {BORDER};
                    color: {INK};
                    border: none;
                    border-radius: 3px;
                }}
                QProgressBar::chunk {{
                    background: {mood_colors[mood]};
                    border-radius: 3px;
                }}
                """
            )

            layout.addWidget(bar)

            self.mood_bars[mood] = bar
            self.mood_percentages[mood] = percentage

        layout.addSpacing(8)
        layout.addWidget(
            make_label("SELECT MOOD MANUALLY", 8, True, MUTED)
        )

        manual_grid = QGridLayout()
        manual_grid.setSpacing(4)
        self.manual_mood_buttons = {}

        for index, mood in enumerate(MoodState):

            button = QPushButton(mood.value)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.setStyleSheet(
                f"""
                QPushButton {{
                    background: {SURFACE_ALT};
                    color: {OLIVE};
                    border: 1px solid {BORDER};
                    border-radius: 9px;
                    padding: 5px 4px;
                    font-size: 8px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background: #E8DFC8;
                }}
                QPushButton:checked {{
                    background: {OLIVE};
                    color: {PARCHMENT};
                    border: 1px solid {BRASS};
                }}
                QPushButton:disabled {{
                    background: {SURFACE_ALT};
                    color: {DISABLED_TEXT};
                }}
                """
            )

            button.clicked.connect(
                lambda checked=False, selected=mood:
                    self.select_manual_mood(selected)
            )

            self.manual_mood_buttons[mood] = button
            manual_grid.addWidget(button, index // 2, index % 2)

        layout.addLayout(manual_grid)

        return card

    # -----------------------------------------------------
    # LEFT: GESTURE CONTROL
    # -----------------------------------------------------

    def build_gesture_card(self):

        card = make_card()

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 13, 14, 13)
        layout.setSpacing(8)

        title_row = QHBoxLayout()

        title_row.addWidget(
            make_label("Gesture Control", 13, True)
        )
        title_row.addStretch()
        title_row.addWidget(make_label("✋", 15, False, BRASS))

        layout.addLayout(title_row)

        self.gesture_engine_status = make_label(
            "MediaPipe · Locked", 9, False, MUTED
        )
        layout.addWidget(self.gesture_engine_status)

        self.gesture_status = make_pill(
            "SCAN MOOD FIRST", SURFACE_ALT, MUTED
        )
        layout.addWidget(self.gesture_status)

        gestures = [
            ("👍 Thumbs Up", "Volume +10%"),
            ("👎 Thumbs Down", "Volume -10%"),
            ("👉 Point Right", "Next Song"),
            ("👈 Point Left", "Previous Song"),
            ("✌️ Victory", "Stop Music"),
            ("✋ Open Palm", "Pause Music"),
            ("✊ Closed Fist", "Play / Resume"),
        ]

        for gesture, action in gestures:

            row = QHBoxLayout()

            row.addWidget(make_label(gesture, 9, False, INK))
            row.addStretch()
            row.addWidget(make_label(action, 9, True, OLIVE))

            layout.addLayout(row)

        return card

    # -----------------------------------------------------
    # CENTER: CAMERA
    # -----------------------------------------------------

    def build_camera_card(self):

        card = make_card()
        card.setMinimumWidth(300)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(7)

        top_row = QHBoxLayout()

        top_row.addWidget(
            make_pill("● HORN APERTURE · LIVE", SURFACE_ALT, BRASS)
        )
        top_row.addStretch()

        self.camera_mood_pill = make_pill(
            "Mood: --", SURFACE_ALT, OLIVE
        )
        top_row.addWidget(self.camera_mood_pill)

        self.detection_status_pill = make_pill(
            "CAMERA OFF", SURFACE_ALT, MUTED
        )
        top_row.addWidget(self.detection_status_pill)

        layout.addLayout(top_row)

        self.gramophone_camera = GramophoneCamera()
        self.gramophone_camera.setMinimumSize(270, 270)
        self.gramophone_camera.setMaximumHeight(330)

        layout.addWidget(
            self.gramophone_camera,
            1,
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        rpm_frame = QFrame()
        rpm_frame.setObjectName("RpmPanel")

        # Scoped by object name: the olive background and 2px brass
        # border must not cascade onto the labels inside the panel.
        rpm_frame.setStyleSheet(
            f"""
            QFrame#RpmPanel {{
                background: {OLIVE};
                border: 2px solid {BRASS};
                border-radius: 10px;
            }}
            """
        )

        rpm_layout = QHBoxLayout(rpm_frame)
        rpm_layout.setContentsMargins(12, 8, 12, 8)

        rpm_layout.addWidget(
            make_label("◉", 20, True, BRASS)
        )

        rpm_text_layout = QVBoxLayout()
        rpm_text_layout.setSpacing(1)

        rpm_text_layout.addWidget(
            make_label("33% RPM", 12, True, PARCHMENT)
        )
        rpm_text_layout.addWidget(
            make_label("AUTO-CROSSFADE", 8, False, "#E6CDB2")
        )

        rpm_layout.addLayout(rpm_text_layout)
        rpm_layout.addStretch()

        self.live_indicator = make_pill(
            "● LIVE", "#405D3D", "#F6E7C1"
        )
        rpm_layout.addWidget(self.live_indicator)

        layout.addWidget(rpm_frame)

        layout.addWidget(
            make_label(
                "Moodify samples facial landmarks to analyze your mood.",
                9,
                False,
                MUTED
            ),
            alignment=Qt.AlignmentFlag.AlignCenter
        )

        source_row = QHBoxLayout()

        self.source_combo = QComboBox()
        self.source_combo.setObjectName("MoodCameraSource")
        self.source_combo.addItem("Built-in Webcam", "webcam")
        self.source_combo.addItem("IP Webcam", "ip")

        self.source_combo.currentIndexChanged.connect(
            self.on_source_changed
        )

        source_row.addWidget(self.source_combo)

        self.camera_button = make_button("Start Camera", False)
        self.camera_button.clicked.connect(self.toggle_camera)

        source_row.addWidget(self.camera_button)
        layout.addLayout(source_row)

        self.ip_input = QLineEdit()
        self.ip_input.setObjectName("MoodCameraIP")
        self.ip_input.setPlaceholderText(
            "http://192.168.x.x:8080/video"
        )
        self.ip_input.setVisible(False)

        layout.addWidget(self.ip_input)

        return card

    # -----------------------------------------------------
    # RIGHT: MATCHED SONGS
    # -----------------------------------------------------

    def build_songs_card(self):

        card = make_card()
        card.setMinimumWidth(220)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(13, 14, 13, 14)
        layout.setSpacing(10)

        heading_row = QHBoxLayout()
        self.songs_title = make_label("Matched for your mood", 12, True)
        heading_row.addWidget(self.songs_title)
        heading_row.addStretch()
        self.songs_count = make_pill("0 SONGS", SURFACE_ALT, MUTED)
        heading_row.addWidget(self.songs_count)
        layout.addLayout(heading_row)

        self.songs_subtitle = make_label("Scan or select your mood to find music.", 9, False, MUTED)
        self.songs_subtitle.setWordWrap(True)
        layout.addWidget(self.songs_subtitle)

        self.track_rows = []
        self.matched_rows_layout = QVBoxLayout()
        self.matched_rows_layout.setSpacing(7)
        layout.addLayout(self.matched_rows_layout)
        layout.addStretch()

        self.songs_note = make_label("", 8, False, MUTED)
        self.songs_note.setWordWrap(True)
        layout.addWidget(self.songs_note)

        self.play_mix_button = make_button("▶  Play Mix", True)
        self.play_mix_button.setEnabled(False)
        self.play_mix_button.clicked.connect(self.play_matched_mix)
        layout.addWidget(self.play_mix_button)

        self.clear_matched_songs("Scan or select your mood to find music.")
        return card

    def clear_matched_songs(self, message):
        self.matched_tracks = []
        self.matched_scores = {}
        while self.matched_rows_layout.count():
            item = self.matched_rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.track_rows.clear()
        self.songs_title.setText("Matched for your mood")
        self.songs_count.setText("0 SONGS")
        self.songs_subtitle.setText(message)
        self.songs_note.setText("")
        self.play_mix_button.setEnabled(False)
        self.play_mix_button.setToolTip("Scan or select a mood and find matching songs first.")

    def refresh_matched_songs(self, mood):
        self.clear_matched_songs("Finding matching songs...")
        self.songs_title.setText(f"Matched for {mood.value}")

        if self.repo is None:
            self.songs_subtitle.setText("Music library is not connected.")
            return

        try:
            ranked = rank_tracks(self.repo.list_tracks(mood), mood, self.current_confidence)
            self.matched_tracks = [result.track for result in ranked]
            self.matched_scores = {id(result.track): result.match_percent for result in ranked}
        except Exception as error:
            self.songs_subtitle.setText("Could not load songs from the library.")
            print(f"[MOOD MUSIC ERROR] {error}")
            return

        count = len(self.matched_tracks)
        self.songs_count.setText(f"{count} SONG" if count == 1 else f"{count} SONGS")
        if not count:
            self.songs_subtitle.setText(f"No {mood.value} songs in the library yet.")
            self.songs_note.setText("Add and classify songs in the library, then select or scan again.")
            return

        # Show a compact preview; Play Mix uses the entire matching list.
        preview = self.matched_tracks[:5]
        self.songs_subtitle.setText(f"{count} matching song(s), ranked by match score.")
        for song in preview:
            self.add_matched_song_row(song)

        if count > len(preview):
            self.songs_note.setText(f"Showing {len(preview)} of {count}. Double-click to play; Play Mix queues all.")
        else:
            self.songs_note.setText("Double-click a song to play. Play Mix queues all matches.")

        self.play_mix_button.setEnabled(self.player is not None)
        self.play_mix_button.setToolTip(
            "Play all matching songs" if self.player is not None
            else "Audio player is not connected."
        )
        if self.player is None:
            self.songs_note.setText("Audio player is not connected.")
        print(f"[MOOD MUSIC] {mood.value}: {count} matching song(s)")

    def add_matched_song_row(self, song):
        track = MatchedTrackRow()
        if self.player is not None:
            track.setCursor(Qt.CursorShape.PointingHandCursor)
            track.setToolTip("Double-click to play this song")
            track.activated.connect(lambda selected=song: self.play_matched_track(selected))
        track.setObjectName("TrackRow")
        track.setStyleSheet(
            f"""
            QFrame#TrackRow {{
                background: {SURFACE_ALT};
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
            """
        )
        track_layout = QHBoxLayout(track)
        track_layout.setContentsMargins(7, 7, 7, 7)
        track_layout.setSpacing(7)

        album = QLabel("♫")
        album.setFixedSize(32, 32)
        album.setAlignment(Qt.AlignmentFlag.AlignCenter)
        album.setStyleSheet(
            f"""
            QLabel {{
                background: {OLIVE};
                color: {BRASS};
                border: none;
                border-radius: 5px;
                font-size: 18px;
            }}
            """
        )
        features = song.features
        bpm = f"{features.bpm:.0f} BPM" if features and features.bpm > 0 else "BPM --"
        seconds = max(0, int(song.duration_sec))
        duration = f"{seconds // 60:02d}:{seconds % 60:02d}" if seconds else "--:--"

        info = QVBoxLayout()
        info.setSpacing(2)
        title = make_label(song.title or "Unknown Title", 9, True)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        info.addWidget(title)
        score = self.matched_scores.get(id(song))
        match = f" · {score}% match" if score is not None else ""
        artist = make_label(f"{song.artist or 'Unknown Artist'} · {bpm}{match}", 8, False, MUTED)
        artist.setTextFormat(Qt.TextFormat.PlainText)
        artist.setWordWrap(True)
        info.addWidget(artist)

        track_layout.addWidget(album)
        track_layout.addLayout(info, 1)
        track_layout.addWidget(make_label(duration, 8, True, MUTED))
        # Let the frame receive double-clicks even over text and album labels.
        for child in track.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.matched_rows_layout.addWidget(track)
        self.track_rows.append(track)
        self._theme_subtree(track)

    @Slot()
    def play_matched_mix(self):
        self._play_matched_tracks()

    def play_matched_track(self, song):
        self._play_matched_tracks(selected=song)

    def _play_matched_tracks(self, selected=None):
        if self.player is None or not self.matched_tracks:
            return
        try:
            tracks = list(self.matched_tracks)
            # Match the real player's validation before calculating start_index;
            # otherwise a missing file before the chosen song shifts the index.
            is_playable = getattr(self.player, "is_playable", None)
            if callable(is_playable):
                tracks = [track for track in tracks if is_playable(track)]
            if not tracks:
                self.songs_note.setText("No playable audio files found for this mix.")
                return
            start_index = 0
            if selected is not None:
                start_index = next((i for i, track in enumerate(tracks)
                                    if track is selected), None)
                if start_index is None:
                    self.songs_note.setText("This song is no longer available or playable.")
                    return
            self.player.set_queue(tracks, start_index=start_index, autoplay=True)
            count = len(self.player.queue)
            if count:
                requested = tracks[start_index]
                self.songs_note.setText(f"Playback requested: {requested.title}")
            else:
                self.songs_note.setText("No playable audio files found for this mix.")
            print(f"[MOOD MUSIC] Playback requested: {count} song(s) queued")
        except Exception as error:
            self.songs_note.setText("Could not play this mix. Check the audio files.")
            print(f"[MOOD PLAY ERROR] {error}")

    # -----------------------------------------------------
    # GESTURE RECOGNITION
    # -----------------------------------------------------

    def activate_gesture_engine(self):

        if self.gesture_active:
            return

        if not self.camera_manager.is_running():
            return

        try:

            self.mp_hands = mp.solutions.hands

            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=1,
                model_complexity=0,
                min_detection_confidence=0.65,
                min_tracking_confidence=0.55
            )

            self.hand_connections = list(
                self.mp_hands.HAND_CONNECTIONS
            )

            self.gesture_active = True

            self.hand_points = []
            self.gesture_frame_count = 0

            self.gesture_candidate = None
            self.gesture_candidate_count = 0

            self.last_emitted_gesture = None
            self.gesture_release_count = 0
            self.last_gesture_time = 0.0

            self.gesture_engine_status.setText(
                "MediaPipe · Active"
            )

            self.gesture_status.setText(
                "SHOW YOUR HAND"
            )

            print("[OK] Gesture recognition activated.")

        except Exception as error:

            self.stop_gesture_engine()

            self.gesture_engine_status.setText(
                "MediaPipe · Error"
            )

            self.gesture_status.setText(
                "GESTURE UNAVAILABLE"
            )

            print(f"[GESTURE ERROR] {error}")

    def stop_gesture_engine(self):

        self.gesture_active = False

        if self.hands is not None:

            try:
                self.hands.close()
            except Exception:
                pass

            self.hands = None

        self.hand_points = []
        self.hand_connections = []

        self.gesture_candidate = None
        self.gesture_candidate_count = 0

        self.last_emitted_gesture = None
        self.gesture_release_count = 0
        self.gesture_frame_count = 0
        self.last_gesture_time = 0.0

    def classify_gesture(self, landmarks):
        """Recognize static poses using finger joint geometry and thumb direction."""
        # MediaPipe normalizes x by width and y by height. Correct the
        # aspect ratio before comparing distances and joint angles.
        aspect = self.gesture_aspect_ratio

        def vector(a, b):
            return ((b.x - a.x) * aspect, b.y - a.y)

        def distance(a, b):
            x, y = vector(a, b)
            return (x * x + y * y) ** 0.5

        def joint_cosine(a, b, c):
            ux, uy = vector(b, a)
            vx, vy = vector(b, c)
            norm = ((ux * ux + uy * uy) * (vx * vx + vy * vy)) ** 0.5
            if norm < 1e-8:
                return 0.0
            return (ux * vx + uy * vy) / norm

        wrist = landmarks[0]
        index_mcp = landmarks[5]
        palm_size = distance(wrist, landmarks[9])
        if palm_size < 1e-6:
            return None

        # A straight finger has joint cosines near -1. A folded finger
        # bends at the PIP joint and/or brings the tip closer to the palm.
        extended = []
        folded = []
        for base in (5, 9, 13, 17):
            mcp, pip, dip, tip = landmarks[base:base + 4]
            pip_cos = joint_cosine(mcp, pip, dip)
            dip_cos = joint_cosine(pip, dip, tip)
            tip_reach = distance(wrist, tip)
            pip_reach = distance(wrist, pip)
            extended.append(
                pip_cos < -0.75 and dip_cos < -0.55
                and tip_reach > pip_reach * 1.03
            )
            folded.append(
                pip_cos > -0.45 or tip_reach < pip_reach * 0.98
            )

        thumb_mcp = landmarks[2]
        thumb_ip = landmarks[3]
        thumb_tip = landmarks[4]
        thumb_dx, thumb_dy = vector(thumb_mcp, thumb_tip)
        thumb_extended = (
            joint_cosine(thumb_mcp, thumb_ip, thumb_tip) < -0.65
            and distance(thumb_tip, index_mcp)
                > distance(thumb_ip, index_mcp) * 1.10
            and distance(thumb_tip, index_mcp) > palm_size * 0.45
            and distance(thumb_mcp, thumb_tip) > palm_size * 0.30
        )

        # Use the dedicated orientation-independent pointing detector.
        # It is evaluated before fist/thumb poses because a sideways index
        # can look folded to a wrist-distance test in the image plane.
        pointing = self.classify_pointing(landmarks)
        if pointing is not None:
            return pointing

        if all(folded):
            # Image y increases downwards. Require a mainly vertical thumb.
            if thumb_extended:
                vertical = abs(thumb_dy) >= abs(thumb_dx) * 0.85
                if vertical and thumb_dy < -palm_size * 0.20:
                    return GestureType.THUMBS_UP
                if vertical and thumb_dy > palm_size * 0.20:
                    return GestureType.THUMBS_DOWN
                return None
            return GestureType.CLOSED_FIST

        if all(extended) and thumb_extended:
            return GestureType.OPEN_PALM

        if extended[0] and extended[1] and folded[2] and folded[3]:
            return GestureType.VICTORY

        return None

    def classify_pointing(self, landmarks):
        """Static index-only pointing; direction is relative to the preview."""
        aspect = self.gesture_aspect_ratio

        def vector(a, b, depth=True):
            return (
                (b.x - a.x) * aspect,
                b.y - a.y,
                (getattr(b, "z", 0.0) - getattr(a, "z", 0.0)) * aspect
                if depth else 0.0,
            )

        def length(v):
            return sum(x * x for x in v) ** 0.5

        def distance(a, b, depth=True):
            return length(vector(a, b, depth))

        def finger_geometry(base, depth=True):
            mcp, pip, dip, tip = landmarks[base:base + 4]
            path = sum(distance(a, b, depth) for a, b in (
                (mcp, pip), (pip, dip), (dip, tip)
            ))
            chord = distance(mcp, tip, depth)
            reach = distance(mcp, pip, depth)
            if path < 1e-8 or reach < 1e-8:
                return None
            return chord / path, chord / reach

        # Straightness is measured along the finger itself, not from the
        # wrist or against the image's vertical axis. Depth helps with
        # fingers curled toward the camera in a sideways hand pose.
        geometry = [finger_geometry(base) for base in (5, 9, 13, 17)]
        if any(item is None for item in geometry):
            return None

        index_straightness, index_reach = geometry[0]
        index_straight = (
            index_straightness >= 0.82 and index_reach >= 1.40
        )
        others_folded = all(
            straightness <= 0.88 or reach <= 1.50
            for straightness, reach in geometry[1:]
        )

        dx, dy, _ = vector(landmarks[5], landmarks[8], False)
        # Normalize using palm length or width, whichever is more visible.
        palm_size = max(
            distance(landmarks[0], landmarks[9], False),
            distance(landmarks[5], landmarks[17], False),
        )
        horizontal = (
            palm_size > 1e-8
            and abs(dx) >= palm_size * POINT_MIN_LENGTH_RATIO
            and abs(dx) >= abs(dy) * POINT_MIN_HORIZONTAL_RATIO
        )

        if POINT_DEBUG and not (index_straight and others_folded and horizontal):
            now = time.monotonic()
            if now - getattr(self, "_last_point_debug", 0.0) >= 1.0:
                self._last_point_debug = now
                print(
                    "[POINT DEBUG] "
                    f"fingers={[(round(a, 2), round(b, 2)) for a, b in geometry]} "
                    f"dx={dx:.3f} dy={dy:.3f} palm={palm_size:.3f} "
                    f"index_straight={index_straight} folded={others_folded} "
                    f"horizontal={horizontal}"
                )

        if index_straight and others_folded and horizontal:
            # Keep existing SWIPE_* contract names for audio compatibility.
            return (
                GestureType.SWIPE_RIGHT if dx * POINT_DIRECTION_SIGN > 0
                else GestureType.SWIPE_LEFT
            )
        return None

    def gesture_display_name(self, gesture):
        if gesture == GestureType.SWIPE_RIGHT:
            return "POINT RIGHT"
        if gesture == GestureType.SWIPE_LEFT:
            return "POINT LEFT"
        return gesture.value.upper()

    def process_gesture_frame(self, frame):

        if not self.gesture_active or self.hands is None:
            return frame

        self.gesture_frame_count += 1

        # Process every second camera frame.
        if self.gesture_frame_count % 2 == 0:

            rgb = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            try:

                results = self.hands.process(rgb)

                if results.multi_hand_landmarks:

                    hand = results.multi_hand_landmarks[0]

                    height, width = frame.shape[:2]

                    self.hand_points = [
                        (
                            int(point.x * width),
                            int(point.y * height)
                        )
                        for point in hand.landmark
                    ]

                    self.gesture_aspect_ratio = width / height
                    gesture = self.classify_gesture(hand.landmark)
                    self.update_gesture_candidate(gesture)

                else:

                    self.hand_points = []
                    self.update_gesture_candidate(None)

                    self.gesture_status.setText(
                        "SHOW YOUR HAND"
                    )

            except Exception as error:

                print(f"[GESTURE PROCESS ERROR] {error}")
                self.hand_points = []
                self.update_gesture_candidate(None)
                self.gesture_status.setText("HAND TRACKING ERROR")

        # Draw hand connections on the camera frame.
        if self.hand_points:

            for start, end in self.hand_connections:

                if (
                    start < len(self.hand_points)
                    and end < len(self.hand_points)
                ):

                    cv2.line(
                        frame,
                        self.hand_points[start],
                        self.hand_points[end],
                        (80, 220, 150),
                        2,
                        cv2.LINE_AA
                    )

            # Draw landmark points.
            for point in self.hand_points:

                cv2.circle(
                    frame,
                    point,
                    4,
                    (245, 210, 124),
                    -1,
                    cv2.LINE_AA
                )

                cv2.circle(
                    frame,
                    point,
                    6,
                    (40, 70, 50),
                    1,
                    cv2.LINE_AA
                )

        return frame

    def update_gesture_candidate(self, gesture):

        # No valid gesture detected.
        if gesture is None:

            self.gesture_candidate = None
            self.gesture_candidate_count = 0

            self.gesture_release_count += 1

            if self.gesture_release_count >= GESTURE_RELEASE_FRAMES:

                self.last_emitted_gesture = None

                if self.gesture_active:
                    self.gesture_status.setText(
                        "HAND DETECTED - TRY A GESTURE"
                        if self.hand_points else "SHOW YOUR HAND"
                    )

            return

        self.gesture_release_count = 0

        # Same gesture detected again.
        if gesture == self.gesture_candidate:

            self.gesture_candidate_count += 1

        else:

            self.gesture_candidate = gesture
            self.gesture_candidate_count = 1

        # All seven gestures are now static poses. Confirm each for
        # three processed frames and emit only once per held pose.
        name = self.gesture_display_name(gesture)
        if gesture == self.last_emitted_gesture:
            self.gesture_status.setText(name)
            return

        self.gesture_status.setText(f"DETECTING {name}...")
        if self.gesture_candidate_count < GESTURE_CONFIRMATION_FRAMES:
            return

        now = time.monotonic()
        if now - self.last_gesture_time < GESTURE_COOLDOWN_SECONDS:
            self.gesture_status.setText("GESTURE COOLDOWN")
            return

        self.emit_gesture(gesture)

    def emit_gesture(self, gesture):

        try:

            event = GestureEvent.from_gesture(
                gesture,
                confidence=0.90
            )

            event_bus.gesture_triggered.emit(event)

            self.last_emitted_gesture = gesture
            self.last_gesture_time = time.monotonic()

            self.gesture_status.setText(
                self.gesture_display_name(gesture)
            )

            self.gesture_engine_status.setText(
                f"MediaPipe · {event.action.value}"
            )

            print(
                f"[GESTURE] {gesture.value} "
                f"-> {event.action.value}"
            )

        except Exception as error:

            print(f"[GESTURE EVENT ERROR] {error}")

    # -----------------------------------------------------
    # CAMERA CONTROLS
    # -----------------------------------------------------

    def on_source_changed(self):

        is_ip = self.source_combo.currentData() == "ip"
        self.ip_input.setVisible(is_ip)

    def toggle_camera(self):

        if self.camera_manager.is_running():

            self.camera_timer.stop()
            self.scan_timer.stop()

            self.scan_in_progress = False
            self._camera_autoplay_pending = False

            self.stop_gesture_engine()
            self.emotion_detector.stop()
            self.camera_manager.stop()

            self.gramophone_camera.clear_frame()

            self.face_box = None
            self.preview_frame_count = 0

            self.feed_paused = False
            self.mood_detected = False

            if self.current_mood_source != "manual":
                self.current_mood = None
                self.current_confidence = 0.0
                self.current_mood_source = None
                self.clear_matched_songs("Scan or select your mood to find music.")
                self.readout_status.setText("Waiting for scan")
                self.readout_confidence.setText(" --%")
                self.top_mood_status.setText("MOOD: --")
                self.camera_mood_pill.setText("Mood: --")
                for mood in MoodState:
                    self.mood_bars[mood].setValue(0)
                    self.mood_percentages[mood].setText("0%")
                    self.manual_mood_buttons[mood].setChecked(False)

            self.pause_button.setText("Ⅱ  Pause Feed")

            self.detection_status_pill.setText("CAMERA OFF")

            self.gesture_status.setText("SCAN MOOD FIRST")
            self.gesture_engine_status.setText(
                "MediaPipe · Locked"
            )

            self.live_indicator.setText("● LIVE")

            self.scan_button.setText("◎  Scan Mood")

            self.update_controls()
            return

        source = self.source_combo.currentData()
        ip_url = None

        if source == "ip":

            ip_url = self.ip_input.text().strip()

            if not ip_url:

                QMessageBox.warning(
                    self,
                    "Missing IP Webcam URL",
                    "Enter your IP Webcam URL first."
                )
                return

        started = self.camera_manager.start(
            source=source,
            ip_url=ip_url
        )

        if not started:

            QMessageBox.warning(
                self,
                "Camera Error",
                "Could not open the selected camera source."
            )
            return

        self.feed_paused = False
        self.face_box = None
        self.preview_frame_count = 0

        self.detection_status_pill.setText(
            "SEARCHING FOR FACE"
        )

        self.camera_timer.start(33)

        self.pause_button.setText("Ⅱ  Pause Feed")
        self.live_indicator.setText("● LIVE")

        self.update_controls()

    def update_camera_preview(self):

        frame = self.camera_manager.get_frame()

        if frame is None:
            if self.gesture_active:
                self.hand_points = []
                self.update_gesture_candidate(None)
            return

        self.preview_frame_count += 1

        # Face detection every 6 frames.
        if self.preview_frame_count % 6 == 0:

            gray = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            small_gray = cv2.resize(
                gray,
                None,
                fx=0.5,
                fy=0.5
            )

            small_gray = cv2.equalizeHist(small_gray)

            faces = self.face_cascade.detectMultiScale(
                small_gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )

            if len(faces) > 0:

                x, y, w, h = max(
                    faces,
                    key=lambda face: face[2] * face[3]
                )

                self.face_box = (
                    int(x * 2),
                    int(y * 2),
                    int(w * 2),
                    int(h * 2)
                )

            else:
                self.face_box = None

        # Run hand recognition on the same camera frame.
        frame = self.process_gesture_frame(frame)

        self.gramophone_camera.set_detection(
            self.face_box
        )

        if self.scan_in_progress:

            self.detection_status_pill.setText(
                "ANALYZING..."
            )

        elif self.gesture_active:

            self.detection_status_pill.setText(
                "GESTURE ACTIVE"
            )

        elif self.face_box is not None:

            self.detection_status_pill.setText(
                "FACE DETECTED"
            )

        else:

            self.detection_status_pill.setText(
                "SEARCHING FOR FACE"
            )

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        height, width, channels = rgb_frame.shape

        image = QImage(
            rgb_frame.data,
            width,
            height,
            channels * width,
            QImage.Format.Format_RGB888
        ).copy()

        self.gramophone_camera.set_frame(
            QPixmap.fromImage(image)
        )

    def toggle_feed(self):

        if not self.camera_manager.is_running():
            return

        self.feed_paused = not self.feed_paused

        if self.feed_paused:

            self.camera_timer.stop()
            self.gesture_candidate = None
            self.gesture_candidate_count = 0
            self.hand_points = []

            self.pause_button.setText("▶  Resume Feed")
            self.live_indicator.setText("Ⅱ PAUSED")

            self.camera_status_update("FEED PAUSED")

        else:

            self.camera_timer.start(33)

            self.pause_button.setText("Ⅱ  Pause Feed")
            self.live_indicator.setText("● LIVE")

            self.camera_status_update("● CAM ON")

    def camera_status_update(self, status):
        self.top_camera_status.setText(status)

    # -----------------------------------------------------
    # MOOD DETECTION
    # -----------------------------------------------------

    def scan_mood(self):

        if not self.camera_manager.is_running():

            QMessageBox.information(
                self,
                "Camera Required",
                "Start the camera before scanning your mood."
            )
            return

        if self.scan_in_progress:
            return

        self.scan_in_progress = True
        self._camera_autoplay_pending = True
        self.mood_detected = False
        self.current_mood = None
        self.current_confidence = 0.0
        self.current_mood_source = None
        for button in self.manual_mood_buttons.values():
            button.setChecked(False)
        self.clear_matched_songs("Analyzing your mood...")

        # Lock gestures while a new mood scan is running.
        self.stop_gesture_engine()

        self.gesture_status.setText(
            "ANALYZING MOOD..."
        )

        self.gesture_engine_status.setText(
            "MediaPipe · Locked"
        )

        self.readout_status.setText(
            "DeepFace is analyzing..."
        )

        self.readout_confidence.setText(" ...%")

        self.detection_status_pill.setText(
            "ANALYZING..."
        )

        self.scan_button.setText("Analyzing...")

        self.update_controls()

        self.emotion_detector.start()
        self.scan_timer.start(300)

    def check_scan_status(self):

        thread = self.emotion_detector.worker_thread

        if thread is not None and not thread.is_alive():

            self.scan_timer.stop()
            self.scan_in_progress = False

            if not self.mood_detected:
                self.clear_matched_songs("Scan failed. Try again to find music.")

                self.readout_status.setText(
                    "Scan failed — Try again"
                )

                self.readout_confidence.setText(" --%")

                self.gesture_status.setText(
                    "SCAN MOOD FIRST"
                )

                self.gesture_engine_status.setText(
                    "MediaPipe · Locked"
                )

                self.stop_gesture_engine()

            self.detection_status_pill.setText(
                "GESTURE ACTIVE"
                if self.gesture_active
                else (
                    "FACE DETECTED"
                    if self.face_box is not None
                    else "SEARCHING FOR FACE"
                )
            )

            self.scan_button.setText("◎  Scan Again")
            self.update_controls()

    @Slot(object)
    def on_mood_detected(self, reading: MoodReading):
        source = reading.source
        manual = source == "manual"
        camera_reading = source == "camera"
        # A manual or demo reading must not complete an active camera scan.
        if self.scan_in_progress and not camera_reading:
            return
        # Ignore a queued camera result after its camera has been stopped.
        if camera_reading and not self.camera_manager.is_running():
            return

        autoplay = camera_reading and self._camera_autoplay_pending
        if autoplay:
            self._camera_autoplay_pending = False
        self.mood_detected = camera_reading
        self.current_mood = reading.mood
        self.current_confidence = reading.confidence
        self.current_mood_source = source

        self.readout_confidence.setText(
            "MANUAL" if manual else f"{reading.confidence * 100:.0f}%"
        )
        self.readout_status.setText(
            f"Selected: {reading.mood.value}" if manual
            else f"Detected: {reading.mood.value}"
        )
        self.camera_mood_pill.setText(f"Mood: {reading.mood.value}")
        self.top_mood_status.setText(
            f"MANUAL: {reading.mood.value.upper()}" if manual else
            f"MOOD: {reading.mood.value.upper()} {reading.confidence * 100:.0f}%"
        )
        if camera_reading:
            self.detection_status_pill.setText("MOOD DETECTED")

        for mood in MoodState:
            selected = mood == reading.mood
            if manual:
                self.mood_bars[mood].setValue(100 if selected else 0)
                self.mood_percentages[mood].setText("Selected" if selected else "--")
            else:
                percent = round(reading.scores.get(mood, 0.0) * 100)
                self.mood_bars[mood].setValue(percent)
                self.mood_percentages[mood].setText(f"{percent}%")
            self.manual_mood_buttons[mood].setChecked(manual and selected)

        if camera_reading:
            self.scan_button.setText("◎  Scan Again")
            self.activate_gesture_engine()
        elif not self.gesture_active:
            self.gesture_status.setText("SCAN MOOD FIRST")

        self.refresh_matched_songs(reading.mood)
        if autoplay:
            self.play_matched_mix()

    @Slot(object)
    def select_manual_mood(self, mood: MoodState):
        if self.scan_in_progress:
            return
        self._camera_autoplay_pending = False
        # An explicit manual choice uses the same shared theme action as Home.
        # This also works when automatic camera-based theme switching is off.
        manager = getattr(self.window(), "theme_manager", None)
        if manager is not None:
            manager.set_mood(mood)

        # Confidence 1.0 means an explicit user choice, not AI accuracy.
        event_bus.mood_detected.emit(MoodReading(
            mood=mood,
            confidence=1.0,
            scores={m: float(m == mood) for m in MoodState},
            source="manual",
        ))
        # The manual selection is an explicit playback request. The mood
        # handler above refreshes the ranked list synchronously on the UI thread.
        if self.current_mood == mood:
            self.play_matched_mix()

    # -----------------------------------------------------
    # CONTROL STATES
    # -----------------------------------------------------

    def update_controls(self):

        running = self.camera_manager.is_running()

        self.camera_button.setText(
            "Stop Camera" if running else "Start Camera"
        )

        self.top_camera_status.setText(
            "● CAM ON" if running else "● CAM OFF"
        )

        self.scan_button.setEnabled(
            running and not self.scan_in_progress
        )

        self.pause_button.setEnabled(running)
        for button in self.manual_mood_buttons.values():
            button.setEnabled(not self.scan_in_progress)

    # -----------------------------------------------------
    # CLEANUP
    # -----------------------------------------------------

    def closeEvent(self, event):

        self._camera_autoplay_pending = False
        self.camera_timer.stop()
        self.scan_timer.stop()

        self.stop_gesture_engine()
        self.emotion_detector.stop()
        self.camera_manager.stop()

        for signal, slot in (
            (event_bus.mood_detected, self.on_mood_detected),
            (event_bus.theme_changed, self.on_theme_changed),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

        super().closeEvent(event)