"""
Apple Design System -- Icon Mapping

Provides a lightweight icon system using Segoe Fluent Icons (ships with Windows 11)
and Segoe UI Symbol as fallback. These render as clean, thin-line icons similar to
SF Symbols / Phosphor Icons.

For views that need QIcon objects, we render text-based icons into QPixmaps
using the Segoe Fluent Icons font which provides 1000+ modern glyphs.

Usage:
    from gui.apple_icons import AppIcon, icon_label, icon_pixmap

    # As a QLabel with icon
    label = icon_label(AppIcon.HOME, size=20, parent=self)

    # As a QIcon for buttons
    btn = QPushButton()
    btn.setIcon(icon_pixmap(AppIcon.SEARCH, 20))
"""

from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QIcon
from PySide6.QtWidgets import QLabel

from gui.apple_theme import AppleColors, theme_manager


class AppIcon:
    """
    Icon constants using Segoe Fluent Icons (Windows 11) codepoints.
    Falls back to Segoe MDL2 Assets on Windows 10.

    These map to thin, modern icons matching the Phosphor Icons style.
    """

    # ── Navigation ─────────────────────────────────────────────────────
    HOME = "\ue80f"  # Home
    SEARCH = "\ue721"  # Search
    SETTINGS = "\ue713"  # Settings gear
    HISTORY = "\ue81c"  # Clock / History
    CHAT = "\ue8bd"  # Chat bubble
    TERMINAL = "\ue756"  # Command prompt
    INFO = "\ue946"  # Info circle
    LAYOUT = "\ue71d"  # Grid / Layout

    # ── Actions ────────────────────────────────────────────────────────
    DELETE = "\ue74d"  # Delete / Trash
    REFRESH = "\ue72c"  # Refresh
    PLAY = "\ue768"  # Play
    SEND = "\ue724"  # Send / Arrow
    ADD = "\ue710"  # Plus / Add
    CLOSE = "\ue711"  # Close / X
    CHECK = "\ue73e"  # Checkmark
    SAVE = "\ue74e"  # Save / Disk

    # ── Files & Storage ────────────────────────────────────────────────
    FOLDER = "\ue838"  # Folder
    FOLDER_ADD = "\ue8de"  # Folder with plus
    DOCUMENT = "\ue8a5"  # Document / File
    STORAGE = "\ueda2"  # Hard drive
    DOWNLOAD = "\ue896"  # Download arrow

    # ── System ─────────────────────────────────────────────────────────
    SHIELD = "\ue83d"  # Shield / Security
    HEART = "\ueb51"  # Heart / Health
    SPEED = "\uec4a"  # Speedometer
    UPDATE = "\ue777"  # Update arrows
    CERTIFICATE = "\ueb95"  # Certificate / Trust

    # ── AI & Analysis ──────────────────────────────────────────────────
    ROBOT = "\ue99a"  # Robot / AI
    BRAIN = "\ue945"  # Brain / Intelligence (uses lightbulb as proxy)
    SPARKLE = "\ue734"  # Star / Sparkle
    CHART = "\ue9d9"  # Chart / Analytics
    PEOPLE = "\ue77b"  # People

    # ── Media & Categories ─────────────────────────────────────────────
    GAME = "\ue7fc"  # Game controller
    CODE = "\ue943"  # Code brackets
    VIDEO = "\ue714"  # Video
    PALETTE = "\ue790"  # Palette / Color
    EDUCATION = "\ue82d"  # Graduation cap
    GLOBE = "\ue774"  # Globe

    # ── Arrows & Direction ─────────────────────────────────────────────
    ARROW_UP = "\ue70e"  # Arrow up
    ARROW_DOWN = "\ue70d"  # Arrow down
    ARROW_RIGHT = "\ue72a"  # Arrow right
    ARROW_LEFT = "\ue72b"  # Arrow left
    MOVE = "\ue7c2"  # Move / Drag
    EXPAND = "\ue740"  # Expand / Fullscreen

    # ── Status ─────────────────────────────────────────────────────────
    WARNING = "\ue7ba"  # Warning triangle
    ERROR_ICON = "\ue783"  # Error circle
    SUCCESS = "\ue73e"  # Check circle
    SYNC = "\ue895"  # Sync arrows
    PIE = "\ueb05"  # Pie chart

    # ── Misc ───────────────────────────────────────────────────────────
    BRUSH = "\ue771"  # Paintbrush
    TRANSPARENT = "\ue7f7"  # Transparency / Layers
    CANCEL = "\ue711"  # Cancel / X


# ════════════════════════════════════════════════════════════════════════
# Rendering Helpers
# ════════════════════════════════════════════════════════════════════════

_ICON_FONT_FAMILIES = ["Segoe Fluent Icons", "Segoe MDL2 Assets", "Segoe UI Symbol"]


def _get_icon_font(size: int) -> QFont:
    """Get the best available icon font on the system."""
    font = QFont()
    font.setFamilies(_ICON_FONT_FAMILIES)
    font.setPixelSize(size)
    return font


def icon_pixmap(icon_char: str, size: int = 20, color: str = None) -> QPixmap:
    """
    Render an icon character into a QPixmap.

    Args:
        icon_char: Unicode character from AppIcon
        size: Pixel size of the output pixmap
        color: Override color (hex string). Defaults to theme text color.

    Returns:
        QPixmap with the icon rendered
    """
    if color is None:
        color = theme_manager.text_primary()

    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))  # Transparent

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    font = _get_icon_font(size)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRect(0, 0, size, size), Qt.AlignCenter, icon_char)
    painter.end()

    return pixmap


def icon_qicon(icon_char: str, size: int = 20, color: str = None) -> QIcon:
    """Create a QIcon from an icon character."""
    return QIcon(icon_pixmap(icon_char, size, color))


def icon_label(
    icon_char: str, size: int = 20, color: str = None, parent=None
) -> QLabel:
    """
    Create a QLabel displaying an icon character.
    Uses the Segoe Fluent Icons font directly for crisp rendering.

    Args:
        icon_char: Unicode character from AppIcon
        size: Font pixel size
        color: Override color
        parent: Parent widget

    Returns:
        QLabel configured as an icon
    """
    label = QLabel(icon_char, parent)
    label.setFont(_get_icon_font(size))
    label.setFixedSize(size + 4, size + 4)
    label.setAlignment(Qt.AlignCenter)

    if color is None:
        color = theme_manager.text_primary()
    label.setStyleSheet(f"color: {color}; background: transparent; border: none;")

    return label
