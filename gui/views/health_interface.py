from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    PrimaryButton,
    AppleIndeterminateBar,
    Title1,
    Headline,
    Body,
    AppleToast,
)
from gui.apple_icons import AppIcon, icon_qicon
from gui.apple_theme import AppleSpacing


class HealthInterface(AppleScrollArea):
    """View for System Health Checks (SFC & DISM)."""

    runHealthCheck = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = QWidget(self)
        self.vBoxLayout = QVBoxLayout(self.view)

        self.setWidget(self.view)

        self.vBoxLayout.setContentsMargins(
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
        )
        self.vBoxLayout.setSpacing(AppleSpacing.SECTION_GAP)

        self.titleLabel = Title1("System Health Check", self.view)
        self.vBoxLayout.addWidget(self.titleLabel)

        # Details Card
        self.infoCard = GlassCard(self.view)
        self.infoLayout = QVBoxLayout(self.infoCard)
        self.infoLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
        )

        self.infoHeader = Headline("SFC & DISM Integration", self.view)
        self.infoDesc = Body(
            "Scans integrity of all protected system files and replaces incorrect versions with correct Microsoft versions.\n"
            "DISM services the Windows image.\n\n"
            "Note: Requires Administrator privileges. May take up to 30 minutes.",
            self.view,
        )
        self.infoDesc.setWordWrap(True)

        self.infoLayout.addWidget(self.infoHeader)
        self.infoLayout.addWidget(self.infoDesc)
        self.vBoxLayout.addWidget(self.infoCard)

        # Progress indicator (Hidden by default)
        self.progressBar = AppleIndeterminateBar(self.view)
        self.progressBar.hide()
        self.vBoxLayout.addWidget(self.progressBar)

        # Actions
        self.actionLayout = QHBoxLayout()
        self.healthBtn = PrimaryButton(
            "Start Health Check", icon=icon_qicon(AppIcon.HEART, 18), parent=self.view
        )
        self.healthBtn.clicked.connect(self._on_start)
        self.actionLayout.addWidget(self.healthBtn)
        self.actionLayout.addStretch(1)

        self.vBoxLayout.addLayout(self.actionLayout)
        self.vBoxLayout.addStretch(1)

        self.setObjectName("healthInterface")
        self.view.setObjectName("healthView")
        self.setStyleSheet("#healthView { background-color: transparent; }")

    def _on_start(self):
        self.healthBtn.setEnabled(False)
        self.progressBar.show()
        self.progressBar.start()

        AppleToast.warning(
            "Health Check Started",
            "Running SFC and DISM processes. Please wait...",
            parent=self.window() if self.window() else self,
        )

        self.runHealthCheck.emit()

    def reset_ui(self):
        self.healthBtn.setEnabled(True)
        self.progressBar.stop()
        self.progressBar.hide()
