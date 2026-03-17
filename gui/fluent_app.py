import traceback
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget, QFrame

from gui.apple_widgets import AppleWindow, AppleToast
from gui.apple_icons import AppIcon
from gui.apple_theme import theme_manager, AppleColors

from gui.views.dashboard_interface import DashboardInterface
from gui.views.cleanup_interface import CleanupInterface
from gui.views.health_interface import HealthInterface
from gui.views.relocation_interface import RelocationInterface
from gui.views.advisor_interface import AdvisorInterface
from gui.views.timeline_interface import TimelineInterface
from gui.views.planner_interface import PlannerInterface
from gui.views.chat_interface import ChatInterface
from gui.views.settings_interface import SettingsInterface

from gui.common.terminal_widget import TerminalWidget
from core.scanner import StorageScanner
from core.cleaner import StorageCleaner
from core.health import SystemHealth
from core.relocator import StorageRelocator
from core.ai_advisor import StorageAIAdvisor
from core.deep_scanner import DeepScanner
from core.security_scanner import SecurityScanner
from core.dev_analyzer import DevEnvironmentAnalyzer
from core.db_tracker import StorageTelemetryDB
from core.semantic_search import SemanticSearchEngine
from core.digital_twin import PCStateTwin
from core.planner import AutonomousOptimizationPlanner, OptimizationPlan
from core.copilot import AICopilot, CopilotResponse
from core.copilot_memory import CopilotMemory
from core.copilot_brain import CopilotBrain
from core import app_settings
import os
import time
import psutil

# ═══════════════════════════════════════════════════════════════════════
# Worker Threads — NOTE: We use 'done' instead of 'finished' because
# QThread already has a built-in 'finished' signal that fires when run()
# returns. Using the same name causes BOTH signals to fire, resulting in
# every connected callback executing twice.
# ═══════════════════════════════════════════════════════════════════════


class ScanWorker(QThread):
    done = Signal()
    error = Signal(str)

    def run(self):
        try:
            scanner = StorageScanner()
            relocator = StorageRelocator()
            deep = DeepScanner()
            sec = SecurityScanner()
            dev = DevEnvironmentAnalyzer()
            db = StorageTelemetryDB()

            results, total = scanner.scan()
            adv_results = relocator.scan_relocatable()

            user_profile = os.environ.get("USERPROFILE", "C:\\Users\\Default")

            dev_envs = dev.scan_environments(
                [
                    os.path.join(user_profile, "Documents"),
                    os.path.join(user_profile, "source"),
                    os.path.join(user_profile, "Desktop"),
                ]
            )
            large_orphans = deep.scan_for_large_orphans(
                [
                    os.path.join(user_profile, "Downloads"),
                    os.path.join(user_profile, "Desktop"),
                ]
            )
            startup_anomalies = sec.analyze_startup_anomalies()

            twin = PCStateTwin()
            twin.capture_system_state()
            twin.capture_app_storage()

            c_usage = psutil.disk_usage("C:\\")
            c_free_gb = c_usage.free / (1024**3)
            c_used_gb = c_usage.used / (1024**3)
            temp_gb = total / (1024**3)
            dev_gb = sum(e["size"] for e in dev_envs) / (1024**3)
            db.log_snapshot(c_free_gb, c_used_gb, temp_gb, dev_gb)

            calmness_score = twin.get_behavioral_score()

            # Build a plain-text insight for the dashboard
            gb = total / (1024**3)
            insight = f"Scan found {gb:.2f} GB of reclaimable space across {len(results)} targets."
            if dev_envs:
                dev_total = sum(e["size"] for e in dev_envs) / (1024**3)
                insight += f" Developer environments: {dev_total:.1f} GB."
            if large_orphans:
                orp_total = sum(o["size"] for o in large_orphans) / (1024**3)
                insight += f" Large orphan files: {orp_total:.1f} GB."

            self.result_data = (
                results,
                adv_results,
                large_orphans,
                startup_anomalies,
                dev_envs,
                float(total),
                calmness_score,
                insight,
            )
            self.done.emit()
        except Exception as e:
            self.error.emit(traceback.format_exc())


class CleanWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)
    progress = Signal(int, int, str)  # current, total, target_name

    def __init__(self, targets, parent=None):
        super().__init__(parent)
        self.targets = targets

    def run(self):
        try:
            total = len(self.targets)
            self.log.emit(f"Initializing Clean Engine... ({total} targets selected)")
            self.log.emit(
                "Safety: will never touch saved games, documents, "
                "Windows system files, or running apps."
            )
            cleaner = StorageCleaner()
            cleaner.use_quarantine = app_settings.get("quarantine_mode", True)

            # Progress callback -- emits per-target updates to the UI
            def _on_progress(idx, count, name):
                self.progress.emit(idx + 1, count, name)
                self.log.emit(f"[{idx + 1}/{count}] Cleaning: {name}")

            # Restore points and RAM cleaning are handled inside clean()
            self.log.emit("Creating restore point & starting cleanup...")
            result = cleaner.clean(
                self.targets, dry_run=False, progress_callback=_on_progress
            )

            freed = result["freed_space"]
            files = result["cleaned_files"]
            failed = result["failed_files"]
            skipped = result.get("skipped_targets", [])
            rp_path = result.get("restore_point", "")
            ram_info = result.get("ram_cleaning", {})

            gb_freed = freed / (1024**3)
            msg = (
                f"Cleanup complete! Freed ~{gb_freed:.2f} GB "
                f"({files} items recycled, {failed} access denied)."
            )
            if skipped:
                msg += f" {len(skipped)} targets skipped (safety checks)."
            if rp_path and rp_path != "failed":
                self.log.emit(f"Restore point saved: {rp_path}")
            elif rp_path == "failed":
                self.log.emit("Warning: Could not create restore point.")
            ram_freed = ram_info.get("freed_mb", 0)
            if ram_freed > 0:
                msg += f" RAM: ~{ram_freed:.0f} MB freed."
            elif "error" in ram_info:
                self.log.emit(f"RAM cleaning note: {ram_info['error']}")

            self.result_data = (True, msg)
            self.done.emit()
        except Exception as e:
            self.log.emit(f"Clean error: {e}")
            self.result_data = (False, str(e))
            self.done.emit()


class HealthWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)

    def run(self):
        try:
            self.log.emit("--- Running SFC ---")
            SystemHealth.run_sfc()
            self.log.emit("--- Running DISM ---")
            SystemHealth.run_dism()
            self.done.emit()
        except Exception as e:
            self.log.emit(f"Health check error: {e}")
            self.done.emit()


class RelocationWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)

    def __init__(self, source_path, target_drive, logical_name, parent=None):
        super().__init__(parent)
        self.source_path = source_path
        self.target_drive = target_drive
        self.logical_name = logical_name

    def run(self):
        try:
            relocator = StorageRelocator()
            success, msg = relocator.relocate(
                self.source_path, self.target_drive, dry_run=False
            )
            self.result_data = (success, msg)
            self.done.emit()
        except Exception as e:
            self.log.emit(f"Relocation error: {e}")
            self.result_data = (False, str(e))
            self.done.emit()


class RollbackWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)

    def __init__(self, logical_name, parent=None):
        super().__init__(parent)
        self.logical_name = logical_name

    def run(self):
        try:
            relocator = StorageRelocator()
            success, msg = relocator.rollback(self.logical_name)
            self.result_data = (success, msg)
            self.done.emit()
        except Exception as e:
            self.log.emit(f"Rollback error: {e}")
            self.result_data = (False, str(e))
            self.done.emit()


class AdvisorWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)

    def __init__(
        self,
        main_scan,
        relocatable_scan,
        large_orphans,
        startup_anomalies,
        dev_envs,
        parent=None,
    ):
        super().__init__(parent)
        self.main_scan = main_scan
        self.relocatable_scan = relocatable_scan
        self.large_orphans = large_orphans
        self.startup_anomalies = startup_anomalies
        self.dev_envs = dev_envs

    def run(self):
        try:
            advisor = StorageAIAdvisor()
            recs = advisor.analyze(
                self.main_scan,
                self.relocatable_scan,
                self.large_orphans,
                self.startup_anomalies,
                self.dev_envs,
            )

            planner = AutonomousOptimizationPlanner()
            plans = planner.generate_plans(
                self.main_scan, self.relocatable_scan, self.startup_anomalies
            )

            self.result_data = (recs, plans)
            self.done.emit()
        except Exception as e:
            self.log.emit(f"AI Advisor Critical Error: {e}")
            self.result_data = (
                [
                    {
                        "type": "Error",
                        "risk": "High",
                        "confidence": 0,
                        "message": f"AI Engine Exception: {e}",
                    }
                ],
                [],
            )
            self.done.emit()


class SemanticWorker(QThread):
    done = Signal()
    log = Signal(str)
    error = Signal(str)

    def run(self):
        try:
            self.log.emit("Initializing Semantic Search & Neural DB...")
            engine = SemanticSearchEngine()

            user_profile = os.environ.get("USERPROFILE", "C:\\Users\\Default")
            target_dir = os.path.join(user_profile, "Documents")

            self.log.emit(
                f"Embedding documents in {target_dir} into FAISS vector space..."
            )
            engine.build_text_index(target_dir)

            duplicates = engine.find_conceptual_duplicates(threshold=0.1)
            self.result_data = (duplicates,)
            self.done.emit()
        except Exception as e:
            self.log.emit(f"Semantic Engine Error: {e}")
            self.result_data = ([],)
            self.done.emit()


class ChatWorker(QThread):
    done = Signal()
    error = Signal(str)

    def __init__(self, query, copilot, parent=None):
        super().__init__(parent)
        self.query = query
        self.copilot = copilot

    def run(self):
        try:
            response = self.copilot.generate_response(self.query)
            self.result_data = (response,)
            self.done.emit()
        except Exception as e:
            from core.copilot import CopilotResponse

            self.result_data = (
                CopilotResponse(text=f"I encountered an error while thinking: {e}"),
            )
            self.done.emit()


# ═══════════════════════════════════════════════════════════════════════
# Main Application Window -- Apple Design
# ═══════════════════════════════════════════════════════════════════════
class MainWindow(AppleWindow):
    def __init__(self):
        super().__init__()
        self.initWindow()

        # Keep references to active workers to prevent GC
        self._active_workers = []

        # Create sub interfaces
        self.dashboardInterface = DashboardInterface(self)
        self.dashboardInterface.setObjectName("dashboardInterface")

        self.cleanupInterface = CleanupInterface(self)
        self.cleanupInterface.setObjectName("cleanupInterface")

        self.healthInterface = HealthInterface(self)
        self.healthInterface.setObjectName("healthInterface")

        self.relocationInterface = RelocationInterface(self)
        self.relocationInterface.setObjectName("relocationInterface")

        self.advisorInterface = AdvisorInterface(self)
        self.advisorInterface.setObjectName("advisorInterface")

        self.timelineInterface = TimelineInterface(self)
        self.timelineInterface.setObjectName("timelineInterface")

        self.plannerInterface = PlannerInterface(self)
        self.plannerInterface.setObjectName("plannerInterface")

        self.chatInterface = ChatInterface(self)
        self.chatInterface.setObjectName("chatInterface")

        self.settingsInterface = SettingsInterface(self)
        self.settingsInterface.setObjectName("settingsInterface")

        # The terminal is now embedded in the Dashboard -- use it as the
        # canonical log target for all workers.  No more floating overlay.
        self.terminal = self.dashboardInterface.terminalWidget

        # Install stdout/stderr redirection so ALL print() and logger
        # output goes into the in-app terminal instead of an external
        # console window.
        self.terminal.install_redirectors()

        # Initialize worker references to None
        self.scan_worker = None
        self.clean_worker = None
        self.health_worker = None
        self.semantic_worker = None
        self.advisor_worker = None
        self.chat_worker = None
        self.relocation_worker = None
        self.rollback_worker = None

        # Persistent AI Co-Pilot instance -- shared across all workers
        # Create memory and brain modules for self-improvement
        from core.copilot import INTENTS

        self.copilot_memory = CopilotMemory()
        self.copilot_brain = CopilotBrain(
            base_intents=INTENTS, memory=self.copilot_memory
        )
        self.copilot = AICopilot(memory=self.copilot_memory, brain=self.copilot_brain)
        self.copilot.state.settings = app_settings.get_all()

        self.initNavigation()
        self.connectSignals()
        self._apply_settings()

        # ── Silent OTA update check on startup ────────────────────────
        from PySide6.QtCore import QTimer

        QTimer.singleShot(3000, self.settingsInterface.check_for_update_silent)

    def _apply_settings(self):
        try:
            s = app_settings.get_all()
            theme = s.get("theme", "dark")
            if theme == "auto":
                theme = "dark"  # Default to dark for auto
            theme_manager.set_theme(theme)
        except Exception:
            pass

    def initWindow(self):
        self.resize(1080, 760)
        self.setWindowTitle("AI Storage Optimizer")
        self.setMinimumSize(900, 600)

    def initNavigation(self):
        self.addSubInterface(self.dashboardInterface, None, "Dashboard")

        self.navigationInterface.add_section_label("Optimize")
        self.addSubInterface(self.cleanupInterface, None, "Auto Cleanup")
        self.addSubInterface(self.relocationInterface, None, "Relocation")
        self.addSubInterface(self.healthInterface, None, "System Health")

        self.navigationInterface.add_section_label("Intelligence")
        self.addSubInterface(self.advisorInterface, None, "AI Advisor")
        self.addSubInterface(self.plannerInterface, None, "Planner")
        self.addSubInterface(self.chatInterface, None, "Co-Pilot")
        self.addSubInterface(self.timelineInterface, None, "Time Machine")

        self.navigationInterface.add_separator()

        # Terminal Log nav item now switches to Dashboard and scrolls to
        # the embedded terminal section (no more floating overlay)
        terminal_item = self.navigationInterface.add_item(
            "terminal", "Terminal Log", position="bottom"
        )
        terminal_item.clicked.disconnect()  # Disconnect default handler
        terminal_item.clicked.connect(self._jump_to_terminal)

        self.addSubInterface(
            self.settingsInterface, None, "Settings", position="bottom"
        )

        # Set Dashboard as initial view
        self.switchTo(self.dashboardInterface)

    def resizeEvent(self, e):
        super().resizeEvent(e)

    def _jump_to_terminal(self):
        """Switch to Dashboard and scroll to the embedded terminal."""
        self.switchTo(self.dashboardInterface)
        # Scroll to the bottom of the dashboard where the terminal lives
        from PySide6.QtCore import QTimer

        def _scroll():
            sb = self.dashboardInterface.verticalScrollBar()
            sb.setValue(sb.maximum())

        QTimer.singleShot(200, _scroll)

    def connectSignals(self):
        self.dashboardInterface.scanRequested.connect(self.start_scan)
        self.dashboardInterface.cleanRequested.connect(
            lambda: self.switchTo(self.cleanupInterface)
        )
        self.dashboardInterface.semanticRequested.connect(self.start_semantic_scan)
        self.cleanupInterface.executeClean.connect(self.start_clean)
        self.relocationInterface.executeRelocation.connect(self.start_relocation)
        self.relocationInterface.executeRollback.connect(self.start_rollback)
        self.healthInterface.runHealthCheck.connect(self.start_health)
        self.settingsInterface.themeChanged.connect(lambda _: self._apply_settings())
        self.settingsInterface.gpuToggled.connect(lambda _: self._apply_settings())
        self.settingsInterface.acrylicToggle.checkedChanged.connect(
            lambda checked: self._apply_settings()
        )
        self.plannerInterface.executePlan.connect(self.start_plan_execution)
        self.chatInterface.sendQuery.connect(self.start_chat_query)
        self.chatInterface.executeAction.connect(self.execute_copilot_action)
        self.chatInterface.feedbackGiven.connect(self.on_copilot_feedback)

    # ── Helpers ────────────────────────────────────────────────────────
    def _is_running(self, worker):
        """Check if a worker is currently running."""
        return worker is not None and worker.isRunning()

    def _track(self, worker):
        """Keep worker alive to prevent GC segfaults."""
        self._active_workers.append(worker)

    def _untrack(self, worker):
        """Remove finished worker from GC protection list."""
        try:
            self._active_workers = [w for w in self._active_workers if w is not worker]
        except Exception:
            pass

    def _on_worker_error(self, name, msg):
        """Global error handler for background threads."""
        self.terminal.append_log(f"[ERROR] {name}: {msg}")
        self.dashboardInterface.status_finish(f"{name} failed", success=False)
        self.dashboardInterface.scanBtn.setEnabled(True)

    # ── SCAN ──────────────────────────────────────────────────────────
    def start_scan(self):
        if self._is_running(self.scan_worker):
            self.terminal.append_log("Scan is already in progress.")
            return

        self.dashboardInterface.scanBtn.setEnabled(False)
        self.terminal.append_log("Starting storage scan...")
        self.dashboardInterface.status_start("Scanning Storage...")

        self.scan_worker = ScanWorker()
        self._track(self.scan_worker)
        self.scan_worker.done.connect(self.on_scan_finished, Qt.QueuedConnection)
        self.scan_worker.error.connect(
            lambda e: self._on_worker_error("ScanWorker", e), Qt.QueuedConnection
        )
        self.scan_worker.start()

    def on_scan_finished(self):
        try:
            if not hasattr(self.scan_worker, "result_data"):
                return
            (
                results,
                adv_results,
                large_orphans,
                startup_anomalies,
                dev_envs,
                total_bytes,
                calmness_score,
                copilot_insight,
            ) = self.scan_worker.result_data
            self.last_scan_results = results
            gb = total_bytes / (1024**3)

            # Status bar: scan phase done (step 1 of 2 — advisor follows)
            self.dashboardInterface.status_update(
                1, 2, f"Found {gb:.2f} GB reclaimable"
            )

            self.terminal.append_log(f"Scan complete. Freeable space: {gb:.2f} GB")
            self.dashboardInterface.update_scan_results(
                gb, calmness_score, copilot_insight
            )
            self.cleanupInterface.sync_scan_results(results)

            relocator = StorageRelocator()
            active = relocator.get_active_relocations()
            self.relocationInterface.sync_results(adv_results, active)

            # ── Populate the persistent Co-Pilot state bus ────────────
            self.copilot.state.scan_results = results
            self.copilot.state.adv_results = adv_results
            self.copilot.state.large_orphans = large_orphans
            self.copilot.state.startup_anomalies = startup_anomalies
            self.copilot.state.dev_envs = dev_envs
            self.copilot.state.total_freeable_bytes = float(total_bytes)
            self.copilot.state.calmness_score = calmness_score
            self.copilot.state.last_scan_time = time.time()

            # Trigger AI Advisor
            self.terminal.append_log(
                "Analyzing results with AI Advisor (Universal Profile)..."
            )
            self.dashboardInterface.status_update(2, 2, "Running AI Advisor...")
            self.advisor_worker = AdvisorWorker(
                results,
                adv_results,
                large_orphans,
                startup_anomalies,
                dev_envs,
                parent=self,
            )
            self._track(self.advisor_worker)
            self.advisor_worker.log.connect(
                self.terminal.append_ai_log, Qt.QueuedConnection
            )
            self.advisor_worker.done.connect(
                self.on_advisor_finished, Qt.QueuedConnection
            )
            self.advisor_worker.error.connect(
                lambda e: self._on_worker_error("AdvisorWorker", e), Qt.QueuedConnection
            )
            self.advisor_worker.start()
        except Exception:
            self.terminal.append_log(f"UI Update Error: {traceback.format_exc()}")
        finally:
            self.dashboardInterface.scanBtn.setEnabled(True)
            self._untrack(self.scan_worker)

    # ── SEMANTIC ──────────────────────────────────────────────────────
    def start_semantic_scan(self):
        if self._is_running(self.semantic_worker):
            self.terminal.append_log("Semantic engine is already running.")
            return

        self.terminal.append_log("Starting Neural Semantic Hash Generation...")
        self.dashboardInterface.status_start("Semantic AI Scan...")
        self.dashboardInterface.semanticBtn.setEnabled(False)
        self.dashboardInterface.scanBtn.setEnabled(False)

        self.semantic_worker = SemanticWorker()
        self._track(self.semantic_worker)
        self.semantic_worker.log.connect(
            self.terminal.append_ai_log, Qt.QueuedConnection
        )
        self.semantic_worker.done.connect(
            self.on_semantic_finished, Qt.QueuedConnection
        )
        self.semantic_worker.error.connect(
            lambda e: self._on_worker_error("SemanticWorker", e), Qt.QueuedConnection
        )
        self.semantic_worker.start()

    def on_semantic_finished(self):
        try:
            if not hasattr(self.semantic_worker, "result_data"):
                return
            duplicates = self.semantic_worker.result_data[0]
            if duplicates:
                self.terminal.append_ai_log(
                    f"Found {len(duplicates)} clusters of conceptual duplicates."
                )
                for i, cluster in enumerate(duplicates):
                    self.terminal.append_ai_log(f"Cluster {i + 1}:")
                    for doc in cluster:
                        self.terminal.append_log(f"  - {os.path.basename(doc)}")
                self.dashboardInterface.status_finish(
                    f"Found {len(duplicates)} duplicate clusters", success=True
                )
            else:
                self.terminal.append_ai_log("No major conceptual duplicates found.")
                self.dashboardInterface.status_finish(
                    "No duplicates found", success=True
                )
        except Exception:
            self.terminal.append_log(f"Semantic UI Error: {traceback.format_exc()}")
            self.dashboardInterface.status_finish("Semantic scan error", success=False)
        finally:
            self.dashboardInterface.semanticBtn.setEnabled(True)
            self.dashboardInterface.scanBtn.setEnabled(True)
            self._untrack(self.semantic_worker)

    # ── AI ADVISOR ────────────────────────────────────────────────────
    def on_advisor_finished(self):
        try:
            if not hasattr(self.advisor_worker, "result_data"):
                return
            recs, plans = self.advisor_worker.result_data
            self.advisorInterface.display_advice(recs)
            self.plannerInterface.display_plans(plans)
            self.terminal.append_log(
                "AI Advisor & Autonomous Planner analysis complete."
            )

            # Feed advisor results into the persistent Co-Pilot state
            self.copilot.state.advisor_recommendations = recs
            self.copilot.state.optimization_plans = plans

            self.dashboardInterface.status_finish(
                "Scan & Analysis Complete", success=True
            )
        except Exception:
            self.terminal.append_log(f"Advisor UI Error: {traceback.format_exc()}")
            self.dashboardInterface.status_finish("Analysis error", success=False)
        finally:
            self._untrack(self.advisor_worker)

    # ── CLEANUP ───────────────────────────────────────────────────────
    def start_clean(self, targets):
        if self._is_running(self.clean_worker):
            self.terminal.append_log("Cleanup is already running.")
            return

        self.terminal.append_log("Starting Safe Cleanup...")
        self.dashboardInterface.status_start("Cleaning Storage...")

        self.clean_worker = CleanWorker(targets, parent=self)
        self._track(self.clean_worker)
        self.clean_worker.log.connect(self.terminal.append_log, Qt.QueuedConnection)
        self.clean_worker.progress.connect(
            self.dashboardInterface.status_update, Qt.QueuedConnection
        )
        self.clean_worker.done.connect(self.on_clean_finished, Qt.QueuedConnection)
        self.clean_worker.error.connect(
            lambda e: self._on_worker_error("CleanWorker", e), Qt.QueuedConnection
        )
        self.clean_worker.start()

    def on_clean_finished(self):
        try:
            if not hasattr(self.clean_worker, "result_data"):
                return
            success, msg = self.clean_worker.result_data
            if success:
                self.terminal.append_log(f"[SUCCESS] {msg}")
                self.dashboardInterface.status_finish(msg, success=True)
            else:
                self.terminal.append_log(f"[ERROR] {msg}")
                self.dashboardInterface.status_finish(msg, success=False)

            # Feed clean result into the persistent Co-Pilot state
            self.copilot.state.last_clean_result = {
                "success": success,
                "message": msg,
                "timestamp": time.time(),
            }

            # Clearly tell user cleaning is finished before rescanning
            self.terminal.append_log(
                "Cleanup finished. Starting fresh scan to update results..."
            )
            self.start_scan()
        except Exception:
            self.terminal.append_log(f"Clean UI Error: {traceback.format_exc()}")
        finally:
            self._untrack(self.clean_worker)

    # ── CHAT ──────────────────────────────────────────────────────────
    def start_chat_query(self, query: str):
        if self._is_running(self.chat_worker):
            self.chatInterface.add_message(
                "Please wait for the current thought process to finish.", is_user=False
            )
            return

        # Keep settings fresh for every query
        self.copilot.state.settings = app_settings.get_all()

        self.chat_worker = ChatWorker(query, self.copilot, parent=self)
        self._track(self.chat_worker)
        self.chat_worker.done.connect(self.on_chat_finished, Qt.QueuedConnection)
        self.chat_worker.error.connect(
            lambda e: self._on_worker_error("ChatWorker", e), Qt.QueuedConnection
        )
        self.chat_worker.start()

    def on_chat_finished(self):
        try:
            if not hasattr(self.chat_worker, "result_data"):
                return
            response = self.chat_worker.result_data[0]  # CopilotResponse

            # Hide typing indicator
            self.chatInterface.hide_typing()

            self.chatInterface.add_message(
                response.text,
                is_user=False,
                suggestions=response.suggestions if response.suggestions else None,
                action=response.action if response.action else None,
                interaction_id=getattr(response, "interaction_id", None),
            )
        except Exception:
            self.chatInterface.hide_typing()
            self.chatInterface.add_message(
                f"Error: {traceback.format_exc()}", is_user=False
            )
        finally:
            self._untrack(self.chat_worker)

    def on_copilot_feedback(self, interaction_id: str, rating: int):
        """Handle feedback from the chat UI's FeedbackBar."""
        try:
            if self.copilot_memory:
                self.copilot_memory.log_feedback(
                    interaction_id, rating, feedback_text=""
                )
                self.terminal.append_log(
                    f"[Copilot] Feedback recorded: {'+1' if rating > 0 else '-1'} "
                    f"for interaction {interaction_id[:8]}..."
                )
        except Exception as e:
            self.terminal.append_log(f"[Copilot] Feedback error: {e}")

    # ── COPILOT ACTION DISPATCH ───────────────────────────────────────
    def execute_copilot_action(self, action_name: str, params: dict):
        """
        Dispatches an action requested by the AI Co-Pilot to the real
        application feature.
        """
        try:
            if action_name == "scan":
                self.start_scan()
                self.chatInterface.add_message("Storage scan initiated.", is_user=False)

            elif action_name == "clean":
                targets = getattr(self, "last_scan_results", None)
                if targets:
                    self.start_clean(targets)
                    self.chatInterface.add_message(
                        "Cleanup started. I'll send files to the Recycle Bin for safety.",
                        is_user=False,
                    )
                else:
                    self.chatInterface.add_message(
                        "No scan data available yet. Let me run a scan first.",
                        is_user=False,
                    )
                    self.start_scan()

            elif action_name == "health_check":
                self.start_health()
                self.chatInterface.add_message(
                    "System health check started (SFC & DISM). This may take several minutes.",
                    is_user=False,
                )

            elif action_name == "navigate":
                tab = params.get("tab", "")
                interface_map = {
                    "dashboard": self.dashboardInterface,
                    "cleanup": self.cleanupInterface,
                    "relocation": self.relocationInterface,
                    "health": self.healthInterface,
                    "advisor": self.advisorInterface,
                    "planner": self.plannerInterface,
                    "copilot": self.chatInterface,
                    "timeline": self.timelineInterface,
                    "settings": self.settingsInterface,
                }
                target = interface_map.get(tab)
                if target:
                    self.switchTo(target)
                else:
                    self.chatInterface.add_message(
                        f"I couldn't find a tab called '{tab}'.", is_user=False
                    )

            elif action_name == "change_theme":
                theme_str = params.get("theme", "dark")
                theme_manager.set_theme(theme_str)
                app_settings.save_settings({"theme": theme_str})
                self.copilot.state.settings = app_settings.get_all()
                self.chatInterface.add_message(
                    f"Theme changed to **{theme_str.title()}**.", is_user=False
                )

            elif action_name == "change_setting":
                key = params.get("key", "")
                value = params.get("value")
                if key:
                    app_settings.save_settings({key: value})
                    self.copilot.state.settings = app_settings.get_all()
                    self._apply_settings()
                    display = key.replace("_", " ").title()
                    self.chatInterface.add_message(
                        f"Setting **{display}** updated to **{value}**.",
                        is_user=False,
                    )
                else:
                    self.chatInterface.add_message(
                        "I couldn't determine which setting to change.",
                        is_user=False,
                    )

            else:
                self.chatInterface.add_message(
                    f"I don't know how to execute action '{action_name}' yet.",
                    is_user=False,
                )

        except Exception as e:
            self.chatInterface.add_message(
                f"Error executing action: {e}", is_user=False
            )
            self.terminal.append_log(
                f"[Copilot Action Error] {action_name}: {traceback.format_exc()}"
            )

    # ── RELOCATION ────────────────────────────────────────────────────
    def start_relocation(self, module_name, target_drive):
        if self._is_running(self.relocation_worker):
            self.terminal.append_log("A relocation task is already in progress.")
            return

        self.terminal.append_log(
            f"Starting Relocation: {module_name} -> {target_drive}"
        )
        self.dashboardInterface.status_start(f"Relocating {module_name}...")

        relocator = StorageRelocator()
        source_path = ""
        for name, path in relocator.relocatable_targets.items():
            if name == module_name:
                source_path = path

        if not source_path:
            self.terminal.append_log("[FAIL] Unknown relocation target.")
            return

        self.relocation_worker = RelocationWorker(
            source_path, target_drive, module_name, parent=self
        )
        self._track(self.relocation_worker)
        self.relocation_worker.log.connect(
            self.terminal.append_log, Qt.QueuedConnection
        )
        self.relocation_worker.done.connect(
            lambda: self._on_relocation_done(self.relocation_worker),
            Qt.QueuedConnection,
        )
        self.relocation_worker.error.connect(
            lambda e: self._on_worker_error("RelocationWorker", e), Qt.QueuedConnection
        )
        self.relocation_worker.start()

    def start_rollback(self, module_name):
        if self._is_running(self.rollback_worker):
            self.terminal.append_log("A rollback task is already in progress.")
            return

        self.terminal.append_log(f"Starting Rollback of Symlinks: {module_name}")
        self.dashboardInterface.status_start(f"Rolling Back {module_name}...")

        self.rollback_worker = RollbackWorker(module_name, parent=self)
        self._track(self.rollback_worker)
        self.rollback_worker.log.connect(self.terminal.append_log, Qt.QueuedConnection)
        self.rollback_worker.done.connect(
            lambda: self._on_relocation_done(self.rollback_worker), Qt.QueuedConnection
        )
        self.rollback_worker.error.connect(
            lambda e: self._on_worker_error("RollbackWorker", e), Qt.QueuedConnection
        )
        self.rollback_worker.start()

    def _on_relocation_done(self, worker_instance):
        try:
            if not hasattr(worker_instance, "result_data"):
                return
            success, msg = worker_instance.result_data
            if success:
                self.terminal.append_log(f"[OK] Task completed: {msg}")
                self.dashboardInterface.status_finish(msg, success=True)
            else:
                self.terminal.append_log(f"[FAIL] Task aborted: {msg}")
                self.dashboardInterface.status_finish(msg, success=False)
            self.start_scan()
        except Exception:
            self.terminal.append_log(f"Relocation UI Error: {traceback.format_exc()}")
        finally:
            self._untrack(worker_instance)

    # ── HEALTH CHECK ──────────────────────────────────────────────────
    def start_health(self):
        if self._is_running(self.health_worker):
            self.terminal.append_log("System Health Check is already running.")
            return

        self.terminal.append_log("Starting Health Check (SFC & DISM)...")
        self.dashboardInterface.status_start("Running Health Check (SFC & DISM)...")

        self.health_worker = HealthWorker()
        self._track(self.health_worker)
        self.health_worker.log.connect(self.terminal.append_log, Qt.QueuedConnection)
        self.health_worker.done.connect(self.on_health_finished, Qt.QueuedConnection)
        self.health_worker.error.connect(
            lambda e: self._on_worker_error("HealthWorker", e), Qt.QueuedConnection
        )
        self.health_worker.start()

    def on_health_finished(self):
        try:
            self.terminal.append_log("Health Check completed.")
            self.healthInterface.reset_ui()
            self.dashboardInterface.status_finish("Health Check Complete", success=True)
        except Exception:
            self.terminal.append_log(f"Health UI Error: {traceback.format_exc()}")
            self.dashboardInterface.status_finish("Health check error", success=False)
        finally:
            self._untrack(self.health_worker)

    # ── PLAN EXECUTION ────────────────────────────────────────────────
    def start_plan_execution(self, plan: OptimizationPlan):
        self.terminal.append_log(f"--- Executing Plan: {plan.title} ---")
        self.dashboardInterface.status_start(f"Executing Plan: {plan.title}")

        for step in plan.steps:
            self.terminal.append_log(f"Step: {step.description}")
            if step.action == "relocate":
                self.start_relocation(step.target, "D:")
            elif step.action == "delete":
                mini_target = {
                    "Plan Item": {"path": step.target, "size": 1, "exists": True}
                }
                self.start_clean(mini_target)

        try:
            AppleToast.success(
                "Plan Execution Started",
                f"The optimization plan '{plan.title}' is being executed.",
                parent=self,
            )
        except Exception:
            pass
