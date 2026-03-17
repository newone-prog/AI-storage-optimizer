from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
    QSlider,
    QLineEdit,
)

from gui.apple_widgets import (
    AppleScrollArea,
    GlassCard,
    AppleToggle,
    AppleToast,
    AppleButton,
    AppleProgressBar,
    Title1,
    Title2,
    Headline,
    Body,
    Caption1,
)
from gui.apple_icons import AppIcon, icon_label
from gui.apple_theme import AppleColors, AppleSpacing, theme_manager
from core import app_settings
from core.version import APP_VERSION


class SettingsInterface(AppleScrollArea):
    """Premium Settings Panel with theme, GPU acceleration, and AI model options."""

    gpuToggled = Signal(bool)
    themeChanged = Signal(str)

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

        self.titleLabel = Title1("Settings", self.view)
        self.vBoxLayout.addWidget(self.titleLabel)

        # ── Appearance ─────────────────────────────────────────────────
        self._add_section_header("Appearance", AppIcon.BRUSH)

        self.themeCard = GlassCard(self.view)
        themeLayout = QVBoxLayout(self.themeCard)
        themeLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        themeLayout.setSpacing(AppleSpacing.ELEMENT_GAP)

        themeRow = QHBoxLayout()
        themeLabel = Headline("Theme", self.themeCard)
        themeDesc = Caption1(
            "Select the visual theme for the application.", self.themeCard
        )
        themeDesc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        self.themeCombo = QComboBox(self.themeCard)
        self.themeCombo.addItems(["Dark", "Light", "Auto (System)"])
        self.themeCombo.setCurrentIndex(0)  # Default dark
        self.themeCombo.setFixedWidth(180)
        self.themeCombo.currentIndexChanged.connect(self._on_theme_changed)

        themeRow.addWidget(themeLabel)
        themeRow.addStretch(1)
        themeRow.addWidget(self.themeCombo)

        themeLayout.addLayout(themeRow)
        themeLayout.addWidget(themeDesc)
        self.vBoxLayout.addWidget(self.themeCard)

        # Acrylic / transparency
        self.acrylicCard, self.acrylicToggle = self._make_toggle_card(
            "Acrylic Effect",
            "Enable translucent glass effects on the sidebar and cards.",
            AppIcon.TRANSPARENT,
            default=True,
        )
        self.vBoxLayout.addWidget(self.acrylicCard)

        # ── GPU Acceleration ───────────────────────────────────────────
        self._add_section_header("GPU Acceleration", AppIcon.SPEED)

        self.gpuCard, self.gpuToggle = self._make_toggle_card(
            "CUDA / GPU Acceleration",
            "Use NVIDIA CUDA or DirectML for ML inference, embedding generation, and FAISS search. Requires a compatible GPU.",
            AppIcon.SPEED,
            default=True,
        )
        self.gpuToggle.checkedChanged.connect(self._on_gpu_toggled)
        self.vBoxLayout.addWidget(self.gpuCard)

        # VRAM Limit
        self.vramCard = GlassCard(self.view)
        vramLayout = QVBoxLayout(self.vramCard)
        vramLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        vramLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        vramRow = QHBoxLayout()
        vramLabel = Headline("VRAM Budget", self.vramCard)
        self.vramValueLabel = Caption1("4 GB", self.vramCard)
        self.vramValueLabel.setStyleSheet(
            f"color: {AppleColors.PURPLE_DARK}; font-weight: bold;"
        )

        self.vramSlider = QSlider(Qt.Horizontal, self.vramCard)
        self.vramSlider.setRange(1, 12)
        self.vramSlider.setValue(4)
        self.vramSlider.setFixedWidth(200)
        self.vramSlider.valueChanged.connect(
            lambda v: self.vramValueLabel.setText(f"{v} GB")
        )

        vramRow.addWidget(vramLabel)
        vramRow.addStretch(1)
        vramRow.addWidget(self.vramValueLabel)
        vramRow.addWidget(self.vramSlider)

        vramDesc = Caption1(
            "Maximum GPU memory allocation for AI models. Lower values improve system stability.",
            self.vramCard,
        )
        vramDesc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        vramLayout.addLayout(vramRow)
        vramLayout.addWidget(vramDesc)
        self.vBoxLayout.addWidget(self.vramCard)

        # ── AI Models ──────────────────────────────────────────────────
        self._add_section_header("AI Models", AppIcon.ROBOT)

        # Embedding model selector
        self.embeddingCard = GlassCard(self.view)
        embLayout = QVBoxLayout(self.embeddingCard)
        embLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        embLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        embRow = QHBoxLayout()
        embLabel = Headline("Embedding Model", self.embeddingCard)

        self.embeddingCombo = QComboBox(self.embeddingCard)
        self.embeddingCombo.addItems(
            [
                "all-MiniLM-L6-v2 (Fast, 80MB)",
                "all-mpnet-base-v2 (Balanced, 420MB)",
                "CLIP ViT-B/32 (Images, 600MB)",
            ]
        )
        self.embeddingCombo.setFixedWidth(280)

        embRow.addWidget(embLabel)
        embRow.addStretch(1)
        embRow.addWidget(self.embeddingCombo)

        embDesc = Caption1(
            "Model used for semantic search and duplicate detection. Larger models are more accurate but slower.",
            self.embeddingCard,
        )
        embDesc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        embLayout.addLayout(embRow)
        embLayout.addWidget(embDesc)
        self.vBoxLayout.addWidget(self.embeddingCard)

        # Anomaly sensitivity
        self.anomalyCard = GlassCard(self.view)
        anomLayout = QVBoxLayout(self.anomalyCard)
        anomLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        anomLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        anomRow = QHBoxLayout()
        anomLabel = Headline("Anomaly Sensitivity", self.anomalyCard)
        self.anomalyValueLabel = Caption1("5%", self.anomalyCard)
        self.anomalyValueLabel.setStyleSheet(
            f"color: {AppleColors.ORANGE_DARK}; font-weight: bold;"
        )

        self.anomalySlider = QSlider(Qt.Horizontal, self.anomalyCard)
        self.anomalySlider.setRange(1, 20)
        self.anomalySlider.setValue(5)
        self.anomalySlider.setFixedWidth(200)
        self.anomalySlider.valueChanged.connect(
            lambda v: self.anomalyValueLabel.setText(f"{v}%")
        )

        anomRow.addWidget(anomLabel)
        anomRow.addStretch(1)
        anomRow.addWidget(self.anomalyValueLabel)
        anomRow.addWidget(self.anomalySlider)

        anomDesc = Caption1(
            "Isolation Forest contamination parameter. Higher values flag more files as anomalous (more aggressive).",
            self.anomalyCard,
        )
        anomDesc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        anomLayout.addLayout(anomRow)
        anomLayout.addWidget(anomDesc)
        self.vBoxLayout.addWidget(self.anomalyCard)

        # Lazy loading toggle
        self.lazyCard, self.lazyToggle = self._make_toggle_card(
            "Lazy Model Loading",
            "Load AI models on-demand instead of at startup. Reduces initial load time but adds delay on first use.",
            AppIcon.SYNC,
            default=True,
        )
        self.vBoxLayout.addWidget(self.lazyCard)

        # Gemini API Key
        self.geminiKeyCard = GlassCard(self.view)
        geminiLayout = QVBoxLayout(self.geminiKeyCard)
        geminiLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        geminiLayout.setSpacing(AppleSpacing.TIGHT_GAP)

        geminiRow = QHBoxLayout()
        geminiLabel = Headline("Gemini API Key", self.geminiKeyCard)
        self.geminiKeyInput = QLineEdit(self.geminiKeyCard)
        self.geminiKeyInput.setPlaceholderText("AIza...")
        self.geminiKeyInput.setEchoMode(QLineEdit.Password)
        self.geminiKeyInput.setFixedWidth(320)
        self.geminiKeyInput.setText(str(app_settings.get("gemini_api_key", "")))
        self.geminiKeyInput.editingFinished.connect(self._on_gemini_key_changed)

        geminiRow.addWidget(geminiLabel)
        geminiRow.addStretch(1)
        geminiRow.addWidget(self.geminiKeyInput)

        geminiDesc = Caption1(
            "API key for Gemini 2.0 Flash (AI Advisor explanations and Copilot). "
            "Get a free key at aistudio.google.com.",
            self.geminiKeyCard,
        )
        geminiDesc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")

        geminiLayout.addLayout(geminiRow)
        geminiLayout.addWidget(geminiDesc)
        self.vBoxLayout.addWidget(self.geminiKeyCard)

        # ── Safety ─────────────────────────────────────────────────────
        self._add_section_header("Safety & Security", AppIcon.CERTIFICATE)

        self.restorePointCard, self.restorePointToggle = self._make_toggle_card(
            "Auto System Restore Points",
            "Automatically create a Windows System Restore point before any destructive cleanup operation.",
            AppIcon.HISTORY,
            default=True,
        )
        self.vBoxLayout.addWidget(self.restorePointCard)

        self.quarantineCard, self.quarantineToggle = self._make_toggle_card(
            "Quarantine Mode",
            "Send deleted files to the Recycle Bin instead of permanent deletion. Strongly recommended.",
            AppIcon.DELETE,
            default=True,
        )
        self.vBoxLayout.addWidget(self.quarantineCard)

        # ── Updates ────────────────────────────────────────────────────
        self._add_section_header("Updates", AppIcon.UPDATE)

        self.updateCard = GlassCard(self.view)
        updateLayout = QVBoxLayout(self.updateCard)
        updateLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        updateLayout.setSpacing(AppleSpacing.ELEMENT_GAP)

        # Version row
        versionRow = QHBoxLayout()
        versionLabel = Headline("Current Version", self.updateCard)
        self.versionValueLabel = Caption1(f"v{APP_VERSION}", self.updateCard)
        self.versionValueLabel.setStyleSheet(
            f"color: {AppleColors.GREEN_DARK}; font-weight: bold;"
        )
        versionRow.addWidget(versionLabel)
        versionRow.addStretch(1)
        versionRow.addWidget(self.versionValueLabel)
        updateLayout.addLayout(versionRow)

        # Status label
        self.updateStatusLabel = Body("", self.updateCard)
        self.updateStatusLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY};"
        )
        self.updateStatusLabel.hide()
        updateLayout.addWidget(self.updateStatusLabel)

        # Progress bar (hidden by default)
        self.updateProgressBar = AppleProgressBar(self.updateCard)
        self.updateProgressBar.setRange(0, 100)
        self.updateProgressBar.setValue(0)
        self.updateProgressBar.hide()
        updateLayout.addWidget(self.updateProgressBar)

        # Buttons row
        btnRow = QHBoxLayout()
        self.checkUpdateBtn = AppleButton("Check for Updates", parent=self.updateCard)
        self.checkUpdateBtn.clicked.connect(self._on_check_update)

        self.installUpdateBtn = AppleButton(
            "Download && Install", parent=self.updateCard
        )
        self.installUpdateBtn.hide()
        self.installUpdateBtn.clicked.connect(self._on_install_update)

        btnRow.addWidget(self.checkUpdateBtn)
        btnRow.addWidget(self.installUpdateBtn)
        btnRow.addStretch(1)
        updateLayout.addLayout(btnRow)

        # Release notes (hidden by default)
        self.releaseNotesLabel = Caption1("", self.updateCard)
        self.releaseNotesLabel.setWordWrap(True)
        self.releaseNotesLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY};"
        )
        self.releaseNotesLabel.hide()
        updateLayout.addWidget(self.releaseNotesLabel)

        self.vBoxLayout.addWidget(self.updateCard)

        # ── About ──────────────────────────────────────────────────────
        self._add_section_header("About", AppIcon.INFO)

        self.aboutCard = GlassCard(self.view)
        aboutLayout = QVBoxLayout(self.aboutCard)
        aboutLayout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )
        aboutLayout.setSpacing(AppleSpacing.TIGHT_GAP)
        aboutText = Caption1(
            f"AI Storage Optimizer v{APP_VERSION}\n"
            "Intelligent storage management powered by machine learning.\n"
            "github.com/newone-prog/AI-storage-optimizer",
            self.aboutCard,
        )
        aboutText.setWordWrap(True)
        aboutText.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        aboutLayout.addWidget(aboutText)
        self.vBoxLayout.addWidget(self.aboutCard)

        # Store pending update info
        self._pending_update = None

        # ── Stretch ────────────────────────────────────────────────────
        self.vBoxLayout.addStretch(1)

        self.setObjectName("settingsInterface")
        self.view.setObjectName("settingsView")
        self.setStyleSheet("#settingsView { background-color: transparent; }")

        # Connect auto-save to ALL remaining toggles and sliders
        self.acrylicToggle.checkedChanged.connect(lambda _: self._auto_save())
        self.vramSlider.valueChanged.connect(lambda _: self._auto_save())
        self.embeddingCombo.currentIndexChanged.connect(lambda _: self._auto_save())
        self.anomalySlider.valueChanged.connect(lambda _: self._auto_save())
        self.lazyToggle.checkedChanged.connect(lambda _: self._auto_save())
        self.restorePointToggle.checkedChanged.connect(lambda _: self._auto_save())
        self.quarantineToggle.checkedChanged.connect(lambda _: self._auto_save())

        # Load saved settings and apply theme
        self._load_saved_settings()

    def _add_section_header(self, text: str, icon_char: str):
        row = QHBoxLayout()
        row.setSpacing(10)
        ic = icon_label(icon_char, size=20, parent=self.view)
        label = Title2(text, self.view)
        row.addWidget(ic)
        row.addWidget(label)
        row.addStretch(1)
        self.vBoxLayout.addLayout(row)

    def _make_toggle_card(
        self, title: str, description: str, icon_char: str, default: bool = False
    ):
        """Returns (card_widget, toggle_widget) tuple."""
        card = GlassCard(self.view)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
            AppleSpacing.INNER_PADDING_LARGE,
            AppleSpacing.INNER_PADDING,
        )

        textLayout = QVBoxLayout()
        titleLabel = Headline(title, card)
        descLabel = Caption1(description, card)
        descLabel.setWordWrap(True)
        descLabel.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        textLayout.addWidget(titleLabel)
        textLayout.addWidget(descLabel)

        toggle = AppleToggle("", card)
        toggle.setChecked(default)

        layout.addLayout(textLayout, stretch=1)
        layout.addWidget(toggle)

        return card, toggle

    def _on_theme_changed(self, index):
        names = ["Dark", "Light", "Auto"]
        keys = ["dark", "light", "auto"]
        if 0 <= index < len(keys):
            theme_key = keys[index]
            if theme_key == "auto":
                theme_key = "dark"  # Fallback
            theme_manager.set_theme(theme_key)
            self.themeChanged.emit(names[index])
            self._auto_save()
            AppleToast.success(
                "Theme Applied",
                f"Switched to {names[index]} theme.",
                parent=self.window() if self.window() else self,
            )

    def _on_gpu_toggled(self, checked):
        self.gpuToggled.emit(checked)
        self.vramSlider.setEnabled(checked)
        self._auto_save()
        status = "enabled" if checked else "disabled"
        AppleToast.info(
            "GPU Acceleration",
            f"GPU acceleration {status}. Changes apply on next scan.",
            parent=self.window() if self.window() else self,
        )

    def _on_gemini_key_changed(self):
        key = self.geminiKeyInput.text().strip()
        app_settings.save_settings({"gemini_api_key": key})
        AppleToast.info(
            "Gemini API Key",
            "API key saved. AI Advisor and Copilot will use it on the next request.",
            parent=self.window() if self.window() else self,
        )

    def get_settings(self) -> dict:
        """Return current settings as a dictionary."""
        return {
            "theme": ["dark", "light", "auto"][self.themeCombo.currentIndex()],
            "gpu_enabled": self.gpuToggle.isChecked(),
            "vram_budget_gb": self.vramSlider.value(),
            "embedding_model": self.embeddingCombo.currentText().split(" (")[0],
            "anomaly_sensitivity": self.anomalySlider.value() / 100.0,
            "lazy_loading": self.lazyToggle.isChecked(),
            "auto_restore_point": self.restorePointToggle.isChecked(),
            "quarantine_mode": self.quarantineToggle.isChecked(),
            "acrylic_effect": self.acrylicToggle.isChecked(),
            "gemini_api_key": self.geminiKeyInput.text().strip(),
        }

    def _auto_save(self):
        """Persist current settings to disk immediately."""
        app_settings.save_settings(self.get_settings())

    def _load_saved_settings(self):
        """Restore UI state from saved settings."""
        s = app_settings.get_all()
        # Theme
        theme_map = {"dark": 0, "light": 1, "auto": 2}
        self.themeCombo.setCurrentIndex(theme_map.get(s.get("theme", "dark"), 0))
        # GPU
        self.gpuToggle.setChecked(s.get("gpu_enabled", True))
        self.vramSlider.setValue(s.get("vram_budget_gb", 4))
        self.vramSlider.setEnabled(s.get("gpu_enabled", True))
        self.vramValueLabel.setText(f"{s.get('vram_budget_gb', 4)} GB")
        # Anomaly
        sens = int(s.get("anomaly_sensitivity", 0.05) * 100)
        self.anomalySlider.setValue(max(1, min(20, sens)))
        self.anomalyValueLabel.setText(f"{sens}%")
        # Toggles
        self.acrylicToggle.setChecked(s.get("acrylic_effect", True))
        self.lazyToggle.setChecked(s.get("lazy_loading", True))
        self.restorePointToggle.setChecked(s.get("auto_restore_point", True))
        self.quarantineToggle.setChecked(s.get("quarantine_mode", True))
        # Embedding model
        model = s.get("embedding_model", "all-MiniLM-L6-v2")
        for i in range(self.embeddingCombo.count()):
            if model in self.embeddingCombo.itemText(i):
                self.embeddingCombo.setCurrentIndex(i)
                break

    # ── OTA Update Handlers ────────────────────────────────────────────

    def _on_check_update(self):
        """Start a background thread to check GitHub for updates."""
        self.checkUpdateBtn.setEnabled(False)
        self.checkUpdateBtn.setText("Checking...")
        self.updateStatusLabel.setText("Contacting GitHub repository...")
        self.updateStatusLabel.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY};"
        )
        self.updateStatusLabel.show()
        self.installUpdateBtn.hide()
        self.releaseNotesLabel.hide()

        self._update_worker = _UpdateCheckWorker()
        self._update_worker.finished.connect(self._on_check_result)
        self._update_worker.start()

    def _on_check_result(self, update_info):
        """Handle the result of the update check."""
        self.checkUpdateBtn.setEnabled(True)
        self.checkUpdateBtn.setText("Check for Updates")

        if update_info is None:
            self.updateStatusLabel.setText("You are on the latest version.")
            self.updateStatusLabel.setStyleSheet(f"color: {AppleColors.GREEN_DARK};")
            AppleToast.success(
                "Up to Date",
                f"AI Storage Optimizer v{APP_VERSION} is the latest version.",
                parent=self.window() if self.window() else self,
            )
            return

        # An update is available
        self._pending_update = update_info
        n_changed = update_info.get("total_changed", 0)
        n_deleted = len(update_info.get("deleted", []))
        sha_short = update_info.get("commit_sha", "unknown")[:8]
        self.updateStatusLabel.setText(
            f"Update available: {n_changed} file(s) changed, "
            f"{n_deleted} removed  (commit {sha_short})"
        )
        self.updateStatusLabel.setStyleSheet(
            f"color: {AppleColors.ORANGE_DARK}; font-weight: bold;"
        )

        # Show summary in release notes area
        changed_paths = [c["path"] for c in update_info.get("changed", [])[:10]]
        summary = "Changed files:\n" + "\n".join(f"  - {p}" for p in changed_paths)
        if n_changed > 10:
            summary += f"\n  ... and {n_changed - 10} more"
        if n_deleted:
            deleted_paths = update_info.get("deleted", [])[:5]
            summary += "\n\nRemoved files:\n" + "\n".join(
                f"  - {p}" for p in deleted_paths
            )
            if n_deleted > 5:
                summary += f"\n  ... and {n_deleted - 5} more"
        self.releaseNotesLabel.setText(summary)
        self.releaseNotesLabel.show()

        self.installUpdateBtn.show()

        AppleToast.info(
            "Update Available",
            f"{n_changed} file(s) changed (commit {sha_short}). Ready to download.",
            parent=self.window() if self.window() else self,
        )

    def _on_install_update(self):
        """Download and install the pending update."""
        if not self._pending_update:
            return

        self.installUpdateBtn.setEnabled(False)
        self.installUpdateBtn.setText("Downloading...")
        self.checkUpdateBtn.setEnabled(False)
        self.updateProgressBar.setValue(0)
        self.updateProgressBar.show()
        self.updateStatusLabel.setText("Downloading changed files...")
        self.updateStatusLabel.setStyleSheet(f"color: {AppleColors.BLUE_DARK};")

        self._download_worker = _UpdateDownloadWorker(self._pending_update)
        self._download_worker.progress.connect(self._on_download_progress)
        self._download_worker.finished.connect(self._on_download_finished)
        self._download_worker.error.connect(self._on_download_error)
        self._download_worker.start()

    def _on_download_progress(self, percent):
        self.updateProgressBar.setValue(percent)
        self.updateStatusLabel.setText(f"Downloading changed files... {percent}%")

    def _on_download_finished(self, staging_path):
        self.updateProgressBar.setValue(100)
        self.updateStatusLabel.setText(
            "Download complete. Applying update -- the app will restart..."
        )
        self.updateStatusLabel.setStyleSheet(
            f"color: {AppleColors.GREEN_DARK}; font-weight: bold;"
        )

        AppleToast.success(
            "Update Downloaded",
            "Applying update and restarting...",
            parent=self.window() if self.window() else self,
        )

        # Small delay so the user can read the toast, then apply
        from PySide6.QtCore import QTimer
        from pathlib import Path

        QTimer.singleShot(
            1500,
            lambda: self._apply_update(Path(staging_path)),
        )

    def _apply_update(self, staging_dir):
        from core.updater import apply_update

        apply_update(staging_dir)

    def _on_download_error(self, error_msg):
        self.installUpdateBtn.setEnabled(True)
        self.installUpdateBtn.setText("Download && Install")
        self.checkUpdateBtn.setEnabled(True)
        self.updateProgressBar.hide()
        self.updateStatusLabel.setText(f"Download failed: {error_msg}")
        self.updateStatusLabel.setStyleSheet(f"color: {AppleColors.RED_DARK};")
        AppleToast.info(
            "Update Failed",
            str(error_msg),
            parent=self.window() if self.window() else self,
        )

    def check_for_update_silent(self):
        """Called at app startup -- checks without user interaction.
        If an update is found, shows a toast but does NOT auto-install."""
        self._silent_worker = _UpdateCheckWorker()
        self._silent_worker.finished.connect(self._on_silent_check_result)
        self._silent_worker.start()

    def _on_silent_check_result(self, update_info):
        if update_info is None:
            return  # Already up to date, do nothing
        self._pending_update = update_info
        n_changed = update_info.get("total_changed", 0)
        sha_short = update_info.get("commit_sha", "unknown")[:8]
        self.updateStatusLabel.setText(
            f"Update available: {n_changed} file(s) changed  (commit {sha_short})"
        )
        self.updateStatusLabel.setStyleSheet(
            f"color: {AppleColors.ORANGE_DARK}; font-weight: bold;"
        )
        self.updateStatusLabel.show()
        self.installUpdateBtn.show()

        AppleToast.info(
            "Update Available",
            f"{n_changed} file(s) changed. Go to Settings to install.",
            parent=self.window() if self.window() else self,
        )


# ═══════════════════════════════════════════════════════════════════════
# Background Workers (QThread) for non-blocking update operations
# ═══════════════════════════════════════════════════════════════════════


class _UpdateCheckWorker(QThread):
    """Check the GitHub repo tree for changed files."""

    finished = Signal(object)  # dict | None

    def run(self):
        from core.updater import check_for_update

        result = check_for_update()
        self.finished.emit(result)


class _UpdateDownloadWorker(QThread):
    """Download changed files from the repo with progress reporting."""

    progress = Signal(int)  # 0-100 percent
    finished = Signal(str)  # path to staging directory
    error = Signal(str)  # error message

    def __init__(self, update_info: dict, parent=None):
        super().__init__(parent)
        self._update_info = update_info

    def run(self):
        from core.updater import download_updates

        def _progress_cb(done, total):
            if total > 0:
                pct = min(int(done / total * 100), 100)
            else:
                pct = 0
            self.progress.emit(pct)

        try:
            staging_dir = download_updates(
                self._update_info, progress_callback=_progress_cb
            )
            self.finished.emit(str(staging_dir))
        except Exception as exc:
            self.error.emit(str(exc))
