"""
Apple Design System -- Centralized Theme for Storage Optimizer
Inspired by macOS Sonoma, visionOS, and iOS 18 design language.

This module provides:
  - Color palette (dark/light) with Apple system colors
  - Typography scale using Segoe UI Variable (SF Pro equivalent on Windows)
  - Spacing, radius, and shadow constants
  - ThemeManager singleton for global theme state
  - Global stylesheet generation
"""

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication


# ════════════════════════════════════════════════════════════════════════
# Color Palette
# ════════════════════════════════════════════════════════════════════════


class AppleColors:
    """Apple Human Interface Guidelines system colors + visionOS spatial tones."""

    # ── Backgrounds (Dark) ─────────────────────────────────────────────
    DARK_BG_PRIMARY = (
        "#111113"  # Deep background -- softer than pure black (macOS-like)
    )
    DARK_BG_SECONDARY = "#1C1C1E"  # Elevated surface (sidebar, panels)
    DARK_BG_TERTIARY = "#2C2C2E"  # Card surface
    DARK_BG_QUATERNARY = "#3A3A3C"  # Inset / grouped content
    DARK_BG_ELEVATED = "#242426"  # Cards that sit just above the base floor

    # ── Backgrounds (Light) ────────────────────────────────────────────
    LIGHT_BG_PRIMARY = "#F2F2F7"  # Main window
    LIGHT_BG_SECONDARY = "#FFFFFF"  # Card surface
    LIGHT_BG_TERTIARY = "#F2F2F7"  # Grouped content
    LIGHT_BG_QUATERNARY = "#E5E5EA"  # Inset surface

    # ── Glass / Frosted (visionOS spatial) ─────────────────────────────
    GLASS_BG = "rgba(44, 44, 46, 0.72)"
    GLASS_BG_DEEP = "rgba(28, 28, 30, 0.88)"  # Deeper glass for elevated cards
    GLASS_BG_LIGHT = "rgba(255, 255, 255, 0.82)"
    GLASS_BORDER = "rgba(255, 255, 255, 0.08)"
    GLASS_BORDER_BRIGHT = (
        "rgba(255, 255, 255, 0.16)"  # Top-edge highlight (visionOS depth cue)
    )
    GLASS_BORDER_LIGHT = "rgba(0, 0, 0, 0.06)"
    GLASS_HOVER = "rgba(255, 255, 255, 0.12)"
    GLASS_HOVER_LIGHT = "rgba(0, 0, 0, 0.04)"

    # ── Text (Dark) ────────────────────────────────────────────────────
    DARK_TEXT_PRIMARY = "#FFFFFF"
    DARK_TEXT_SECONDARY = (
        "rgba(235, 235, 245, 0.65)"  # Raised from 0.60 for better contrast
    )
    DARK_TEXT_TERTIARY = "rgba(235, 235, 245, 0.30)"
    DARK_TEXT_QUATERNARY = "rgba(235, 235, 245, 0.18)"

    # ── Text (Light) ───────────────────────────────────────────────────
    LIGHT_TEXT_PRIMARY = "#000000"
    LIGHT_TEXT_SECONDARY = "rgba(60, 60, 67, 0.60)"
    LIGHT_TEXT_TERTIARY = "rgba(60, 60, 67, 0.30)"
    LIGHT_TEXT_QUATERNARY = "rgba(60, 60, 67, 0.18)"

    # ── System Accent Colors ───────────────────────────────────────────
    BLUE = "#007AFF"
    BLUE_DARK = "#0A84FF"
    GREEN = "#34C759"
    GREEN_DARK = "#30D158"
    RED = "#FF3B30"
    RED_DARK = "#FF453A"
    ORANGE = "#FF9500"
    ORANGE_DARK = "#FF9F0A"
    YELLOW = "#FFCC00"
    YELLOW_DARK = "#FFD60A"
    PURPLE = "#AF52DE"
    PURPLE_DARK = "#BF5AF2"
    PINK = "#FF2D55"
    PINK_DARK = "#FF375F"
    TEAL = "#5AC8FA"
    TEAL_DARK = "#64D2FF"
    INDIGO = "#5856D6"
    INDIGO_DARK = "#5E5CE6"

    # ── Separators ─────────────────────────────────────────────────────
    SEPARATOR_DARK = "rgba(84, 84, 88, 0.65)"
    SEPARATOR_LIGHT = "rgba(60, 60, 67, 0.29)"

    # ── Fills (for subtle backgrounds) ─────────────────────────────────
    FILL_PRIMARY_DARK = "rgba(120, 120, 128, 0.36)"
    FILL_SECONDARY_DARK = "rgba(120, 120, 128, 0.32)"
    FILL_TERTIARY_DARK = "rgba(120, 120, 128, 0.24)"
    FILL_QUATERNARY_DARK = "rgba(120, 120, 128, 0.18)"

    FILL_PRIMARY_LIGHT = "rgba(120, 120, 128, 0.20)"
    FILL_SECONDARY_LIGHT = "rgba(120, 120, 128, 0.16)"
    FILL_TERTIARY_LIGHT = "rgba(120, 120, 128, 0.12)"
    FILL_QUATERNARY_LIGHT = "rgba(120, 120, 128, 0.08)"

    # ── Heatmap Palette (softer, Apple-inspired) ───────────────────────
    HEATMAP_SYSTEM = (0, 122, 255, 160)  # Apple Blue
    HEATMAP_CACHE = (255, 59, 48, 160)  # Apple Red
    HEATMAP_PYTHON = (255, 204, 0, 160)  # Apple Yellow
    HEATMAP_TEMP = (52, 199, 89, 160)  # Apple Green
    HEATMAP_AI = (175, 82, 222, 160)  # Apple Purple
    HEATMAP_MEDIA = (90, 200, 250, 160)  # Apple Teal

    # ── Status Colors (semantic) ───────────────────────────────────────
    STATUS_SUCCESS = GREEN_DARK
    STATUS_WARNING = ORANGE_DARK
    STATUS_ERROR = RED_DARK
    STATUS_INFO = BLUE_DARK
    STATUS_AI = PURPLE_DARK

    # ── Chat Bubble Colors ─────────────────────────────────────────────
    CHAT_USER_BG = "rgba(0, 122, 255, 0.18)"
    CHAT_USER_BG_LIGHT = "rgba(0, 122, 255, 0.12)"
    CHAT_AI_BG = "rgba(255, 255, 255, 0.06)"
    CHAT_AI_BG_LIGHT = "rgba(0, 0, 0, 0.04)"
    CHAT_AI_BORDER = "rgba(255, 255, 255, 0.08)"
    CHAT_AI_BORDER_LIGHT = "rgba(0, 0, 0, 0.06)"


# ════════════════════════════════════════════════════════════════════════
# Typography
# ════════════════════════════════════════════════════════════════════════


class AppleTypography:
    """SF Pro-inspired typography scale using Segoe UI Variable on Windows."""

    FONT_FAMILY = "Segoe UI Variable, Segoe UI, SF Pro Display, SF Pro Text, Helvetica Neue, Arial"
    MONO_FAMILY = "Cascadia Code, Cascadia Mono, SF Mono, Consolas, monospace"

    # Scale: (size_px, weight, letter_spacing)
    LARGE_TITLE = (34, "300", "-0.4px")  # Light weight, large display
    TITLE_1 = (28, "400", "-0.4px")  # Regular weight
    TITLE_2 = (22, "400", "-0.3px")
    TITLE_3 = (20, "600", "-0.2px")  # Semibold
    HEADLINE = (17, "600", "-0.2px")  # Semibold, primary emphasis
    BODY = (15, "400", "0px")  # Regular body text
    CALLOUT = (14, "400", "0px")
    SUBHEADLINE = (13, "400", "0px")
    FOOTNOTE = (12, "400", "0px")
    CAPTION_1 = (12, "400", "0.2px")
    CAPTION_2 = (11, "400", "0.2px")

    @staticmethod
    def get_font(scale_tuple, bold=False) -> QFont:
        """Create a QFont from a typography scale tuple."""
        size, weight_str, _ = scale_tuple
        font = QFont()
        font.setFamilies(["Segoe UI Variable", "Segoe UI", "SF Pro Display", "Arial"])
        font.setPixelSize(size)

        weight_map = {
            "300": QFont.Weight.Light,
            "400": QFont.Weight.Normal,
            "500": QFont.Weight.Medium,
            "600": QFont.Weight.DemiBold,
            "700": QFont.Weight.Bold,
        }
        font.setWeight(weight_map.get(weight_str, QFont.Weight.Normal))
        if bold:
            font.setWeight(QFont.Weight.Bold)
        return font


# ════════════════════════════════════════════════════════════════════════
# Spacing & Layout Constants
# ════════════════════════════════════════════════════════════════════════


class AppleSpacing:
    """Apple HIG spacing tokens."""

    # Page margins
    PAGE_MARGIN = 44
    PAGE_MARGIN_COMPACT = 28

    # Section spacing
    SECTION_GAP = 32  # Between major sections
    CARD_GAP = 20  # Between cards
    INNER_PADDING = 20  # Inside cards
    INNER_PADDING_LARGE = 24

    # Element spacing
    ELEMENT_GAP = 12  # Between elements within a card
    TIGHT_GAP = 8
    MICRO_GAP = 4

    # Border radius
    RADIUS_SMALL = 8
    RADIUS_MEDIUM = 14
    RADIUS_LARGE = 20
    RADIUS_PILL = 100  # For pill-shaped buttons

    # Shadow (for QGraphicsDropShadowEffect)
    SHADOW_BLUR = 40
    SHADOW_OFFSET_Y = 8
    SHADOW_COLOR = "rgba(0, 0, 0, 0.25)"
    SHADOW_COLOR_LIGHT = "rgba(0, 0, 0, 0.10)"

    # Sidebar
    SIDEBAR_WIDTH = 240
    SIDEBAR_COLLAPSED_WIDTH = 68
    NAV_ITEM_HEIGHT = 40
    NAV_ITEM_RADIUS = 10
    NAV_ICON_SIZE = 20


# ════════════════════════════════════════════════════════════════════════
# Theme Manager (Singleton)
# ════════════════════════════════════════════════════════════════════════


class ThemeManager(QObject):
    """
    Centralized theme state manager.
    Emits `themeChanged` whenever the theme switches.
    All widgets can connect to this signal to update their appearance.
    """

    themeChanged = Signal(str)  # "dark" | "light"

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        super().__init__()
        self._initialized = True
        self._theme = "dark"

    @property
    def theme(self) -> str:
        return self._theme

    @property
    def is_dark(self) -> bool:
        return self._theme == "dark"

    def set_theme(self, theme: str):
        """Set theme to 'dark' or 'light'."""
        if theme not in ("dark", "light"):
            theme = "dark"
        if theme != self._theme:
            self._theme = theme
            self._apply_global_stylesheet()
            self.themeChanged.emit(theme)

    def _apply_global_stylesheet(self):
        """Apply the global application stylesheet based on current theme."""
        app = QApplication.instance()
        if app:
            app.setStyleSheet(self.generate_stylesheet())

    def generate_stylesheet(self) -> str:
        """Generate the master application stylesheet."""
        c = AppleColors
        s = AppleSpacing
        t = AppleTypography

        if self.is_dark:
            return self._dark_stylesheet(c, s, t)
        else:
            return self._light_stylesheet(c, s, t)

    # ── Convenience color getters ──────────────────────────────────────
    def bg_primary(self):
        return (
            AppleColors.DARK_BG_PRIMARY
            if self.is_dark
            else AppleColors.LIGHT_BG_PRIMARY
        )

    def bg_secondary(self):
        return (
            AppleColors.DARK_BG_SECONDARY
            if self.is_dark
            else AppleColors.LIGHT_BG_SECONDARY
        )

    def bg_tertiary(self):
        return (
            AppleColors.DARK_BG_TERTIARY
            if self.is_dark
            else AppleColors.LIGHT_BG_TERTIARY
        )

    def text_primary(self):
        return (
            AppleColors.DARK_TEXT_PRIMARY
            if self.is_dark
            else AppleColors.LIGHT_TEXT_PRIMARY
        )

    def text_secondary(self):
        return (
            AppleColors.DARK_TEXT_SECONDARY
            if self.is_dark
            else AppleColors.LIGHT_TEXT_SECONDARY
        )

    def text_tertiary(self):
        return (
            AppleColors.DARK_TEXT_TERTIARY
            if self.is_dark
            else AppleColors.LIGHT_TEXT_TERTIARY
        )

    def accent(self):
        return AppleColors.BLUE_DARK if self.is_dark else AppleColors.BLUE

    def glass_bg(self):
        return AppleColors.GLASS_BG if self.is_dark else AppleColors.GLASS_BG_LIGHT

    def glass_border(self):
        return (
            AppleColors.GLASS_BORDER if self.is_dark else AppleColors.GLASS_BORDER_LIGHT
        )

    def separator(self):
        return (
            AppleColors.SEPARATOR_DARK if self.is_dark else AppleColors.SEPARATOR_LIGHT
        )

    # ── Stylesheet Generators ──────────────────────────────────────────
    def _dark_stylesheet(self, c, s, t) -> str:
        return f"""
        /* ════════════════════════════════════════════════════════════════
           Apple Design System -- Dark Theme
           ════════════════════════════════════════════════════════════════ */

        * {{
            font-family: {t.FONT_FAMILY};
            font-size: 15px;
            color: {c.DARK_TEXT_PRIMARY};
        }}

        QLabel {{
            color: {c.DARK_TEXT_PRIMARY};
            background-color: transparent;
        }}

        QMainWindow {{
            background-color: {c.DARK_BG_PRIMARY};
        }}

        QWidget {{
            background-color: transparent;
        }}

        /* ── Scroll Areas ──────────────────────────────────────────── */
        QScrollArea {{
            border: none;
            background: transparent;
        }}

        QScrollBar:vertical {{
            background: transparent;
            width: 6px;
            margin: 4px 0;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: {c.FILL_TERTIARY_DARK};
            min-height: 30px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {c.FILL_SECONDARY_DARK};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: transparent;
        }}

        QScrollBar:horizontal {{
            background: transparent;
            height: 6px;
            margin: 0 4px;
            border-radius: 3px;
        }}
        QScrollBar::handle:horizontal {{
            background: {c.FILL_TERTIARY_DARK};
            min-width: 30px;
            border-radius: 3px;
        }}

        /* ── Buttons ───────────────────────────────────────────────── */
        QPushButton {{
            background-color: {c.FILL_TERTIARY_DARK};
            border: 1px solid {c.GLASS_BORDER};
            border-radius: {s.RADIUS_MEDIUM}px;
            padding: 8px 20px;
            font-size: 15px;
            font-weight: 500;
            color: {c.DARK_TEXT_PRIMARY};
            min-height: 20px;
        }}
        QPushButton:hover {{
            background-color: {c.FILL_SECONDARY_DARK};
        }}
        QPushButton:pressed {{
            background-color: {c.FILL_PRIMARY_DARK};
        }}
        QPushButton:disabled {{
            color: {c.DARK_TEXT_QUATERNARY};
            background-color: {c.FILL_QUATERNARY_DARK};
        }}

        /* ── Progress Bars ─────────────────────────────────────────── */
        QProgressBar {{
            background-color: {c.FILL_QUATERNARY_DARK};
            border: none;
            border-radius: 4px;
            text-align: center;
            color: transparent;
        }}
        QProgressBar::chunk {{
            background-color: {c.BLUE_DARK};
            border-radius: 4px;
        }}

        /* ── ComboBox ──────────────────────────────────────────────── */
        QComboBox {{
            background-color: {c.FILL_TERTIARY_DARK};
            border: 1px solid {c.GLASS_BORDER};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 6px 12px;
            font-size: 14px;
            color: {c.DARK_TEXT_PRIMARY};
            min-height: 20px;
        }}
        QComboBox:hover {{
            border-color: {c.FILL_SECONDARY_DARK};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {c.DARK_BG_TERTIARY};
            border: 1px solid {c.GLASS_BORDER};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 4px;
            selection-background-color: {c.FILL_PRIMARY_DARK};
            selection-color: {c.DARK_TEXT_PRIMARY};
            outline: none;
        }}

        /* ── Sliders ───────────────────────────────────────────────── */
        QSlider::groove:horizontal {{
            background: {c.FILL_QUATERNARY_DARK};
            height: 4px;
            border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            background: white;
            width: 20px;
            height: 20px;
            margin: -8px 0;
            border-radius: 10px;
            border: 1px solid rgba(0, 0, 0, 0.1);
        }}
        QSlider::sub-page:horizontal {{
            background: {c.BLUE_DARK};
            border-radius: 2px;
        }}

        /* ── Line Edits ────────────────────────────────────────────── */
        QLineEdit {{
            background-color: {c.FILL_QUATERNARY_DARK};
            border: 1px solid {c.GLASS_BORDER};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 8px 14px;
            font-size: 15px;
            color: {c.DARK_TEXT_PRIMARY};
            selection-background-color: {c.BLUE_DARK};
        }}
        QLineEdit:focus {{
            border-color: {c.BLUE_DARK};
        }}

        /* ── Text Edit ─────────────────────────────────────────────── */
        QTextEdit {{
            background-color: {c.FILL_QUATERNARY_DARK};
            border: 1px solid {c.GLASS_BORDER};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 8px;
            font-size: 14px;
            color: {c.DARK_TEXT_PRIMARY};
            selection-background-color: {c.BLUE_DARK};
        }}

        /* ── CheckBox (Toggle style) ──────────────────────────────── */
        QCheckBox {{
            spacing: 8px;
            font-size: 14px;
            color: {c.DARK_TEXT_PRIMARY};
        }}
        QCheckBox::indicator {{
            width: 42px;
            height: 26px;
            border-radius: 13px;
            background-color: {c.FILL_SECONDARY_DARK};
            border: none;
        }}
        QCheckBox::indicator:checked {{
            background-color: {c.GREEN_DARK};
        }}

        /* ── ToolTip ───────────────────────────────────────────────── */
        QToolTip {{
            background-color: {c.DARK_BG_ELEVATED};
            border: 1px solid {c.GLASS_BORDER_BRIGHT};
            border-radius: 8px;
            padding: 7px 12px;
            font-size: 13px;
            color: {c.DARK_TEXT_PRIMARY};
            opacity: 230;
        }}

        /* ── Separators ────────────────────────────────────────────── */
        QFrame[frameShape="4"] {{
            background-color: {c.SEPARATOR_DARK};
            border: none;
            max-height: 1px;
        }}
        """

    def _light_stylesheet(self, c, s, t) -> str:
        return f"""
        /* ════════════════════════════════════════════════════════════════
           Apple Design System -- Light Theme
           ════════════════════════════════════════════════════════════════ */

        * {{
            font-family: {t.FONT_FAMILY};
            font-size: 15px;
            color: {c.LIGHT_TEXT_PRIMARY};
        }}

        QLabel {{
            color: {c.LIGHT_TEXT_PRIMARY};
            background-color: transparent;
        }}

        QMainWindow {{
            background-color: {c.LIGHT_BG_PRIMARY};
        }}

        QWidget {{
            background-color: transparent;
        }}

        QScrollArea {{
            border: none;
            background: transparent;
        }}

        QScrollBar:vertical {{
            background: transparent;
            width: 6px;
            margin: 4px 0;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: {c.FILL_TERTIARY_LIGHT};
            min-height: 30px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {c.FILL_SECONDARY_LIGHT};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: transparent;
        }}

        QScrollBar:horizontal {{
            background: transparent;
            height: 6px;
            margin: 0 4px;
            border-radius: 3px;
        }}
        QScrollBar::handle:horizontal {{
            background: {c.FILL_TERTIARY_LIGHT};
            min-width: 30px;
            border-radius: 3px;
        }}

        QPushButton {{
            background-color: {c.FILL_TERTIARY_LIGHT};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: {s.RADIUS_MEDIUM}px;
            padding: 8px 20px;
            font-size: 15px;
            font-weight: 500;
            color: {c.LIGHT_TEXT_PRIMARY};
            min-height: 20px;
        }}
        QPushButton:hover {{
            background-color: {c.FILL_SECONDARY_LIGHT};
        }}
        QPushButton:pressed {{
            background-color: {c.FILL_PRIMARY_LIGHT};
        }}
        QPushButton:disabled {{
            color: {c.LIGHT_TEXT_QUATERNARY};
            background-color: {c.FILL_QUATERNARY_LIGHT};
        }}

        QProgressBar {{
            background-color: {c.FILL_QUATERNARY_LIGHT};
            border: none;
            border-radius: 4px;
            text-align: center;
            color: transparent;
        }}
        QProgressBar::chunk {{
            background-color: {c.BLUE};
            border-radius: 4px;
        }}

        QComboBox {{
            background-color: {c.FILL_TERTIARY_LIGHT};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 6px 12px;
            font-size: 14px;
            color: {c.LIGHT_TEXT_PRIMARY};
            min-height: 20px;
        }}
        QComboBox:hover {{
            border-color: {c.FILL_SECONDARY_LIGHT};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {c.LIGHT_BG_SECONDARY};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 4px;
            selection-background-color: {c.FILL_PRIMARY_LIGHT};
            selection-color: {c.LIGHT_TEXT_PRIMARY};
            outline: none;
        }}

        QSlider::groove:horizontal {{
            background: {c.FILL_QUATERNARY_LIGHT};
            height: 4px;
            border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            background: white;
            width: 20px;
            height: 20px;
            margin: -8px 0;
            border-radius: 10px;
            border: 1px solid rgba(0, 0, 0, 0.15);
        }}
        QSlider::sub-page:horizontal {{
            background: {c.BLUE};
            border-radius: 2px;
        }}

        QLineEdit {{
            background-color: {c.LIGHT_BG_SECONDARY};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 8px 14px;
            font-size: 15px;
            color: {c.LIGHT_TEXT_PRIMARY};
            selection-background-color: {c.BLUE};
        }}
        QLineEdit:focus {{
            border-color: {c.BLUE};
        }}

        QTextEdit {{
            background-color: {c.LIGHT_BG_SECONDARY};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: {s.RADIUS_SMALL}px;
            padding: 8px;
            font-size: 14px;
            color: {c.LIGHT_TEXT_PRIMARY};
            selection-background-color: {c.BLUE};
        }}

        QCheckBox {{
            spacing: 8px;
            font-size: 14px;
            color: {c.LIGHT_TEXT_PRIMARY};
        }}
        QCheckBox::indicator {{
            width: 42px;
            height: 26px;
            border-radius: 13px;
            background-color: {c.FILL_SECONDARY_LIGHT};
            border: none;
        }}
        QCheckBox::indicator:checked {{
            background-color: {c.GREEN};
        }}

        QToolTip {{
            background-color: {c.LIGHT_BG_SECONDARY};
            border: 1px solid {c.GLASS_BORDER_LIGHT};
            border-radius: 8px;
            padding: 7px 12px;
            font-size: 13px;
            color: {c.LIGHT_TEXT_PRIMARY};
        }}

        QFrame[frameShape="4"] {{
            background-color: {c.SEPARATOR_LIGHT};
            border: none;
            max-height: 1px;
        }}
        """


# ════════════════════════════════════════════════════════════════════════
# Global theme instance
# ════════════════════════════════════════════════════════════════════════

theme_manager = ThemeManager()
