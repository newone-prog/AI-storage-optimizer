import os
import shutil
import time
from datetime import datetime
from PySide6.QtCore import Qt, Signal, QTimer, QElapsedTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGraphicsRectItem,
    QFrame,
)
from PySide6.QtGui import QBrush, QColor, QPen

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    PrimaryButton,
    AppleButton,
    LargeTitle,
    Title1,
    Headline,
    Body,
    Caption1,
    Caption2,
    Footnote,
    AppleProgressBar,
)
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing, theme_manager
from gui.common.terminal_widget import TerminalWidget


class DashboardInterface(AppleScrollArea):
    """The main Dashboard view with Heatmap, Disk Health, and AI Prediction."""

    scanRequested = Signal()
    cleanRequested = Signal()
    semanticRequested = Signal()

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
        self.vBoxLayout.setSpacing(AppleSpacing.CARD_GAP)

        # ── Header ─────────────────────────────────────────────────────
        headerLayout = QVBoxLayout()
        headerLayout.setSpacing(4)

        # Greeting line
        hour = datetime.now().hour
        greeting = (
            "Good morning"
            if hour < 12
            else ("Good afternoon" if hour < 18 else "Good evening")
        )
        self.greetingLabel = Caption1(greeting, self.view)
        self.greetingLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY}; font-size: 13px;"
        )
        headerLayout.addWidget(self.greetingLabel)

        self.titleLabel = Title1("System Overview", self.view)
        headerLayout.addWidget(self.titleLabel)
        self.vBoxLayout.addLayout(headerLayout)

        # ── Top Row: Storage Heatmap + Disk Health ─────────────────────
        topRow = QHBoxLayout()
        topRow.setSpacing(AppleSpacing.CARD_GAP)

        # --- Storage Heatmap Card ---
        self.storageCard = GlassCard(self.view)
        storageLayout = QVBoxLayout(self.storageCard)
        storageLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        storageLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        storageHeader = QHBoxLayout()
        storageHeader.setSpacing(10)
        stIcon = icon_label(AppIcon.LAYOUT, size=20, parent=self.storageCard)
        stTitle = Headline("Storage Density Heatmap", self.storageCard)
        storageHeader.addWidget(stIcon)
        storageHeader.addWidget(stTitle)
        storageHeader.addStretch(1)
        storageLayout.addLayout(storageHeader)

        import pyqtgraph as pg

        try:
            self.graphWidget = pg.PlotWidget(self.storageCard)
            self.graphWidget.setFixedSize(220, 160)
            self.graphWidget.setBackground("transparent")
            self.graphWidget.getAxis("left").hide()
            self.graphWidget.getAxis("bottom").hide()
            self.graphWidget.setMouseEnabled(x=False, y=False)

            self.heatmap_items = []
            c = AppleColors
            demo_blocks = [
                (0, 0, 110, 160, c.HEATMAP_SYSTEM, "C: Windows & System"),
                (110, 0, 70, 80, c.HEATMAP_CACHE, "Node / Pip Caches"),
                (110, 80, 70, 45, c.HEATMAP_PYTHON, "Python Environments"),
                (110, 125, 70, 35, c.HEATMAP_TEMP, "Temp & Logs"),
                (180, 0, 40, 100, c.HEATMAP_AI, "AI Model Weights"),
                (180, 100, 40, 60, c.HEATMAP_MEDIA, "Media & Downloads"),
            ]
            # Soft gap pen for the heatmap blocks
            gap_pen = QPen(QColor(28, 28, 30, 180))
            gap_pen.setWidth(2)
            for x, y, w, h, color, label in demo_blocks:
                rect = QGraphicsRectItem(x, y, w, h)
                rect.setBrush(QBrush(QColor(*color)))
                rect.setPen(gap_pen)
                rect.setToolTip(label)
                self.graphWidget.addItem(rect)
                self.heatmap_items.append(rect)

            storageLayout.addWidget(self.graphWidget)
        except Exception:
            fallbackLabel = Body(
                "Heatmap unavailable (pyqtgraph missing).", self.storageCard
            )
            storageLayout.addWidget(fallbackLabel)

        topRow.addWidget(self.storageCard, stretch=3)

        # --- Disk Health Card ---
        self.healthCard = GlassCard(self.view)
        healthLayout = QVBoxLayout(self.healthCard)
        healthLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        healthLayout.setSpacing(AppleSpacing.ELEMENT_GAP)

        healthHeader = QHBoxLayout()
        healthHeader.setSpacing(10)
        hIcon = icon_label(AppIcon.HEART, size=20, parent=self.healthCard)
        hTitle = Headline("Disk Health", self.healthCard)
        healthHeader.addWidget(hIcon)
        healthHeader.addWidget(hTitle)
        healthHeader.addStretch(1)
        healthLayout.addLayout(healthHeader)

        # C: Drive usage
        try:
            usage = shutil.disk_usage("C:\\")
            total_gb = usage.total / (1024**3)
            used_gb = usage.used / (1024**3)
            free_gb = usage.free / (1024**3)
            pct = int((used_gb / total_gb) * 100)
        except Exception:
            total_gb, used_gb, free_gb, pct = 0, 0, 0, 0

        self.diskUsageLabel = Body(
            f"C: Drive — {used_gb:.0f} / {total_gb:.0f} GB used ({pct}%)",
            self.healthCard,
        )
        healthLayout.addWidget(self.diskUsageLabel)

        self.diskBar = AppleProgressBar(self.healthCard)
        self.diskBar.setValue(pct)
        self.diskBar.setFixedHeight(8)
        if pct > 90:
            self.diskBar.set_accent(AppleColors.RED_DARK)
        elif pct > 70:
            self.diskBar.set_accent(AppleColors.ORANGE_DARK)
        healthLayout.addWidget(self.diskBar)

        self.freeLabel = Caption1(f"Free: {free_gb:.1f} GB", self.healthCard)
        self.freeLabel.setStyleSheet(
            f"color: {AppleColors.GREEN_DARK}; font-weight: bold;"
        )
        healthLayout.addWidget(self.freeLabel)

        # Divider between disk usage and calmness section
        divider = QFrame(self.healthCard)
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet(
            f"background-color: {AppleColors.SEPARATOR_DARK}; margin: 4px 0;"
        )
        healthLayout.addWidget(divider)

        # System Calmness (Digital Twin)
        self.calmnessRow = QHBoxLayout()
        self.calmnessLabel = Caption1("System Calmness (AI Twin)", self.healthCard)
        self.calmnessValue = Headline("Steady", self.healthCard)
        self.calmnessValue.setStyleSheet(f"color: {AppleColors.GREEN_DARK};")
        self.calmnessRow.addWidget(self.calmnessLabel)
        self.calmnessRow.addStretch(1)
        self.calmnessRow.addWidget(self.calmnessValue)
        healthLayout.addLayout(self.calmnessRow)

        self.calmnessBar = AppleProgressBar(self.healthCard)
        self.calmnessBar.setValue(80)
        self.calmnessBar.setFixedHeight(4)
        healthLayout.addWidget(self.calmnessBar)

        healthLayout.addStretch(1)
        topRow.addWidget(self.healthCard, stretch=2)

        self.vBoxLayout.addLayout(topRow)

        # ── AI Top Insight Card ────────────────────────────────────────
        self.insightCard = GlassCard(self.view)
        # Outer layout holds the blue left-accent stripe + content
        insightOuterLayout = QHBoxLayout(self.insightCard)
        insightOuterLayout.setContentsMargins(0, 0, 0, 0)
        insightOuterLayout.setSpacing(0)

        # Blue accent left bar
        accentBar = QFrame(self.insightCard)
        accentBar.setFixedWidth(4)
        accentBar.setStyleSheet(
            f"background-color: {AppleColors.BLUE_DARK}; "
            f"border-radius: 2px; margin: 14px 0 14px 14px;"
        )
        insightOuterLayout.addWidget(accentBar)

        # Content
        insightContent = QWidget(self.insightCard)
        insightContent.setStyleSheet("background: transparent;")
        insightLayout = QVBoxLayout(insightContent)
        insightLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        insightOuterLayout.addWidget(insightContent, stretch=1)

        insightHeader = QHBoxLayout()
        insightHeader.setSpacing(10)
        sparkIcon = icon_label(AppIcon.SPARKLE, size=20, parent=self.insightCard)
        insightTitle = Headline("AI System Co-Pilot Insight")
        insightHeader.addWidget(sparkIcon)
        insightHeader.addWidget(insightTitle)
        insightHeader.addStretch(1)
        insightLayout.addLayout(insightHeader)

        self.primaryText = Headline("Calculating insights...", self.insightCard)
        self.primaryText.setStyleSheet(
            f"font-size: 18px; color: {AppleColors.BLUE_DARK};"
        )
        self.secondaryText = Body(
            "Run a scan to initialize AI reasoning engine.", self.insightCard
        )
        self.secondaryText.setWordWrap(True)
        insightLayout.addWidget(self.primaryText)
        insightLayout.addWidget(self.secondaryText)

        # Prediction timeline placeholder
        self.predictionLabel = Caption1("", self.insightCard)
        self.predictionLabel.setStyleSheet(
            f"color: {AppleColors.PURPLE_DARK}; font-style: italic;"
        )
        self.predictionLabel.setWordWrap(True)
        insightLayout.addWidget(self.predictionLabel)

        self.vBoxLayout.addWidget(self.insightCard)

        # ── Action Buttons ─────────────────────────────────────────────
        self.actionLayout = QHBoxLayout()
        self.actionLayout.setSpacing(AppleSpacing.ELEMENT_GAP)

        self.scanBtn = PrimaryButton("Scan Storage", parent=self.view)
        self.scanBtn.setFixedHeight(40)
        self.scanBtn.clicked.connect(self.scanRequested)

        self.semanticBtn = AppleButton("Semantic AI Scan", parent=self.view)
        self.semanticBtn.setFixedHeight(40)
        self.semanticBtn.clicked.connect(self.semanticRequested)
        self.semanticBtn.setToolTip(
            "Uses Neural Networks (CLIP/MiniLM) to find conceptual duplicates."
        )

        self.cleanBtn = AppleButton("Preview Cleanup", parent=self.view)
        self.cleanBtn.setFixedHeight(40)
        self.cleanBtn.clicked.connect(self.cleanRequested)
        self.cleanBtn.setEnabled(False)

        self.actionLayout.addWidget(self.scanBtn)
        self.actionLayout.addWidget(self.semanticBtn)
        self.actionLayout.addWidget(self.cleanBtn)
        self.actionLayout.addStretch(1)
        self.vBoxLayout.addLayout(self.actionLayout)

        # ── Status Bar Card ────────────────────────────────────────────
        self.statusCard = GlassCard(self.view)
        statusCardLayout = QVBoxLayout(self.statusCard)
        statusCardLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        statusCardLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        # Status header row
        statusHeaderRow = QHBoxLayout()
        statusHeaderRow.setSpacing(10)
        statusIcon = icon_label(AppIcon.SPEED, size=20, parent=self.statusCard)
        statusTitle = Headline("Activity Status", self.statusCard)
        statusHeaderRow.addWidget(statusIcon)
        statusHeaderRow.addWidget(statusTitle)
        statusHeaderRow.addStretch(1)
        statusCardLayout.addLayout(statusHeaderRow)

        # Status info row: current action + elapsed time
        statusInfoRow = QHBoxLayout()
        statusInfoRow.setSpacing(16)

        self.statusActionLabel = Body("Idle", self.statusCard)
        self.statusActionLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY}; font-size: 14px;"
        )
        statusInfoRow.addWidget(self.statusActionLabel, stretch=1)

        # Elapsed time
        self.statusTimeLabel = Caption1("Elapsed: 00:00", self.statusCard)
        self.statusTimeLabel.setStyleSheet(
            f"color: {AppleColors.TEAL_DARK}; font-weight: bold; font-size: 13px;"
        )
        statusInfoRow.addWidget(self.statusTimeLabel)

        # Percentage
        self.statusPercentLabel = Headline("0%", self.statusCard)
        self.statusPercentLabel.setStyleSheet(
            f"color: {AppleColors.BLUE_DARK}; font-size: 18px;"
        )
        statusInfoRow.addWidget(self.statusPercentLabel)

        statusCardLayout.addLayout(statusInfoRow)

        # Progress bar
        self.statusProgressBar = AppleProgressBar(self.statusCard)
        self.statusProgressBar.setValue(0)
        self.statusProgressBar.setFixedHeight(6)
        self.statusProgressBar.set_accent(AppleColors.BLUE_DARK)
        statusCardLayout.addLayout(QHBoxLayout())  # small spacer
        statusCardLayout.addWidget(self.statusProgressBar)

        # Status detail (sub-step info)
        self.statusDetailLabel = Caption1("", self.statusCard)
        self.statusDetailLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_TERTIARY}; font-size: 11px;"
        )
        self.statusDetailLabel.setWordWrap(True)
        statusCardLayout.addWidget(self.statusDetailLabel)

        self.vBoxLayout.addWidget(self.statusCard)

        # Timer for elapsed time tracking
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._update_elapsed_time)
        self._elapsed_seconds = 0
        self._task_running = False

        # ── Embedded Terminal Log ──────────────────────────────────────
        self.terminalWidget = TerminalWidget(self.view)
        self.terminalWidget.setMinimumHeight(180)
        self.terminalWidget.setMaximumHeight(300)
        self.vBoxLayout.addWidget(self.terminalWidget, stretch=1)

        self.setObjectName("dashboardInterface")
        self.view.setObjectName("dashboardView")
        self.setStyleSheet("#dashboardView { background-color: transparent; }")

    def update_scan_results(
        self,
        potential_freed_gb: float,
        calmness_score: float = 1.0,
        copilot_insight: str = "Scan completed.",
    ):
        # Update Heatmap
        if hasattr(self, "heatmap_items") and len(self.heatmap_items) > 3:
            h = min(160, max(10, int(potential_freed_gb * 8)))
            self.heatmap_items[3].setRect(110, 160 - h, 70, h)
            self.heatmap_items[3].setBrush(QBrush(QColor(0, 122, 255, 220)))
            self.heatmap_items[3].setToolTip(
                f"Identified Trash: {potential_freed_gb:.2f} GB"
            )

        # Update Top Insight from Co-Pilot
        self.primaryText.setText("Major Storage Culprit Identified")
        self.secondaryText.setText(copilot_insight)

        # Refresh disk health
        try:
            usage = shutil.disk_usage("C:\\")
            total_gb = usage.total / (1024**3)
            used_gb = usage.used / (1024**3)
            free_gb = usage.free / (1024**3)
            pct = int((used_gb / total_gb) * 100)
            self.diskUsageLabel.setText(
                f"C: Drive — {used_gb:.0f} / {total_gb:.0f} GB used ({pct}%)"
            )
            self.diskBar.setValue(pct)
            self.freeLabel.setText(
                f"Free: {free_gb:.1f} GB  |  Recoverable: {potential_freed_gb:.2f} GB"
            )

            # Update Calmness from Digital Twin
            score = calmness_score
            score_pct = int(score * 100)
            self.calmnessBar.setValue(score_pct)
            if score < 0.3:
                self.calmnessValue.setText("Aggressive (Busy)")
                self.calmnessValue.setStyleSheet(f"color: {AppleColors.RED_DARK};")
            elif score < 0.6:
                self.calmnessValue.setText("Active")
                self.calmnessValue.setStyleSheet(f"color: {AppleColors.ORANGE_DARK};")
            else:
                self.calmnessValue.setText("Steady")
                self.calmnessValue.setStyleSheet(f"color: {AppleColors.GREEN_DARK};")
        except Exception:
            pass

    def update_prediction(self, predicted_gb: float, days: int = 7):
        """Called by the main window after LSTM completes."""
        if predicted_gb > 0:
            self.predictionLabel.setText(
                f"LSTM Prediction: C: drive usage may reach {predicted_gb:.1f} GB in {days} days based on growth trends."
            )

    # ── Status Bar API ─────────────────────────────────────────────────

    def status_start(self, action_name: str):
        """Begin tracking a new task in the status bar."""
        self._task_running = True
        self._elapsed_seconds = 0
        self.statusActionLabel.setText(action_name)
        self.statusActionLabel.setStyleSheet(
            f"color: {AppleColors.BLUE_DARK}; font-size: 14px; font-weight: 600;"
        )
        self.statusPercentLabel.setText("0%")
        self.statusProgressBar.setValue(0)
        self.statusProgressBar.set_accent(AppleColors.BLUE_DARK)
        self.statusDetailLabel.setText("")
        self.statusTimeLabel.setText("Elapsed: 00:00")
        self._elapsed_timer.start()

    def status_update(self, current: int, total: int, detail: str = ""):
        """Update the progress bar, percentage, and detail text."""
        if total > 0:
            pct = int((current / total) * 100)
        else:
            pct = 0
        self.statusProgressBar.setValue(pct)
        self.statusPercentLabel.setText(f"{pct}%")
        if detail:
            self.statusDetailLabel.setText(f"[{current}/{total}] {detail}")
        else:
            self.statusDetailLabel.setText(f"Step {current} of {total}")

    def status_finish(self, message: str = "Done", success: bool = True):
        """Mark the current task as complete in the status bar."""
        self._task_running = False
        self._elapsed_timer.stop()

        if success:
            self.statusActionLabel.setText(message)
            self.statusActionLabel.setStyleSheet(
                f"color: {AppleColors.GREEN_DARK}; font-size: 14px; font-weight: 600;"
            )
            self.statusProgressBar.setValue(100)
            self.statusProgressBar.set_accent(AppleColors.GREEN_DARK)
            self.statusPercentLabel.setText("100%")
            self.statusPercentLabel.setStyleSheet(
                f"color: {AppleColors.GREEN_DARK}; font-size: 18px;"
            )
        else:
            self.statusActionLabel.setText(message)
            self.statusActionLabel.setStyleSheet(
                f"color: {AppleColors.RED_DARK}; font-size: 14px; font-weight: 600;"
            )
            self.statusProgressBar.set_accent(AppleColors.RED_DARK)

        # Reset percentage color after a few seconds
        QTimer.singleShot(5000, self._reset_status_style)

    def status_reset(self):
        """Reset the status bar to idle state."""
        self._task_running = False
        self._elapsed_timer.stop()
        self._elapsed_seconds = 0
        self.statusActionLabel.setText("Idle")
        self.statusActionLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY}; font-size: 14px;"
        )
        self.statusPercentLabel.setText("0%")
        self.statusPercentLabel.setStyleSheet(
            f"color: {AppleColors.BLUE_DARK}; font-size: 18px;"
        )
        self.statusProgressBar.setValue(0)
        self.statusProgressBar.set_accent(AppleColors.BLUE_DARK)
        self.statusTimeLabel.setText("Elapsed: 00:00")
        self.statusDetailLabel.setText("")

    def _update_elapsed_time(self):
        """Called every second to update the elapsed time display."""
        if self._task_running:
            self._elapsed_seconds += 1
            mins = self._elapsed_seconds // 60
            secs = self._elapsed_seconds % 60
            self.statusTimeLabel.setText(f"Elapsed: {mins:02d}:{secs:02d}")

    def _reset_status_style(self):
        """Reset percentage label back to blue accent after task completion."""
        if not self._task_running:
            self.statusPercentLabel.setStyleSheet(
                f"color: {AppleColors.BLUE_DARK}; font-size: 18px;"
            )
