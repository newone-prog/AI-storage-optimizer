from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    Title1,
    Headline,
    Body,
    Caption1,
)
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing


PROFILE_DESCRIPTION = (
    "Universal profile — combines Gaming, Developer, Student, Creator, and Artist "
    "intelligence into a single comprehensive analysis. All cache targets, file patterns, "
    "and optimization advice are applied automatically."
)


class AdvisorInterface(AppleScrollArea):
    """View displaying intelligent heuristic advice with persona-based optimization profiles."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = QWidget(self)
        self.vBoxLayout = QVBoxLayout(self.view)

        self.setWidget(self.view)
        self.setObjectName("advisorInterface")
        self.view.setObjectName("advisorView")
        self.setStyleSheet("#advisorView { background-color: transparent; }")

        self.vBoxLayout.setContentsMargins(
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
        )
        self.vBoxLayout.setSpacing(AppleSpacing.CARD_GAP)

        # ── Title Row ──────────────────────────────────────────────────
        self.titleLabel = Title1("AI Storage Advisor", self.view)
        self.vBoxLayout.addWidget(self.titleLabel)

        # ── Optimization Profile Info Card ────────────────────────────
        self.profileCard = GlassCard(self.view)
        profileCardLayout = QVBoxLayout(self.profileCard)
        profileCardLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        profileCardLayout.setSpacing(AppleSpacing.ELEMENT_GAP)

        profileHeader = QHBoxLayout()
        profileIcon = icon_label(AppIcon.PEOPLE, size=20, parent=self.profileCard)
        profileTitle = Headline("Universal Optimization Profile", self.profileCard)
        profileHeader.addWidget(profileIcon)
        profileHeader.addWidget(profileTitle)
        profileHeader.addStretch(1)

        # Show all persona icons in a row
        for ic_char in [
            AppIcon.GLOBE,
            AppIcon.GAME,
            AppIcon.CODE,
            AppIcon.EDUCATION,
            AppIcon.VIDEO,
            AppIcon.PALETTE,
        ]:
            ic = icon_label(ic_char, size=18, parent=self.profileCard)
            profileHeader.addWidget(ic)

        self.profileDescLabel = Caption1(PROFILE_DESCRIPTION, self.profileCard)
        self.profileDescLabel.setWordWrap(True)
        self.profileDescLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY}; font-style: italic;"
        )

        profileCardLayout.addLayout(profileHeader)
        profileCardLayout.addWidget(self.profileDescLabel)

        self.vBoxLayout.addWidget(self.profileCard)

        # ── Recommendations container ──────────────────────────────────
        self.recommendationsLayout = QVBoxLayout()
        self.recommendationsLayout.setSpacing(AppleSpacing.ELEMENT_GAP)
        self.vBoxLayout.addLayout(self.recommendationsLayout)

        # Placeholder card
        self._add_placeholder()

        self.vBoxLayout.addStretch(1)

    def _add_placeholder(self):
        self.placeholderCard = GlassCard(self.view)
        phLayout = QVBoxLayout(self.placeholderCard)
        phLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING_LARGE,
        )

        phHeader = QHBoxLayout()
        phIcon = icon_label(AppIcon.INFO, size=24, parent=self.placeholderCard)
        phTitle = Headline("Awaiting Telemetry", self.placeholderCard)

        phHeader.addWidget(phIcon)
        phHeader.addWidget(phTitle)
        phHeader.addStretch(1)

        phDesc = Body(
            "The AI Engine requires fresh telemetry. Please navigate to the Dashboard and run a Storage Scan first.",
            self.placeholderCard,
        )
        phDesc.setWordWrap(True)

        phLayout.addLayout(phHeader)
        phLayout.addWidget(phDesc)

        self.recommendationsLayout.addWidget(self.placeholderCard)

    def get_active_profile(self) -> str:
        """Returns the universal profile key (always 'universal')."""
        return "universal"

    def display_advice(self, recommendations: list):
        # Clear previous layout
        while self.recommendationsLayout.count():
            item = self.recommendationsLayout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not recommendations:
            self._add_placeholder()
            return

        for rec in recommendations:
            card = GlassCard(self.view)
            cardLayout = QVBoxLayout(card)
            cardLayout.setContentsMargins(
                AppleSpacing.INNER_PADDING_LARGE,
                AppleSpacing.INNER_PADDING,
                AppleSpacing.INNER_PADDING_LARGE,
                AppleSpacing.INNER_PADDING,
            )
            cardLayout.setSpacing(AppleSpacing.TIGHT_GAP)

            header = QHBoxLayout()

            # Choose icon based on type
            risk = rec.get("risk", "Low")
            rec_type = rec.get("type", "")
            if "Critical" in rec_type or risk == "High":
                icon_char = AppIcon.CANCEL
            elif "Anomaly" in rec_type:
                icon_char = AppIcon.WARNING
            elif "Predictive" in rec_type:
                icon_char = AppIcon.HISTORY
            elif "Security" in rec_type:
                icon_char = AppIcon.CERTIFICATE
            elif "Mode" in rec_type or "Insight" in rec_type:
                icon_char = AppIcon.PEOPLE
            else:
                icon_char = AppIcon.ROBOT

            iconWidget = icon_label(icon_char, size=24, parent=card)

            title = Headline(f"{rec_type} (Risk: {risk})", card)
            if risk == "Medium":
                title.setStyleSheet(f"color: {AppleColors.ORANGE_DARK};")
            elif risk == "High":
                title.setStyleSheet(f"color: {AppleColors.RED_DARK};")
            elif risk == "Low":
                title.setStyleSheet(f"color: {AppleColors.GREEN_DARK};")

            header.addWidget(iconWidget)
            header.addWidget(title)

            # Confidence Label
            confidence = rec.get("confidence", 50.0)
            conf_color = (
                AppleColors.PURPLE_DARK
                if confidence >= 80
                else AppleColors.DARK_TEXT_SECONDARY
            )
            conf_label = Caption1(f"Confidence: {confidence:.0f}%", card)
            conf_label.setStyleSheet(f"color: {conf_color}; font-weight: bold;")
            header.addStretch(1)
            header.addWidget(conf_label)

            desc = Body(rec["message"], card)
            desc.setWordWrap(True)

            cardLayout.addLayout(header)
            cardLayout.addWidget(desc)

            self.recommendationsLayout.addWidget(card)
