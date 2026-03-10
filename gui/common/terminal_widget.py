from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTextEdit

from gui.apple_widgets import TransparentButton, Headline
from gui.apple_icons import AppIcon, icon_qicon
from gui.apple_theme import AppleColors, AppleSpacing, AppleTypography


class TerminalWidget(QWidget):
    """A slide-up terminal panel for live logs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAutoFillBackground(True)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(16, 16, 16, 16)

        # Header
        self.headerLayout = QHBoxLayout()
        self.titleLabel = Headline("Diagnostic Terminal", self)
        self.clearBtn = TransparentButton(
            "Clear", icon=icon_qicon(AppIcon.DELETE, 16), parent=self
        )
        self.clearBtn.setToolTip("Clear Log")
        self.clearBtn.clicked.connect(self.clear_log)

        self.headerLayout.addWidget(self.titleLabel)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.clearBtn)

        # Text output
        self.textEdit = QTextEdit(self)
        self.textEdit.setReadOnly(True)
        self.textEdit.setMinimumHeight(150)
        # Use monospace
        from PySide6.QtGui import QFont

        font = QFont()
        font.setFamilies(AppleTypography.MONO_FAMILY.split(", "))
        font.setPixelSize(13)
        self.textEdit.setFont(font)

        self.vBoxLayout.addLayout(self.headerLayout)
        self.vBoxLayout.addWidget(self.textEdit)

        # Apply glass background
        self.setStyleSheet(f"""
            TerminalWidget {{
                background-color: {AppleColors.GLASS_BG};
                border-top: 1px solid {AppleColors.GLASS_BORDER};
            }}
        """)

    def append_log(self, text):
        from datetime import datetime

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.textEdit.append(f"[{timestamp}] {text}")

    def append_ai_log(self, text):
        from datetime import datetime

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.textEdit.append(
            f"<span style='color: {AppleColors.PURPLE_DARK};'>[{timestamp}] [AI REASONING] {text}</span>"
        )

    def clear_log(self):
        self.textEdit.clear()
