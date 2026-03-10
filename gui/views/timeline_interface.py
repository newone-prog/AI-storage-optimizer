from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame
from PySide6.QtGui import QFont, QColor, QLinearGradient, QBrush
import pyqtgraph as pg
import numpy as np
import time

from gui.apple_widgets import GlassCard, Title1, Headline, Caption1
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing, AppleTypography
from core.time_machine import StorageTimeMachine


class TimelineInterface(QWidget):
    """
    Visualization tab for Storage Time Machine.
    Shows growth trends and abnormal expansion events.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.time_machine = StorageTimeMachine()
        self._init_ui()

        # Auto-refresh timer
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.update_charts)
        self.refresh_timer.start(300000)  # Every 5 mins

    def _init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
        )
        self.layout.setSpacing(AppleSpacing.SECTION_GAP)

        # Header
        header = QHBoxLayout()
        header_v = QVBoxLayout()
        header_v.setSpacing(4)
        title = Title1("Storage Time Machine")
        desc = Caption1("Track how your system storage evolved over time.")
        header_v.addWidget(title)
        header_v.addWidget(desc)
        header.addLayout(header_v)
        header.addStretch(1)
        self.layout.addLayout(header)

        # Statistics Row
        stats_row = QHBoxLayout()
        self.growth_card = self._create_stat_card(
            "7-Day Growth", "Calculating...", AppIcon.ARROW_UP
        )
        self.culprit_card = self._create_stat_card(
            "Top Culprit", "Scanning...", AppIcon.PEOPLE
        )
        stats_row.addWidget(self.growth_card)
        stats_row.addWidget(self.culprit_card)
        self.layout.addLayout(stats_row)

        # Chart Card
        self.chart_card = GlassCard()
        chart_layout = QVBoxLayout(self.chart_card)
        chart_layout.addWidget(Headline("Storage Growth Trend (C: Drive)"))

        # Pyqtgraph Plot -- Apple-refined styling
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("transparent")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.06)

        # Apple-style axis fonts
        axis_font = QFont(AppleTypography.FONT_FAMILY, 11)
        axis_color = QColor(AppleColors.DARK_TEXT_TERTIARY)
        for axis_name in ("left", "bottom"):
            ax = self.plot_widget.getAxis(axis_name)
            ax.setTickFont(axis_font)
            ax.setTextPen(pg.mkPen(color=axis_color))
            ax.setPen(pg.mkPen(color=QColor(255, 255, 255, 15), width=1))

        self.plot_widget.setLabel("left", "Used Space", units="GB")
        self.plot_widget.setLabel("bottom", "Time")

        # Main curve -- Apple blue accent with anti-aliased line
        self.curve = self.plot_widget.plot(
            pen=pg.mkPen(color=AppleColors.BLUE_DARK, width=2.5, cosmetic=True),
            symbol="o",
            symbolSize=6,
            symbolBrush=QColor(AppleColors.BLUE_DARK),
            symbolPen=pg.mkPen(color="white", width=1.5),
            antialias=True,
        )

        # Gradient fill under the curve
        self.fill_curve = pg.PlotCurveItem(antialias=True)
        self.fill_curve.setPen(pg.mkPen(None))
        gradient = QLinearGradient(0, 0, 0, 1)
        gradient.setCoordinateMode(QLinearGradient.CoordinateMode.ObjectMode)
        gradient.setColorAt(0.0, QColor(10, 132, 255, 60))
        gradient.setColorAt(1.0, QColor(10, 132, 255, 5))
        self.fill_brush = QBrush(gradient)
        self.plot_widget.addItem(self.fill_curve)

        chart_layout.addWidget(self.plot_widget)
        self.layout.addWidget(self.chart_card, stretch=1)

    def _create_stat_card(self, title, value, icon_char):
        card = GlassCard()
        layout = QHBoxLayout(card)

        icon_w = icon_label(icon_char, size=24)

        v_layout = QVBoxLayout()
        v_layout.addWidget(Caption1(title))
        val_label = Headline(value)
        v_layout.addWidget(val_label)

        layout.addWidget(icon_w)
        layout.addLayout(v_layout)
        layout.addStretch(1)

        # Store label for updates
        card.val_label = val_label
        return card

    def update_charts(self):
        """Fetches data and updates the plot/stats."""
        # Update Stats
        report = self.time_machine.get_growth_report(days=7)
        if report:
            growth = report["growth_gb"]
            color = AppleColors.ORANGE_DARK if growth > 5 else AppleColors.GREEN_DARK
            self.growth_card.val_label.setText(f"{growth:.2f} GB")
            self.growth_card.val_label.setStyleSheet(f"color: {color};")

        culprits = self.time_machine.find_culprits()
        if culprits:
            top_app, top_size = culprits[0]
            self.culprit_card.val_label.setText(
                f"{top_app} (+{top_size / (1024**2):.1f}MB)"
            )

        # Update Plot
        data = self.time_machine.get_timeline_data(limit=20)
        if data:
            timestamps = [d[0] for d in data]
            usage = [d[1] for d in data]

            # Normalize timestamps to relative hours/minutes for X axis
            if timestamps:
                start_ts = timestamps[0]
                rel_time = [
                    (ts - start_ts) / 3600 for ts in timestamps
                ]  # Hours since start
                self.curve.setData(rel_time, usage)
                # Update gradient fill area
                self.fill_curve.setData(rel_time, usage)
                self.fill_curve.setFillLevel(min(usage) if usage else 0)
                self.fill_curve.setBrush(self.fill_brush)
                self.plot_widget.setLabel(
                    "bottom",
                    f"Time (Hours since {time.strftime('%H:%M', time.localtime(start_ts))})",
                )

        self.setObjectName("timelineInterface")
