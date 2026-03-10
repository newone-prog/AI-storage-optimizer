from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QComboBox

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    PrimaryButton,
    Title1,
    Headline,
    Body,
    AppleToast,
)
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing


class RelocationCard(GlassCard):
    """Card for an item that can be relocated to another drive."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.module_name = title
        self.setFixedHeight(120)

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )

        # Icon
        self.icon_widget = icon_label(AppIcon.FOLDER_ADD, size=28, parent=self)
        self.layout.addWidget(self.icon_widget)

        # Details
        self.text_layout = QVBoxLayout()
        self.text_layout.setSpacing(AppleSpacing.MICRO_GAP)
        self.title_label = Headline(title, self)
        self.size_label = Body("Size: Pending Scan", self)
        self.size_label.setStyleSheet(f"color: {AppleColors.ORANGE_DARK};")

        self.text_layout.addWidget(self.title_label)
        self.text_layout.addWidget(self.size_label)
        self.layout.addLayout(self.text_layout)
        self.layout.addStretch(1)

        # Drive Selection
        self.drive_select = QComboBox(self)
        self.drive_select.addItems(["D:\\", "E:\\", "F:\\", "G:\\"])
        self.drive_select.setFixedWidth(80)
        self.layout.addWidget(Body("Target:", self))
        self.layout.addWidget(self.drive_select)

        # Action
        self.relocateBtn = PrimaryButton("Relocate", parent=self)
        self.relocateBtn.setEnabled(False)
        self.layout.addWidget(self.relocateBtn)

    def update_size(
        self, size_mb: float, exists: bool, is_active_relocation: bool = False
    ):
        if is_active_relocation:
            self.size_label.setText("Status: Relocated (Junction Active)")
            self.size_label.setStyleSheet(f"color: {AppleColors.GREEN_DARK};")
            self.relocateBtn.setText("Undo")
            self.relocateBtn.setEnabled(True)
            self.drive_select.setEnabled(False)
        elif not exists:
            self.size_label.setText("Not Detected")
            self.size_label.setStyleSheet(f"color: {AppleColors.DARK_TEXT_TERTIARY};")
            self.relocateBtn.setText("Relocate")
            self.relocateBtn.setEnabled(False)
            self.drive_select.setEnabled(True)
        else:
            self.size_label.setText(f"Size: {size_mb:.2f} MB")
            self.size_label.setStyleSheet(f"color: {AppleColors.ORANGE_DARK};")
            self.relocateBtn.setText("Relocate")
            self.relocateBtn.setEnabled(True)
            self.drive_select.setEnabled(True)


class RelocationInterface(AppleScrollArea):
    """View managing the advanced relocation."""

    executeRelocation = Signal(str, str)  # module name, target drive
    executeRollback = Signal(str)  # module name

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = QWidget(self)
        self.vBoxLayout = QVBoxLayout(self.view)

        self.setWidget(self.view)
        self.setObjectName("relocationInterface")
        self.view.setObjectName("relocationView")
        self.setStyleSheet("#relocationView { background-color: transparent; }")

        self.vBoxLayout.setContentsMargins(
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN,
        )
        self.vBoxLayout.setSpacing(AppleSpacing.SECTION_GAP)

        self.titleLabel = Title1("Advanced Storage Relocation", self.view)
        self.vBoxLayout.addWidget(self.titleLabel)

        desc = Body(
            "Safely move heavy development caches off your C: drive via NTFS junctions. "
            "Select a destination drive and click Relocate.",
            self.view,
        )
        desc.setWordWrap(True)
        self.vBoxLayout.addWidget(desc)

        self.cards = {
            "HuggingFace Cache": RelocationCard("HuggingFace Cache", self.view),
            "PyTorch Cache": RelocationCard("PyTorch Cache", self.view),
            "NPM Cache": RelocationCard("NPM Cache", self.view),
            "Pip Cache": RelocationCard("Pip Cache", self.view),
            "Visual Studio Cache": RelocationCard("Visual Studio Cache", self.view),
        }

        for name, card in self.cards.items():
            card.relocateBtn.clicked.connect(
                lambda checked, n=name, c=card: self._on_action_clicked(n, c)
            )
            self.vBoxLayout.addWidget(card)

        self.vBoxLayout.addStretch(1)

    def sync_results(self, results: dict, active_relocations: dict):
        for name, card in self.cards.items():
            is_active = name in active_relocations
            if name in results:
                data = results[name]
                card.update_size(
                    data.get("size", 0) / (1024**2),
                    data.get("exists", False),
                    is_active,
                )
            elif is_active:
                card.update_size(0, True, True)

    def _on_action_clicked(self, module_name, card):
        if card.relocateBtn.text() == "Undo":
            AppleToast.info(
                "Rollback Triggered",
                f"Restoring {module_name} back to C: Drive. Please wait...",
                parent=self.window() if self.window() else self,
            )
            self.executeRollback.emit(module_name)
        else:
            target = card.drive_select.currentText()
            AppleToast.warning(
                "Relocation Triggered",
                f"Moving {module_name} to {target}. This may take a while.",
                parent=self.window() if self.window() else self,
            )
            self.executeRelocation.emit(module_name, target)
