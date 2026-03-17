from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
)

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    PrimaryButton,
    AppleButton,
    AppleToggle,
    AppleProgressBar,
    LargeTitle,
    Title1,
    Title2,
    Headline,
    Body,
    Caption1,
    Footnote,
)
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing


# ════════════════════════════════════════════════════════════════════════
#  Risk-level colors
# ════════════════════════════════════════════════════════════════════════

RISK_COLORS = {
    "safe": "#30D158",  # Green
    "low": "#FFD60A",  # Yellow
    "medium": "#FF9F0A",  # Orange
    "high": "#FF453A",  # Red
}

RISK_LABELS = {
    "safe": "Safe",
    "low": "Low Risk",
    "medium": "Medium Risk",
    "high": "High Risk",
}


# ════════════════════════════════════════════════════════════════════════
#  Category icon & color mapping
# ════════════════════════════════════════════════════════════════════════

CATEGORY_META = {
    "Temporary Files": {
        "icon": AppIcon.DELETE,
        "color": AppleColors.BLUE_DARK,
        "desc": "System and user temp files, crash dumps",
    },
    "Windows System Cache": {
        "icon": AppIcon.STORAGE,
        "color": "#FF6B35",
        "desc": "Update cache, delivery optimization, patch cache",
    },
    "Browser Caches": {
        "icon": AppIcon.GLOBE,
        "color": "#4ECDC4",
        "desc": "Chrome, Edge, Firefox, Opera, Brave caches",
    },
    "Developer Caches": {
        "icon": AppIcon.CODE,
        "color": "#9B59B6",
        "desc": "NPM, Pip, NuGet, Shader caches, VS Code caches",
    },
    "Application Caches": {
        "icon": AppIcon.FOLDER,
        "color": "#E74C3C",
        "desc": "Teams, Discord, Spotify, Slack, Steam caches",
    },
    "Logs & Reports": {
        "icon": AppIcon.DOCUMENT,
        "color": "#F39C12",
        "desc": "Error reports, system logs, defender logs",
    },
    "Old Software Leftovers": {
        "icon": AppIcon.WARNING,
        "color": "#E67E22",
        "desc": "Residual data from uninstalled programs",
    },
    "Gaming Caches": {
        "icon": AppIcon.GAME,
        "color": "#8E44AD",
        "desc": "Steam, Epic, GOG, Riot, Battle.net caches & logs",
    },
    "Communication App Caches": {
        "icon": AppIcon.CHAT,
        "color": "#2980B9",
        "desc": "Skype, Telegram, WhatsApp, Zoom, Viber caches",
    },
    "Media & Productivity Caches": {
        "icon": AppIcon.VIDEO,
        "color": "#D35400",
        "desc": "VLC, OBS, Figma, Notion caches & temp data",
    },
    "Runtime Caches": {
        "icon": AppIcon.TERMINAL,
        "color": "#16A085",
        "desc": ".NET, Java, Python, Jupyter bytecode & runtime caches",
    },
    "Miscellaneous": {
        "icon": AppIcon.BRUSH,
        "color": "#1ABC9C",
        "desc": "Windows.old, INet cache, misc",
    },
    "Other": {
        "icon": AppIcon.INFO,
        "color": "#95A5A6",
        "desc": "Other cleanable items",
    },
}


# ════════════════════════════════════════════════════════════════════════
#  Compact Module Card
# ════════════════════════════════════════════════════════════════════════


class ModuleCard(GlassCard):
    """A glass-styled module card for a single cleanup target."""

    toggled = Signal(bool, str)

    def __init__(
        self,
        title: str,
        description: str,
        icon_char: str,
        risk: str = "safe",
        parent=None,
    ):
        super().__init__(parent)
        self.module_name = title
        self._is_selected = True  # Explicit selection state (source of truth)
        self._risk = risk
        self.setFixedHeight(140)

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )

        # Icon
        self.icon_widget = icon_label(icon_char, size=28, parent=self)
        self.layout.addWidget(self.icon_widget)

        # Text details
        self.text_layout = QVBoxLayout()
        self.text_layout.setSpacing(AppleSpacing.MICRO_GAP)
        self.title_label = Headline(title, self)
        self.desc_label = Body(description, self)
        self.desc_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        # Size and risk on the same row
        self.info_layout = QHBoxLayout()
        self.info_layout.setSpacing(12)
        self.size_label = Body("Size: Pending Scan", self)
        self.size_label.setStyleSheet(f"color: {AppleColors.BLUE_DARK};")
        self.risk_label = Caption1("", self)
        self._update_risk_label()

        self.info_layout.addWidget(self.size_label)
        self.info_layout.addWidget(self.risk_label)
        self.info_layout.addStretch(1)

        # Skipped indicator
        self.skip_label = Caption1("", self)
        self.skip_label.setStyleSheet("color: #FF9F0A;")
        self.skip_label.hide()

        self.text_layout.addWidget(self.title_label)
        self.text_layout.addWidget(self.desc_label)
        self.text_layout.addLayout(self.info_layout)
        self.text_layout.addWidget(self.skip_label)
        self.text_layout.addStretch(1)

        self.layout.addLayout(self.text_layout)
        self.layout.addStretch(1)

        # Toggle Switch
        self.toggle = AppleToggle("Enabled", self)
        self.toggle.setChecked(True)
        self.toggle.checkedChanged.connect(self._on_toggled)
        self.layout.addWidget(
            self.toggle, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

    def _update_risk_label(self):
        color = RISK_COLORS.get(self._risk, "#95A5A6")
        label = RISK_LABELS.get(self._risk, "Unknown")
        self.risk_label.setText(label)
        self.risk_label.setStyleSheet(
            f"color: {color}; font-weight: 600; "
            f"background: {color}22; border-radius: 4px; "
            f"padding: 1px 6px;"
        )

    def _on_toggled(self, state: bool):
        self._is_selected = state
        self.toggle.setText("Enabled" if state else "Disabled")
        # Visually dim the card when disabled
        self.setGraphicsEffect(None)
        if not state:
            self.setStyleSheet(self.styleSheet() + " QLabel { opacity: 0.5; }")
            self.title_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        else:
            self.title_label.setStyleSheet("")
        self.toggled.emit(state, self.module_name)

    def is_selected(self) -> bool:
        """Reliable selection state — use this instead of toggle.isChecked()."""
        return self._is_selected

    def set_selected(self, selected: bool):
        """Programmatically set selection state without emitting toggled."""
        self._is_selected = selected
        # Block signals to prevent feedback loops during batch operations
        self.toggle.blockSignals(True)
        self.toggle.setChecked(selected)
        self.toggle.blockSignals(False)
        self.toggle.setText("Enabled" if selected else "Disabled")
        # Update visual dimming
        if not selected:
            self.title_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        else:
            self.title_label.setStyleSheet("")

    def update_size(self, size_mb: float, exists: bool, skipped_reason: str = ""):
        """Update size display. Does NOT change toggle state."""
        if not exists:
            self.size_label.setText("Not found")
            self.size_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
            self._is_selected = False
            self.toggle.blockSignals(True)
            self.toggle.setChecked(False)
            self.toggle.blockSignals(False)
            self.toggle.setEnabled(False)
            self.toggle.setText("N/A")
        elif skipped_reason:
            self.size_label.setText("Skipped")
            self.size_label.setStyleSheet("color: #FF9F0A;")
            self.skip_label.setText(f"Reason: {skipped_reason}")
            self.skip_label.show()
            self._is_selected = False
            self.toggle.blockSignals(True)
            self.toggle.setChecked(False)
            self.toggle.blockSignals(False)
            self.toggle.setEnabled(False)
            self.toggle.setText("Skipped")
        elif size_mb < 0.01:
            self.size_label.setText("Empty (0 MB)")
            self.size_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
            self._is_selected = False
            self.toggle.blockSignals(True)
            self.toggle.setChecked(False)
            self.toggle.blockSignals(False)
            self.toggle.setText("Empty")
        elif size_mb >= 1024:
            self.size_label.setText(f"Size: {size_mb / 1024:.2f} GB")
            self.size_label.setStyleSheet("color: #E74C3C;")
        else:
            self.size_label.setText(f"Size: {size_mb:.2f} MB")
            self.size_label.setStyleSheet(f"color: {AppleColors.BLUE_DARK};")


# ════════════════════════════════════════════════════════════════════════
#  Category Header Card
# ════════════════════════════════════════════════════════════════════════


class CategoryHeader(GlassCard):
    """Category header with total size and select-all toggle."""

    selectAll = Signal(bool, str)  # (state, category_name)

    def __init__(self, category: str, parent=None):
        super().__init__(parent)
        self.category = category
        self.setFixedHeight(60)

        meta = CATEGORY_META.get(category, CATEGORY_META["Other"])

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)

        # Icon
        ic = icon_label(meta["icon"], size=22, color=meta["color"], parent=self)
        lay.addWidget(ic)

        # Title
        title = Title2(category, self)
        lay.addWidget(title)

        # Description
        desc = Caption1(meta["desc"], self)
        desc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        lay.addWidget(desc)

        lay.addStretch(1)

        # Total size label (updated after scan)
        self.size_label = Headline("", self)
        self.size_label.setStyleSheet(f"color: {meta['color']};")
        lay.addWidget(self.size_label)

        # Select all toggle
        self.toggle = AppleToggle("All", self)
        self.toggle.setChecked(True)
        self.toggle.checkedChanged.connect(
            lambda s: self.selectAll.emit(s, self.category)
        )
        lay.addWidget(
            self.toggle, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

    def update_total(self, total_bytes: int):
        if total_bytes >= 1024**3:
            self.size_label.setText(f"{total_bytes / (1024**3):.2f} GB")
        elif total_bytes >= 1024**2:
            self.size_label.setText(f"{total_bytes / (1024**2):.1f} MB")
        elif total_bytes > 0:
            self.size_label.setText(f"{total_bytes / 1024:.0f} KB")
        else:
            self.size_label.setText("0 MB")


# ════════════════════════════════════════════════════════════════════════
#  Summary Stats Bar
# ════════════════════════════════════════════════════════════════════════


class SummaryBar(GlassCard):
    """Top summary bar showing total potential savings."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(100)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)

        # Left: title & description
        left = QVBoxLayout()
        left.setSpacing(4)
        self.main_label = LargeTitle("Scan to find cleanable data", self)
        self.sub_label = Body(
            "Run a scan to discover cache, temp files, and leftovers",
            self,
        )
        self.sub_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        left.addWidget(self.main_label)
        left.addWidget(self.sub_label)
        lay.addLayout(left)
        lay.addStretch(1)

        # Right: big number
        self.total_label = LargeTitle("-- GB", self)
        self.total_label.setStyleSheet(
            f"color: {AppleColors.BLUE_DARK}; font-size: 32px;"
        )
        lay.addWidget(
            self.total_label,
            0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )

    def update_summary(
        self, total_bytes: int, target_count: int, selected_bytes: int = 0
    ):
        gb = total_bytes / (1024**3)
        self.total_label.setText(f"{gb:.2f} GB")
        if gb >= 5.0:
            self.total_label.setStyleSheet("color: #E74C3C; font-size: 32px;")
            self.main_label.setText(f"{target_count} cleanable targets found")
            self.sub_label.setText(f"Over {gb:.1f} GB of recoverable space detected!")
        elif gb >= 1.0:
            self.total_label.setStyleSheet(f"color: #F39C12; font-size: 32px;")
            self.main_label.setText(f"{target_count} cleanable targets found")
            self.sub_label.setText(f"{gb:.2f} GB of recoverable space detected")
        else:
            self.total_label.setStyleSheet(
                f"color: {AppleColors.BLUE_DARK}; font-size: 32px;"
            )
            self.main_label.setText(f"{target_count} cleanable targets found")
            self.sub_label.setText(
                f"{total_bytes / (1024**2):.0f} MB of recoverable space detected"
            )


# ════════════════════════════════════════════════════════════════════════
#  Main Cleanup Interface
# ════════════════════════════════════════════════════════════════════════


class CleanupInterface(AppleScrollArea):
    """View managing the cleanup modules grid, organized by category."""

    executeClean = Signal(dict)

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

        # ── Page Title ───────────────────────────────────────────
        self.titleLabel = Title1("Cleanup Modules", self.view)
        self.vBoxLayout.addWidget(self.titleLabel)

        # ── Summary Bar ──────────────────────────────────────────
        self.summaryBar = SummaryBar(self.view)
        self.vBoxLayout.addWidget(self.summaryBar)

        # ── Category sections (populated after scan) ─────────────
        self.category_container = QVBoxLayout()
        self.category_container.setSpacing(8)
        self.vBoxLayout.addLayout(self.category_container)

        # Internal bookkeeping
        self.cards = {}  # name -> ModuleCard
        self.category_headers = {}  # category -> CategoryHeader
        self.category_cards = {}  # category -> [card names]
        self._current_scan_dict = {}
        self._categories_built = False

        # Persistent toggle state across rebuilds.
        # Key = target name, Value = bool (user's last toggle choice).
        # This survives re-scans and post-clean rebuilds.
        self._user_selections = {}

        # ── Action area ──────────────────────────────────────────
        self.actionLayout = QHBoxLayout()

        self.selectAllBtn = AppleButton("Select All", parent=self.view)
        self.selectAllBtn.clicked.connect(self._select_all)
        self.deselectAllBtn = AppleButton("Deselect All", parent=self.view)
        self.deselectAllBtn.clicked.connect(self._deselect_all)

        self.cleanBtn = PrimaryButton("Clean Selected", parent=self.view)
        self.cleanBtn.clicked.connect(self._request_clean)

        self.actionLayout.addWidget(self.selectAllBtn)
        self.actionLayout.addWidget(self.deselectAllBtn)
        self.actionLayout.addStretch(1)
        self.actionLayout.addWidget(self.cleanBtn)
        self.vBoxLayout.addLayout(self.actionLayout)
        self.vBoxLayout.addStretch(1)

        self.setObjectName("cleanupInterface")
        self.view.setObjectName("cleanupView")
        self.setStyleSheet("#cleanupView { background-color: transparent; }")

    # ── Build / rebuild category sections from scan results ──────

    def _build_category_sections(self, scan_results: dict):
        """Create category headers and cards from scan results."""
        # Clear existing widgets
        self._clear_categories()

        # Group by category
        grouped = {}
        for name, data in scan_results.items():
            cat = data.get("category", "Other")
            if cat not in grouped:
                grouped[cat] = {}
            grouped[cat][name] = data

        # Sort categories by total size descending
        cat_order = sorted(
            grouped.keys(),
            key=lambda c: sum(d.get("size", 0) for d in grouped[c].values()),
            reverse=True,
        )

        for cat in cat_order:
            items = grouped[cat]
            # Filter to only items that exist and have size > 0
            active_items = {
                k: v
                for k, v in items.items()
                if v.get("exists") and v.get("size", 0) > 0
            }
            if not active_items:
                continue

            # Category header
            header = CategoryHeader(cat, self.view)
            total_bytes = sum(v.get("size", 0) for v in active_items.values())
            header.update_total(total_bytes)
            header.selectAll.connect(self._on_category_toggle)
            self.category_headers[cat] = header
            self.category_container.addWidget(header)

            # Grid of cards
            grid = QGridLayout()
            grid.setSpacing(AppleSpacing.CARD_GAP)
            self.category_cards[cat] = []

            # Sort items by size descending
            sorted_items = sorted(
                active_items.items(),
                key=lambda x: x[1].get("size", 0),
                reverse=True,
            )

            row, col = 0, 0
            for name, data in sorted_items:
                meta = CATEGORY_META.get(cat, CATEGORY_META["Other"])
                risk = data.get("risk", "safe")
                card = ModuleCard(
                    name,
                    _short_path(data.get("path", "")),
                    meta["icon"],
                    risk=risk,
                    parent=self.view,
                )
                size_mb = data.get("size", 0) / (1024**2)
                skipped = data.get("skipped_reason", "")
                card.update_size(
                    size_mb, data.get("exists", False), skipped_reason=skipped
                )

                # Restore user's previous toggle choice if we have one.
                # If the card has data and user previously disabled it,
                # keep it disabled.
                if name in self._user_selections:
                    saved = self._user_selections[name]
                    # Only restore if the card is actually toggleable
                    if card.toggle.isEnabled() and size_mb >= 0.01:
                        card.set_selected(saved)

                # Connect toggle to persist user choice
                card.toggled.connect(self._on_card_toggled)

                self.cards[name] = card
                self.category_cards[cat].append(name)
                grid.addWidget(card, row, col)
                col += 1
                if col > 1:
                    col = 0
                    row += 1

            self.category_container.addLayout(grid)

        self._categories_built = True

    def _clear_categories(self):
        """Remove all dynamically built category widgets."""
        self.cards.clear()
        self.category_headers.clear()
        self.category_cards.clear()

        # Remove widgets/layouts from category_container
        while self.category_container.count():
            item = self.category_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                _clear_layout(item.layout())

    # ── Public API ───────────────────────────────────────────────

    def sync_scan_results(self, scan_results: dict):
        """Receive scan results and rebuild the UI.

        Preserves user toggle selections across rebuilds using the
        persistent _user_selections dict (survives re-scans).
        """
        # Save current card selections into persistent store
        for name, card in self.cards.items():
            if card.toggle.isEnabled():
                self._user_selections[name] = card.is_selected()

        self._current_scan_dict = scan_results
        self._build_category_sections(scan_results)

        # Update summary
        total_bytes = sum(
            d.get("size", 0) for d in scan_results.values() if d.get("exists")
        )
        target_count = sum(
            1 for d in scan_results.values() if d.get("exists") and d.get("size", 0) > 0
        )
        self.summaryBar.update_summary(total_bytes, target_count)

    # ── Slots ────────────────────────────────────────────────────

    def _on_card_toggled(self, state: bool, name: str):
        """Persist user's toggle choice whenever they interact."""
        self._user_selections[name] = state

    def _on_category_toggle(self, state: bool, category: str):
        """Toggle all cards in a category."""
        for name in self.category_cards.get(category, []):
            card = self.cards.get(name)
            if card and card.toggle.isEnabled():
                card.set_selected(state)
                self._user_selections[name] = state

    def _select_all(self):
        for card in self.cards.values():
            if card.toggle.isEnabled():
                card.set_selected(True)
                self._user_selections[card.module_name] = True
        for header in self.category_headers.values():
            header.toggle.blockSignals(True)
            header.toggle.setChecked(True)
            header.toggle.blockSignals(False)

    def _deselect_all(self):
        for card in self.cards.values():
            if card.toggle.isEnabled():
                card.set_selected(False)
                self._user_selections[card.module_name] = False
        for header in self.category_headers.values():
            header.toggle.blockSignals(True)
            header.toggle.setChecked(False)
            header.toggle.blockSignals(False)

    def _request_clean(self):
        """Emit only the targets the user has explicitly selected."""
        active_targets = {}
        for name, card in self.cards.items():
            if card.is_selected() and name in self._current_scan_dict:
                active_targets[name] = self._current_scan_dict[name]

        if not active_targets:
            return  # Nothing selected — don't emit

        # Log what we're about to clean for transparency
        count = len(active_targets)
        total_mb = sum(d.get("size", 0) for d in active_targets.values()) / (1024**2)
        # Emit the dict — fluent_app.py passes this to CleanWorker
        self.executeClean.emit(active_targets)


# ════════════════════════════════════════════════════════════════════════
#  Helpers
# ════════════════════════════════════════════════════════════════════════


def _short_path(path: str, max_len: int = 55) -> str:
    """Shorten a path for display in the card description."""
    if not path:
        return ""
    if len(path) <= max_len:
        return path
    parts = path.replace("\\", "/").split("/")
    if len(parts) <= 3:
        return path
    return parts[0] + "/.../" + "/".join(parts[-2:])


def _clear_layout(layout):
    """Recursively clear a QLayout."""
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear_layout(item.layout())
