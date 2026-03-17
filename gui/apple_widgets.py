"""
Apple Design System -- Custom Widget Library for Storage Optimizer

Replaces all PySide6-Fluent-Widgets with custom Apple-inspired Qt widgets.
Each widget is styled via the centralized AppleTheme and responds to theme changes.

Widget inventory:
  - GlassCard          -- Frosted glass card container (replaces CardWidget)
  - AppleButton        -- Pill-shaped button (replaces PushButton)
  - PrimaryButton      -- Accent-filled primary action button (replaces PrimaryPushButton)
  - AppleToggle        -- iOS-style toggle switch (replaces SwitchButton)
  - AppleProgressBar   -- Thin rounded progress bar (replaces ProgressBar)
  - AppleIndeterminateBar -- Animated indeterminate progress
  - AppleScrollArea    -- Minimal scrollbar scroll area (replaces ScrollArea)
  - AppleComboBox      -- Clean dropdown (replaces ComboBox)
  - AppleSlider        -- Apple-style slider (replaces Slider)
  - AppleLineEdit      -- Clean text input (replaces LineEdit)
  - AppleTextEdit      -- Frosted text area (replaces TextEdit)
  - LargeTitle / Title1 / Title2 / Title3 / Headline / Body / Callout
    / Subheadline / Footnote / Caption1 / Caption2 -- Typography labels
  - AppleToast         -- Floating notification (replaces InfoBar)
  - AppleNavItem       -- Sidebar navigation item
  - AppleNavPanel      -- Sidebar navigation panel
  - AppleWindow        -- Main window with sidebar + stacked content
"""

from PySide6.QtCore import (
    Qt,
    Signal,
    QTimer,
    QPropertyAnimation,
    QEasingCurve,
    QSize,
    QPoint,
    QRect,
    Property,
    QParallelAnimationGroup,
    QSequentialAnimationGroup,
)
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QProgressBar,
    QComboBox,
    QSlider,
    QLineEdit,
    QTextEdit,
    QStackedWidget,
    QMainWindow,
    QGraphicsDropShadowEffect,
    QCheckBox,
    QSizePolicy,
    QGraphicsOpacityEffect,
    QApplication,
)
from PySide6.QtGui import (
    QFont,
    QColor,
    QPainter,
    QPainterPath,
    QBrush,
    QPen,
    QIcon,
    QPixmap,
    QTransform,
)

from gui.apple_theme import (
    AppleColors,
    AppleTypography,
    AppleSpacing,
    ThemeManager,
    theme_manager,
)


# ════════════════════════════════════════════════════════════════════════
# Typography Labels
# ════════════════════════════════════════════════════════════════════════


class _AppleLabel(QLabel):
    """Base class for Apple typography labels with theme awareness."""

    _scale = AppleTypography.BODY
    _color_override = None  # Set in subclasses to use a different default color

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._apply_font()
        self.setWordWrap(False)
        theme_manager.themeChanged.connect(self._apply_font)

    def _apply_font(self, _theme=None):
        self.setFont(AppleTypography.get_font(self._scale))
        # Build stylesheet: letter-spacing + color default
        _, _, spacing = self._scale

        if self._color_override:
            color = self._color_override
        else:
            color = (
                AppleColors.DARK_TEXT_PRIMARY
                if theme_manager.is_dark
                else AppleColors.LIGHT_TEXT_PRIMARY
            )

        parts = [f"color: {color};", "background-color: transparent;"]
        if spacing != "0px":
            parts.append(f"letter-spacing: {spacing};")
        self.setStyleSheet(" ".join(parts))


class LargeTitle(_AppleLabel):
    _scale = AppleTypography.LARGE_TITLE


class Title1(_AppleLabel):
    _scale = AppleTypography.TITLE_1


class Title2(_AppleLabel):
    _scale = AppleTypography.TITLE_2


class Title3(_AppleLabel):
    _scale = AppleTypography.TITLE_3


class Headline(_AppleLabel):
    _scale = AppleTypography.HEADLINE


class Body(_AppleLabel):
    _scale = AppleTypography.BODY


class Callout(_AppleLabel):
    _scale = AppleTypography.CALLOUT


class Subheadline(_AppleLabel):
    _scale = AppleTypography.SUBHEADLINE


class Footnote(_AppleLabel):
    _scale = AppleTypography.FOOTNOTE
    _color_override = None  # Will resolve to secondary at runtime

    def _apply_font(self, _theme=None):
        # Footnote uses secondary color by default
        self._color_override = (
            AppleColors.DARK_TEXT_SECONDARY
            if theme_manager.is_dark
            else AppleColors.LIGHT_TEXT_SECONDARY
        )
        super()._apply_font(_theme)


class Caption1(_AppleLabel):
    _scale = AppleTypography.CAPTION_1

    def _apply_font(self, _theme=None):
        # Caption defaults to secondary color
        self._color_override = (
            AppleColors.DARK_TEXT_SECONDARY
            if theme_manager.is_dark
            else AppleColors.LIGHT_TEXT_SECONDARY
        )
        super()._apply_font(_theme)


class Caption2(_AppleLabel):
    _scale = AppleTypography.CAPTION_2

    def _apply_font(self, _theme=None):
        # Caption2 defaults to tertiary color
        self._color_override = (
            AppleColors.DARK_TEXT_TERTIARY
            if theme_manager.is_dark
            else AppleColors.LIGHT_TEXT_TERTIARY
        )
        super()._apply_font(_theme)


# ════════════════════════════════════════════════════════════════════════
# GlassCard -- Frosted Glass Container
# ════════════════════════════════════════════════════════════════════════


class GlassCard(QFrame):
    """
    A frosted-glass card widget inspired by visionOS spatial design.
    Features rounded corners, a 1px top-edge highlight (simulates light from above),
    and a subtle two-tone background gradient for perceived elevation.

    NOTE: Uses custom paintEvent + CSS-only approach instead of
    QGraphicsDropShadowEffect to avoid QPainter conflicts with child
    widgets that have custom paintEvent().
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glassCard")
        self._hovered = False
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _update_style(self, _theme=None):
        c = AppleColors
        s = AppleSpacing
        if theme_manager.is_dark:
            # Base border (sides + bottom); top-edge highlight painted manually
            bg = c.GLASS_BG if not self._hovered else "rgba(52, 52, 55, 0.80)"
            self.setStyleSheet(f"""
                #glassCard {{
                    background-color: {bg};
                    border: 1px solid {c.GLASS_BORDER};
                    border-top: 1px solid {c.GLASS_BORDER_BRIGHT};
                    border-radius: {s.RADIUS_LARGE}px;
                }}
            """)
        else:
            bg = c.GLASS_BG_LIGHT if not self._hovered else "rgba(255, 255, 255, 0.90)"
            self.setStyleSheet(f"""
                #glassCard {{
                    background-color: {bg};
                    border: 1px solid {c.GLASS_BORDER_LIGHT};
                    border-top: 1px solid rgba(255, 255, 255, 0.80);
                    border-radius: {s.RADIUS_LARGE}px;
                }}
            """)

    def paintEvent(self, event):
        """Paint the card with a subtle top-to-bottom luminosity gradient for depth."""
        super().paintEvent(event)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        r = self.radius()
        rect = self.rect()

        # Subtle inner top-highlight: thin bright stripe at the very top
        if theme_manager.is_dark:
            highlight_color = QColor(255, 255, 255, 18)  # ~7% white
        else:
            highlight_color = QColor(255, 255, 255, 90)

        path = QPainterPath()
        path.addRoundedRect(
            rect.x() + 1,
            rect.y() + 1,
            rect.width() - 2,
            min(rect.height() // 3, 40),
            r - 1,
            r - 1,
        )
        p.fillPath(path, highlight_color)
        p.end()

    def radius(self):
        return AppleSpacing.RADIUS_LARGE

    def enterEvent(self, event):
        super().enterEvent(event)
        self._hovered = True
        self._update_style()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hovered = False
        self._update_style()


# ════════════════════════════════════════════════════════════════════════
# Buttons
# ════════════════════════════════════════════════════════════════════════


class AppleButton(QPushButton):
    """
    Secondary button with pill-shaped corners and subtle fill.
    Can optionally display an icon.
    """

    def __init__(self, text="", icon=None, parent=None):
        if icon:
            super().__init__(icon, text, parent)
        else:
            super().__init__(text, parent)
        self.setObjectName("appleButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(AppleTypography.get_font(AppleTypography.BODY))
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _update_style(self, _theme=None):
        c = AppleColors
        s = AppleSpacing
        if theme_manager.is_dark:
            self.setStyleSheet(f"""
                #appleButton {{
                    background-color: {c.FILL_TERTIARY_DARK};
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-top: 1px solid rgba(255, 255, 255, 0.20);
                    border-radius: {s.RADIUS_MEDIUM}px;
                    padding: 9px 26px;
                    color: {c.DARK_TEXT_PRIMARY};
                    font-size: 15px;
                    font-weight: 500;
                }}
                #appleButton:hover {{
                    background-color: {c.FILL_SECONDARY_DARK};
                    border-color: rgba(255, 255, 255, 0.18);
                }}
                #appleButton:pressed {{
                    background-color: {c.FILL_PRIMARY_DARK};
                }}
                #appleButton:disabled {{
                    color: {c.DARK_TEXT_QUATERNARY};
                    background-color: {c.FILL_QUATERNARY_DARK};
                }}
            """)
        else:
            self.setStyleSheet(f"""
                #appleButton {{
                    background-color: {c.FILL_TERTIARY_LIGHT};
                    border: 1px solid rgba(0, 0, 0, 0.10);
                    border-top: 1px solid rgba(255, 255, 255, 0.85);
                    border-radius: {s.RADIUS_MEDIUM}px;
                    padding: 9px 26px;
                    color: {c.LIGHT_TEXT_PRIMARY};
                    font-size: 15px;
                    font-weight: 500;
                }}
                #appleButton:hover {{
                    background-color: {c.FILL_SECONDARY_LIGHT};
                }}
                #appleButton:pressed {{
                    background-color: {c.FILL_PRIMARY_LIGHT};
                }}
                #appleButton:disabled {{
                    color: {c.LIGHT_TEXT_QUATERNARY};
                    background-color: {c.FILL_QUATERNARY_LIGHT};
                }}
            """)


class PrimaryButton(QPushButton):
    """
    Primary action button with accent color fill and pill shape.
    Apple-style vibrant accent background.
    """

    def __init__(self, text="", icon=None, parent=None):
        if icon:
            super().__init__(icon, text, parent)
        else:
            super().__init__(text, parent)
        self.setObjectName("primaryButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(AppleTypography.get_font(AppleTypography.BODY))
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _update_style(self, _theme=None):
        c = AppleColors
        s = AppleSpacing
        accent = c.BLUE_DARK if theme_manager.is_dark else c.BLUE
        self.setStyleSheet(f"""
            #primaryButton {{
                background-color: {accent};
                border: none;
                border-top: 1px solid rgba(255, 255, 255, 0.28);
                border-radius: {s.RADIUS_MEDIUM}px;
                padding: 10px 32px;
                color: white;
                font-size: 15px;
                font-weight: 600;
            }}
            #primaryButton:hover {{
                background-color: {"#2196F3" if theme_manager.is_dark else "#0066D6"};
            }}
            #primaryButton:pressed {{
                background-color: {"#1976D2" if theme_manager.is_dark else "#004AAD"};
                border-top-color: rgba(255, 255, 255, 0.15);
            }}
            #primaryButton:disabled {{
                background-color: {c.FILL_TERTIARY_DARK if theme_manager.is_dark else c.FILL_TERTIARY_LIGHT};
                border-top: none;
                color: {c.DARK_TEXT_QUATERNARY if theme_manager.is_dark else c.LIGHT_TEXT_QUATERNARY};
            }}
        """)


class TransparentButton(QPushButton):
    """Borderless transparent button for toolbars and inline actions."""

    def __init__(self, text="", icon=None, parent=None):
        if icon:
            super().__init__(icon, text, parent)
        else:
            super().__init__(text, parent)
        self.setObjectName("transparentButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(AppleTypography.get_font(AppleTypography.CALLOUT))
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _update_style(self, _theme=None):
        c = AppleColors
        s = AppleSpacing
        if theme_manager.is_dark:
            self.setStyleSheet(f"""
                #transparentButton {{
                    background-color: transparent;
                    border: 1px solid {c.GLASS_BORDER};
                    border-radius: {s.RADIUS_SMALL}px;
                    padding: 4px 12px;
                    color: {c.DARK_TEXT_PRIMARY};
                    font-size: 13px;
                }}
                #transparentButton:hover {{
                    background-color: {c.FILL_QUATERNARY_DARK};
                    border-color: {c.FILL_TERTIARY_DARK};
                }}
                #transparentButton:pressed {{
                    background-color: {c.FILL_TERTIARY_DARK};
                }}
            """)
        else:
            self.setStyleSheet(f"""
                #transparentButton {{
                    background-color: transparent;
                    border: 1px solid {c.GLASS_BORDER_LIGHT};
                    border-radius: {s.RADIUS_SMALL}px;
                    padding: 4px 12px;
                    color: {c.LIGHT_TEXT_PRIMARY};
                    font-size: 13px;
                }}
                #transparentButton:hover {{
                    background-color: {c.FILL_QUATERNARY_LIGHT};
                    border-color: {c.FILL_TERTIARY_LIGHT};
                }}
                #transparentButton:pressed {{
                    background-color: {c.FILL_TERTIARY_LIGHT};
                }}
            """)


# ════════════════════════════════════════════════════════════════════════
# Toggle Switch (iOS-style)
# ════════════════════════════════════════════════════════════════════════


class AppleToggle(QWidget):
    """
    iOS-style toggle switch with smooth sliding animation.
    Emits checkedChanged(bool) on state change.
    """

    checkedChanged = Signal(bool)

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._checked = False
        self._thumb_position = 3
        self._thumb_scale = 1.0  # For press animation
        self._text = text
        self.setFixedSize(51 + (len(text) * 8 if text else 0), 31)
        self.setCursor(Qt.PointingHandCursor)

        # Animation for thumb sliding
        self._animation = QPropertyAnimation(self, b"thumb_position")
        self._animation.setDuration(250)
        self._animation.setEasingCurve(QEasingCurve.Type.OutBack)  # Spring overshoot

        # Scale animation for press feedback
        self._scale_anim = QPropertyAnimation(self, b"thumb_scale")
        self._scale_anim.setDuration(120)
        self._scale_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_thumb_position(self):
        return self._thumb_position

    def _set_thumb_position(self, pos):
        self._thumb_position = pos
        self.update()

    thumb_position = Property(int, _get_thumb_position, _set_thumb_position)

    def _get_thumb_scale(self):
        return self._thumb_scale

    def _set_thumb_scale(self, scale):
        self._thumb_scale = scale
        self.update()

    thumb_scale = Property(float, _get_thumb_scale, _set_thumb_scale)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool):
        if self._checked != checked:
            self._checked = checked
            self.checkedChanged.emit(checked)
        # Always sync the visual thumb position (prevents animation desync)
        target = 26 if checked else 3
        if self._thumb_position != target:
            self._animation.stop()
            self._animation.setStartValue(self._thumb_position)
            self._animation.setEndValue(target)
            self._animation.start()

    def setEnabled(self, enabled: bool):
        super().setEnabled(enabled)
        self.update()

    def setText(self, text: str):
        self._text = text
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Squeeze animation: expand thumb slightly before toggling
            self._scale_anim.stop()
            self._scale_anim.setStartValue(1.0)
            self._scale_anim.setEndValue(1.15)
            self._scale_anim.start()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Release: snap back to normal and toggle
            self._scale_anim.stop()
            self._scale_anim.setStartValue(self._thumb_scale)
            self._scale_anim.setEndValue(1.0)
            self._scale_anim.start()
            self.setChecked(not self._checked)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        c = AppleColors

        # Track
        track_rect = QRect(0, 0, 51, 31)
        track_path = QPainterPath()
        track_path.addRoundedRect(0, 0, 51, 31, 15.5, 15.5)

        if not self.isEnabled():
            p.fillPath(track_path, QColor(120, 120, 128, 40))
        elif self._checked:
            color = QColor(c.GREEN_DARK) if theme_manager.is_dark else QColor(c.GREEN)
            p.fillPath(track_path, color)
        else:
            if theme_manager.is_dark:
                p.fillPath(track_path, QColor(120, 120, 128, 90))
            else:
                p.fillPath(track_path, QColor(120, 120, 128, 50))
                p.setPen(QPen(QColor(0, 0, 0, 20), 1))
                p.drawPath(track_path)

        # Thumb
        thumb_size = 25
        thumb_y = 3
        # Apply scale transform around thumb center
        scaled_size = int(thumb_size * self._thumb_scale)
        scale_offset = (scaled_size - thumb_size) // 2
        thumb_x = self._thumb_position - scale_offset
        thumb_y_scaled = thumb_y - scale_offset
        thumb_path = QPainterPath()
        thumb_path.addEllipse(thumb_x, thumb_y_scaled, scaled_size, scaled_size)

        # Thumb shadow
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawEllipse(thumb_x, thumb_y_scaled + 1, scaled_size, scaled_size)

        # Thumb fill
        p.setBrush(QColor("white"))
        p.drawEllipse(thumb_x, thumb_y_scaled, scaled_size, scaled_size)

        # Text label (if any)
        if self._text:
            p.setFont(AppleTypography.get_font(AppleTypography.SUBHEADLINE))
            text_color = QColor(theme_manager.text_primary())
            p.setPen(text_color)
            p.drawText(58, 0, 200, 31, Qt.AlignVCenter, self._text)

        p.end()


# ════════════════════════════════════════════════════════════════════════
# Progress Bars
# ════════════════════════════════════════════════════════════════════════


class AppleProgressBar(QProgressBar):
    """Thin, rounded progress bar with Apple-style accent fill."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self.setTextVisible(False)
        self._accent_color = AppleColors.BLUE_DARK
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def set_accent(self, color: str):
        """Override the fill color."""
        self._accent_color = color
        self._update_style()

    def _update_style(self, _theme=None):
        c = AppleColors
        fill = (
            c.FILL_QUATERNARY_DARK if theme_manager.is_dark else c.FILL_QUATERNARY_LIGHT
        )
        self.setStyleSheet(f"""
            QProgressBar {{
                background-color: {fill};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {self._accent_color};
                border-radius: 3px;
            }}
        """)


class AppleIndeterminateBar(QWidget):
    """Animated indeterminate progress indicator -- Apple-style pulsing bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(4)
        self._position = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._running = False

    def start(self):
        self._running = True
        self._timer.start(16)  # ~60fps
        self.show()

    def stop(self):
        self._running = False
        self._timer.stop()

    def paintEvent(self, event):
        if not self._running:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        c = AppleColors

        # Track
        track_color = QColor(120, 120, 128, 30)
        p.setPen(Qt.NoPen)
        p.setBrush(track_color)
        p.drawRoundedRect(0, 0, w, h, 2, 2)

        # Moving indicator
        indicator_w = int(w * 0.3)
        x = int(self._position * (w + indicator_w)) - indicator_w
        accent = QColor(c.BLUE_DARK if theme_manager.is_dark else c.BLUE)
        p.setBrush(accent)
        p.drawRoundedRect(max(0, x), 0, min(indicator_w, w - max(0, x)), h, 2, 2)

        p.end()

    def _animate(self):
        self._position += 0.008
        if self._position > 1.3:
            self._position = -0.3
        self.update()


# ════════════════════════════════════════════════════════════════════════
# Scroll Area
# ════════════════════════════════════════════════════════════════════════


class AppleScrollArea(QScrollArea):
    """
    Scroll area with minimal Apple-style scrollbars.
    Scrollbars appear thin and only on hover.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
        """)


# ════════════════════════════════════════════════════════════════════════
# Toast Notification
# ════════════════════════════════════════════════════════════════════════


class AppleToast(QFrame):
    """
    Floating toast notification inspired by Apple's notification banners.
    Auto-dismisses after a configurable duration.
    """

    def __init__(self, title, content="", level="info", duration=3000, parent=None):
        super().__init__(parent)
        self.setObjectName("appleToast")
        self.setFixedHeight(60)
        self.setMinimumWidth(320)
        self.setMaximumWidth(500)

        # Position at top-right of parent
        self._duration = duration
        self._setup_ui(title, content, level)
        self._setup_style(level)
        self._add_shadow()

        # Auto-dismiss
        if duration > 0:
            QTimer.singleShot(duration, self._dismiss)

    def _setup_ui(self, title, content, level):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # Status dot
        dot = QLabel()
        dot.setFixedSize(8, 8)
        color_map = {
            "success": AppleColors.GREEN_DARK,
            "warning": AppleColors.ORANGE_DARK,
            "error": AppleColors.RED_DARK,
            "info": AppleColors.BLUE_DARK,
        }
        dot_color = color_map.get(level, AppleColors.BLUE_DARK)
        dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 4px;")
        layout.addWidget(dot)

        # Text
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title_label = Headline(title)
        text_layout.addWidget(title_label)
        if content:
            content_label = Caption1(content)
            content_label.setStyleSheet(
                f"color: {AppleColors.DARK_TEXT_SECONDARY if theme_manager.is_dark else AppleColors.LIGHT_TEXT_SECONDARY};"
            )
            text_layout.addWidget(content_label)
        layout.addLayout(text_layout, stretch=1)

        # Close button
        close_btn = QPushButton("x")
        close_btn.setFixedSize(24, 24)
        close_btn.setObjectName("toastClose")
        close_btn.setStyleSheet("""
            #toastClose {
                background: transparent;
                border: none;
                color: rgba(255, 255, 255, 0.4);
                font-size: 14px;
                border-radius: 12px;
            }
            #toastClose:hover {
                background: rgba(255, 255, 255, 0.1);
                color: rgba(255, 255, 255, 0.7);
            }
        """)
        close_btn.clicked.connect(self._dismiss)
        layout.addWidget(close_btn)

    def _setup_style(self, level):
        c = AppleColors
        if theme_manager.is_dark:
            self.setStyleSheet(f"""
                #appleToast {{
                    background-color: {c.GLASS_BG};
                    border: 1px solid {c.GLASS_BORDER};
                    border-radius: {AppleSpacing.RADIUS_MEDIUM}px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                #appleToast {{
                    background-color: {c.GLASS_BG_LIGHT};
                    border: 1px solid {c.GLASS_BORDER_LIGHT};
                    border-radius: {AppleSpacing.RADIUS_MEDIUM}px;
                }}
            """)

    def _add_shadow(self):
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 60))
        self.setGraphicsEffect(shadow)

    def _dismiss(self):
        """Fade-out dismiss animation."""
        self._dismiss_opacity = QGraphicsOpacityEffect(self)
        self._dismiss_opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._dismiss_opacity)
        self._dismiss_anim = QPropertyAnimation(self._dismiss_opacity, b"opacity")
        self._dismiss_anim.setDuration(250)
        self._dismiss_anim.setStartValue(1.0)
        self._dismiss_anim.setEndValue(0.0)
        self._dismiss_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._dismiss_anim.finished.connect(lambda: (self.hide(), self.deleteLater()))
        self._dismiss_anim.start()

    def show_at_top_right(self, parent):
        """Position and show at top-right of parent widget with slide-in animation."""
        if parent:
            target_x = parent.width() - self.width() - 20
            start_x = parent.width() + 10  # Start off-screen right
            y = 20
            self.setParent(parent)
            self.move(start_x, y)
            self.show()
            self.raise_()
            # Slide in from right
            self._slide_anim = QPropertyAnimation(self, b"pos")
            self._slide_anim.setDuration(350)
            self._slide_anim.setStartValue(QPoint(start_x, y))
            self._slide_anim.setEndValue(QPoint(target_x, y))
            self._slide_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._slide_anim.start()

    @staticmethod
    def success(title, content="", parent=None, duration=3000):
        toast = AppleToast(title, content, "success", duration, parent)
        toast.show_at_top_right(parent)
        return toast

    @staticmethod
    def warning(title, content="", parent=None, duration=3000):
        toast = AppleToast(title, content, "warning", duration, parent)
        toast.show_at_top_right(parent)
        return toast

    @staticmethod
    def error(title, content="", parent=None, duration=3000):
        toast = AppleToast(title, content, "error", duration, parent)
        toast.show_at_top_right(parent)
        return toast

    @staticmethod
    def info(title, content="", parent=None, duration=3000):
        toast = AppleToast(title, content, "info", duration, parent)
        toast.show_at_top_right(parent)
        return toast


# ════════════════════════════════════════════════════════════════════════
# Navigation Panel
# ════════════════════════════════════════════════════════════════════════


class AppleNavItem(QPushButton):
    """
    A single navigation item in the sidebar.
    Features a rounded selection pill indicator when active.
    """

    def __init__(self, text, icon=None, parent=None):
        super().__init__(parent)
        self._active = False
        self._icon_char = icon  # Can be a QIcon or unicode character
        self.setText(text)
        self.setFixedHeight(AppleSpacing.NAV_ITEM_HEIGHT)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self.setFont(AppleTypography.get_font(AppleTypography.BODY))
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def set_active(self, active: bool):
        self._active = active
        self.setChecked(active)
        self._update_style()

    def _update_style(self, _theme=None):
        c = AppleColors
        s = AppleSpacing
        accent = c.BLUE_DARK if theme_manager.is_dark else c.BLUE

        if theme_manager.is_dark:
            bg = f"rgba(10, 132, 255, 0.22)" if self._active else "transparent"
            text_color = "#FFFFFF" if self._active else c.DARK_TEXT_SECONDARY
            hover_bg = (
                f"rgba(10, 132, 255, 0.14)"
                if self._active
                else "rgba(255, 255, 255, 0.06)"
            )
        else:
            bg = f"rgba(0, 122, 255, 0.14)" if self._active else "transparent"
            text_color = accent if self._active else c.LIGHT_TEXT_SECONDARY
            hover_bg = (
                f"rgba(0, 122, 255, 0.10)" if self._active else c.FILL_QUATERNARY_LIGHT
            )

        self.setStyleSheet(f"""
            AppleNavItem {{
                background-color: {bg};
                border: none;
                border-radius: {s.NAV_ITEM_RADIUS}px;
                padding: 0 16px;
                text-align: left;
                color: {text_color};
                font-size: 14px;
                font-weight: {"600" if self._active else "400"};
            }}
            AppleNavItem:hover {{
                background-color: {hover_bg};
            }}
        """)


class AppleNavSeparator(QFrame):
    """Thin separator line for the sidebar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _update_style(self, _theme=None):
        color = (
            AppleColors.SEPARATOR_DARK
            if theme_manager.is_dark
            else AppleColors.SEPARATOR_LIGHT
        )
        self.setStyleSheet(f"background-color: {color}; margin: 8px 16px;")


class AppleNavPanel(QWidget):
    """
    Sidebar navigation panel with icon + text items, separators,
    and bottom-pinned items. Translucent background with Apple styling.
    """

    itemClicked = Signal(str)  # Emits the route key

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(AppleSpacing.SIDEBAR_WIDTH)
        self._items = {}  # route_key -> AppleNavItem
        self._current = None

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(12, 20, 12, 16)
        self._layout.setSpacing(4)

        # App title area
        self._title_label = Headline("AI Storage Optimizer")
        self._title_label.setContentsMargins(8, 4, 8, 16)
        self._title_label.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_PRIMARY}; font-size: 15px; font-weight: 600;"
        )
        self._layout.addWidget(self._title_label)

        # Top items container
        self._top_layout = QVBoxLayout()
        self._top_layout.setSpacing(2)
        self._layout.addLayout(self._top_layout)

        self._layout.addStretch(1)

        # Bottom items container
        self._bottom_layout = QVBoxLayout()
        self._bottom_layout.setSpacing(2)
        self._layout.addLayout(self._bottom_layout)

        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def _make_section_label(self, text: str) -> QLabel:
        """Create an uppercase section header label for nav grouping."""
        label = Caption2(text.upper())
        label.setContentsMargins(16, 10, 16, 2)
        label.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_TERTIARY}; "
            f"font-size: 10px; font-weight: 600; letter-spacing: 0.8px;"
        )
        return label

    def add_item(self, route_key, text, icon=None, position="top"):
        """Add a navigation item."""
        item = AppleNavItem(text, icon, self)
        item.clicked.connect(lambda: self._on_item_clicked(route_key))
        self._items[route_key] = item

        if position == "bottom":
            self._bottom_layout.addWidget(item)
        else:
            self._top_layout.addWidget(item)

        return item

    def add_separator(self):
        """Add a visual separator line."""
        sep = AppleNavSeparator(self)
        self._top_layout.addWidget(sep)

    def add_section_label(self, text: str, position="top"):
        """Add a section group header (e.g. 'MAIN', 'TOOLS')."""
        label = self._make_section_label(text)
        if position == "bottom":
            self._bottom_layout.addWidget(label)
        else:
            self._top_layout.addWidget(label)
        return label

    def set_current(self, route_key):
        """Highlight the active navigation item."""
        if self._current and self._current in self._items:
            self._items[self._current].set_active(False)
        self._current = route_key
        if route_key in self._items:
            self._items[route_key].set_active(True)

    def _on_item_clicked(self, route_key):
        self.set_current(route_key)
        self.itemClicked.emit(route_key)

    def _update_style(self, _theme=None):
        c = AppleColors
        if theme_manager.is_dark:
            self.setStyleSheet(f"""
                AppleNavPanel {{
                    background-color: rgba(20, 20, 22, 0.97);
                    border-right: 1px solid rgba(60, 60, 65, 0.80);
                }}
            """)
            # Update title label color
            self._title_label.setStyleSheet(
                f"color: {c.DARK_TEXT_PRIMARY}; font-size: 15px; font-weight: 600;"
            )
        else:
            self.setStyleSheet(f"""
                AppleNavPanel {{
                    background-color: rgba(240, 240, 245, 0.95);
                    border-right: 1px solid {c.SEPARATOR_LIGHT};
                }}
            """)
            self._title_label.setStyleSheet(
                f"color: {c.LIGHT_TEXT_PRIMARY}; font-size: 15px; font-weight: 600;"
            )


# ════════════════════════════════════════════════════════════════════════
# AppleWindow -- Main Window Shell
# ════════════════════════════════════════════════════════════════════════


class AppleWindow(QMainWindow):
    """
    Main application window with Apple-inspired sidebar navigation
    and stacked content area. Replaces FluentWindow.

    API:
      - addSubInterface(widget, icon, text, position="top")
      - switchTo(widget)
      - navigationInterface  (access to nav panel)
    """

    def __init__(self):
        super().__init__()
        self._interfaces = {}  # route_key -> widget
        self._central = QWidget()
        self.setCentralWidget(self._central)

        # Main horizontal layout: sidebar | content
        self._main_layout = QHBoxLayout(self._central)
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.setSpacing(0)

        # Navigation panel
        self.navigationInterface = AppleNavPanel(self)
        self._main_layout.addWidget(self.navigationInterface)

        # Content stack
        self._stack = QStackedWidget()
        self._main_layout.addWidget(self._stack, stretch=1)

        # Page transition: lightweight overlay that fades over the content
        # This avoids QGraphicsOpacityEffect on the stack which conflicts
        # with child widgets that have custom paintEvent().
        self._fade_overlay = QFrame(self._stack)
        self._fade_overlay.setStyleSheet("background-color: rgba(0, 0, 0, 0);")
        self._fade_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._fade_overlay.hide()
        self._overlay_opacity = QGraphicsOpacityEffect(self._fade_overlay)
        self._overlay_opacity.setOpacity(0.0)
        self._fade_overlay.setGraphicsEffect(self._overlay_opacity)
        self._fade_anim = QPropertyAnimation(self._overlay_opacity, b"opacity")
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_phase = None  # "in" or "out"
        self._fade_anim.finished.connect(self._on_fade_finished)
        self._pending_switch = None

        # Connect navigation clicks to page switching
        self.navigationInterface.itemClicked.connect(self._on_nav_clicked)

        # Apply theme
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

    def addSubInterface(self, widget, icon, text, position="top"):
        """Register a page widget with the navigation."""
        route_key = widget.objectName()
        if not route_key:
            route_key = text.lower().replace(" ", "_")
            widget.setObjectName(route_key)

        self._interfaces[route_key] = widget
        self._stack.addWidget(widget)
        self.navigationInterface.add_item(route_key, text, icon, position)

    def switchTo(self, widget):
        """Switch the content area to the given widget with a crossfade."""
        route_key = widget.objectName()
        if route_key in self._interfaces:
            self._animate_switch(widget, route_key)

    def _on_nav_clicked(self, route_key):
        if route_key in self._interfaces:
            widget = self._interfaces[route_key]
            self._animate_switch(widget, route_key)

    def _animate_switch(self, widget, route_key):
        """Flash a dark overlay during page switch for a subtle crossfade."""
        if self._stack.currentWidget() is widget:
            return
        # Stop any running animation
        self._fade_anim.stop()
        self._pending_switch = (widget, route_key)

        # Size overlay to fill the stack
        self._fade_overlay.setGeometry(self._stack.rect())
        bg = (
            AppleColors.DARK_BG_PRIMARY
            if theme_manager.is_dark
            else AppleColors.LIGHT_BG_PRIMARY
        )
        self._fade_overlay.setStyleSheet(f"background-color: {bg};")
        self._fade_overlay.show()
        self._fade_overlay.raise_()

        # Fade overlay IN (covers current page)
        self._overlay_opacity.setOpacity(0.0)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setDuration(80)
        self._fade_phase = "in"
        self._fade_anim.start()

    def _on_fade_finished(self):
        """Single handler for all fade animation completions."""
        if self._fade_phase == "in":
            # Overlay is now opaque -- switch the page underneath
            if self._pending_switch:
                widget, route_key = self._pending_switch
                self._pending_switch = None
                self._stack.setCurrentWidget(widget)
                self.navigationInterface.set_current(route_key)
            # Now fade overlay OUT (reveals new page)
            self._fade_anim.setStartValue(1.0)
            self._fade_anim.setEndValue(0.0)
            self._fade_anim.setDuration(160)
            self._fade_phase = "out"
            self._fade_anim.start()
        elif self._fade_phase == "out":
            # Overlay fully transparent -- hide it
            self._fade_phase = None
            self._fade_overlay.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Keep overlay sized to stack
        if hasattr(self, "_fade_overlay"):
            self._fade_overlay.setGeometry(self._stack.rect())

    def _update_style(self, _theme=None):
        bg = (
            AppleColors.DARK_BG_PRIMARY
            if theme_manager.is_dark
            else AppleColors.LIGHT_BG_PRIMARY
        )
        self.setStyleSheet(f"QMainWindow {{ background-color: {bg}; }}")
