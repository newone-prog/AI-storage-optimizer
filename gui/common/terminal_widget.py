import sys
from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTextEdit

from gui.apple_widgets import TransparentButton, Headline, Caption1
from gui.apple_icons import AppIcon, icon_qicon
from gui.apple_theme import AppleColors, AppleSpacing, AppleTypography, theme_manager


class StreamRedirector(QObject):
    """
    Captures writes to stdout/stderr and emits them as Qt signals
    so they can be safely appended to the in-app terminal from any thread.
    Also forwards to the original stream so IDE consoles still work.
    """

    text_written = Signal(str)

    def __init__(self, original_stream=None):
        super().__init__()
        self._original = original_stream

    def write(self, text):
        if text and text.strip():
            self.text_written.emit(text.rstrip("\n"))
        # Forward to original stream (if any) so debuggers/IDEs still see output
        if self._original:
            try:
                self._original.write(text)
                self._original.flush()
            except Exception:
                pass

    def flush(self):
        if self._original:
            try:
                self._original.flush()
            except Exception:
                pass

    def fileno(self):
        if self._original:
            return self._original.fileno()
        raise OSError("StreamRedirector has no underlying fileno")

    def isatty(self):
        return False


class TerminalWidget(QWidget):
    """
    An embedded terminal panel for live logs.
    Can be used as a floating overlay OR embedded directly in a layout.
    Captures stdout/stderr so the external console window is no longer needed.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAutoFillBackground(True)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(16, 12, 16, 12)
        self.vBoxLayout.setSpacing(8)

        # Header
        self.headerLayout = QHBoxLayout()
        self.headerLayout.setSpacing(8)
        self.titleLabel = Headline("Terminal Log", self)
        self.lineCount = Caption1("0 lines", self)
        self.clearBtn = TransparentButton(
            "Clear", icon=icon_qicon(AppIcon.DELETE, 16), parent=self
        )
        self.clearBtn.setToolTip("Clear Log")
        self.clearBtn.clicked.connect(self.clear_log)

        self.headerLayout.addWidget(self.titleLabel)
        self.headerLayout.addWidget(self.lineCount)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.clearBtn)

        # Text output
        self.textEdit = QTextEdit(self)
        self.textEdit.setReadOnly(True)
        self.textEdit.setMinimumHeight(120)
        # Use monospace
        from PySide6.QtGui import QFont

        font = QFont()
        font.setFamilies(AppleTypography.MONO_FAMILY.split(", "))
        font.setPixelSize(12)
        self.textEdit.setFont(font)

        self.vBoxLayout.addLayout(self.headerLayout)
        self.vBoxLayout.addWidget(self.textEdit)

        self._line_count = 0
        self._max_lines = 2000  # Prevent unbounded memory growth

        # Apply glass background
        self._update_style()
        theme_manager.themeChanged.connect(self._update_style)

        # Stream redirectors (created but not installed until install_redirectors)
        self._stdout_redirector = None
        self._stderr_redirector = None

    def _update_style(self, _theme=None):
        c = AppleColors
        if theme_manager.is_dark:
            self.setStyleSheet(f"""
                TerminalWidget {{
                    background-color: rgba(18, 18, 20, 0.95);
                    border: 1px solid {c.GLASS_BORDER};
                    border-radius: {AppleSpacing.RADIUS_MEDIUM}px;
                }}
            """)
            self.textEdit.setStyleSheet(f"""
                QTextEdit {{
                    background-color: rgba(10, 10, 12, 0.90);
                    border: 1px solid {c.GLASS_BORDER};
                    border-radius: {AppleSpacing.RADIUS_SMALL}px;
                    color: {c.GREEN_DARK};
                    padding: 8px;
                    font-size: 12px;
                    selection-background-color: {c.BLUE_DARK};
                }}
            """)
        else:
            self.setStyleSheet(f"""
                TerminalWidget {{
                    background-color: rgba(240, 240, 245, 0.95);
                    border: 1px solid {c.GLASS_BORDER_LIGHT};
                    border-radius: {AppleSpacing.RADIUS_MEDIUM}px;
                }}
            """)
            self.textEdit.setStyleSheet(f"""
                QTextEdit {{
                    background-color: rgba(255, 255, 255, 0.90);
                    border: 1px solid {c.GLASS_BORDER_LIGHT};
                    border-radius: {AppleSpacing.RADIUS_SMALL}px;
                    color: #1C1C1E;
                    padding: 8px;
                    font-size: 12px;
                    selection-background-color: {c.BLUE};
                }}
            """)

    def install_redirectors(self):
        """
        Replace sys.stdout and sys.stderr with redirectors that pipe
        all output into this terminal widget. Call this ONCE after the
        QApplication is created.
        """
        self._stdout_redirector = StreamRedirector(sys.__stdout__)
        self._stderr_redirector = StreamRedirector(sys.__stderr__)

        self._stdout_redirector.text_written.connect(
            self._on_stdout, Qt.QueuedConnection
        )
        self._stderr_redirector.text_written.connect(
            self._on_stderr, Qt.QueuedConnection
        )

        sys.stdout = self._stdout_redirector
        sys.stderr = self._stderr_redirector

    def _on_stdout(self, text):
        """Handle redirected stdout text."""
        self.append_log(text)

    def _on_stderr(self, text):
        """Handle redirected stderr text -- shown in red/warning color."""
        from datetime import datetime

        timestamp = datetime.now().strftime("%H:%M:%S")
        c = AppleColors
        self.textEdit.append(
            f"<span style='color: {c.RED_DARK};'>[{timestamp}] {text}</span>"
        )
        self._bump_line_count()

    def append_log(self, text):
        from datetime import datetime

        timestamp = datetime.now().strftime("%H:%M:%S")
        self.textEdit.append(f"[{timestamp}] {text}")
        self._bump_line_count()

    def append_ai_log(self, text):
        from datetime import datetime

        timestamp = datetime.now().strftime("%H:%M:%S")
        c = AppleColors
        self.textEdit.append(
            f"<span style='color: {c.PURPLE_DARK};'>[{timestamp}] [AI] {text}</span>"
        )
        self._bump_line_count()

    def _bump_line_count(self):
        self._line_count += 1
        self.lineCount.setText(f"{self._line_count} lines")
        # Auto-scroll to bottom
        scrollbar = self.textEdit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        # Trim old lines if over limit
        if self._line_count > self._max_lines:
            self._trim_old_lines()

    def _trim_old_lines(self):
        """Remove oldest lines to keep memory bounded."""
        doc = self.textEdit.document()
        while doc.blockCount() > self._max_lines:
            cursor = self.textEdit.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            cursor.select(cursor.SelectionType.BlockUnderCursor)
            cursor.removeSelectedText()
            cursor.deleteChar()  # Remove the newline
        self._line_count = doc.blockCount()

    def clear_log(self):
        self.textEdit.clear()
        self._line_count = 0
        self.lineCount.setText("0 lines")
