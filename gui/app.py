import tkinter as tk
import customtkinter as ctk
import threading
from core.scanner import StorageScanner
from core.cleaner import StorageCleaner
from core.health import SystemHealth
from utils.logger import get_logger

logger = get_logger("GUI")

class StorageOptimizerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("Windows Storage Optimizer (Safe Mode)")
        self.geometry("900x600")
        
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        
        self.scanner = StorageScanner()
        self.scan_results = {}
        
        self._build_ui()
        logger.info("GUI initialized.")
        
    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Sidebar
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)
        
        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="Storage\nOptimizer", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))
        
        self.btn_scan = ctk.CTkButton(self.sidebar_frame, text="Scan Storage", command=self.run_scan_thread)
        self.btn_scan.grid(row=1, column=0, padx=20, pady=10)
        
        self.btn_preview = ctk.CTkButton(self.sidebar_frame, text="Preview Cleanup", state="disabled", command=self.preview_cleanup)
        self.btn_preview.grid(row=2, column=0, padx=20, pady=10)
        
        self.btn_clean = ctk.CTkButton(self.sidebar_frame, text="Clean Safely", state="disabled", fg_color="red", hover_color="darkred", command=self.run_clean_thread)
        self.btn_clean.grid(row=3, column=0, padx=20, pady=10)
        
        self.btn_health = ctk.CTkButton(self.sidebar_frame, text="System Health Check", command=self.run_health_thread)
        self.btn_health.grid(row=4, column=0, padx=20, pady=10)
        
        # Main Info Area
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_rowconfigure(1, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)
        
        # Top status
        self.status_label = ctk.CTkLabel(self.main_frame, text="Ready. Click 'Scan Storage' to begin.", font=ctk.CTkFont(size=16))
        self.status_label.grid(row=0, column=0, padx=20, pady=20, sticky="nw")
        
        self.progress_bar = ctk.CTkProgressBar(self.main_frame)
        self.progress_bar.grid(row=0, column=0, padx=20, pady=60, sticky="ew")
        self.progress_bar.set(0)
        
        # Textbox for logs/results
        self.textbox = ctk.CTkTextbox(self.main_frame, width=600, height=400)
        self.textbox.grid(row=1, column=0, padx=20, pady=20, sticky="nsew")
        self.textbox.insert("0.0", "--- Diagnostic & Action Log ---\n\n")

    def _log_ui(self, msg):
        self.textbox.insert("end", msg + "\n")
        self.textbox.see("end")
        
    def run_scan_thread(self):
        self.btn_scan.configure(state="disabled")
        self.btn_preview.configure(state="disabled")
        self.btn_clean.configure(state="disabled")
        self.status_label.configure(text="Scanning drives safely...")
        self.progress_bar.set(0)
        self.progress_bar.start()
        
        thread = threading.Thread(target=self._scan_process)
        thread.start()

    def _scan_process(self):
        try:
            results, total_bytes = self.scanner.scan()
            self.scan_results = results
            self._log_ui(f"Scan Complete. Total potentially freeable: {total_bytes / (1024**3):.2f} GB")
            for name, data in results.items():
                size_mb = data["size"] / (1024**2)
                if data["exists"]:
                    self._log_ui(f"[+] {name}: {size_mb:.2f} MB, {data['files']} files found.")
                else:
                    self._log_ui(f"[-] {name}: Directory not found or skipped.")
            
            # Re-enable buttons
            self.status_label.configure(text="Scan Complete. Select next action.")
            self.btn_scan.configure(state="normal")
            self.btn_preview.configure(state="normal")
            self.btn_clean.configure(state="normal")
        except Exception as e:
            self._log_ui(f"Error during scan: {e}")
            self.status_label.configure(text="Scan encountered an error.")
            self.btn_scan.configure(state="normal")
        finally:
            self.progress_bar.stop()
            self.progress_bar.set(1)

    def preview_cleanup(self):
        self._log_ui("\n--- PREVIEW DRY RUN ---")
        cleaner = StorageCleaner(self.scan_results)
        res = cleaner.clean(dry_run=True)
        freed = res["freed_space"] / (1024**3)
        self._log_ui(f"Estimated Space Freed: {freed:.2f} GB")
        self._log_ui(f"Estimated Files Removed: {res['cleaned_files']}")
        self._log_ui("-----------------------")

    def run_clean_thread(self):
        # Setup dialog for confirmation
        dialog = ctk.CTkInputDialog(text="Type 'YES' to confirm you want to permanently delete these cache files.", title="Confirm Safe Clean")
        val = dialog.get_input()
        if val == "YES":
            self.btn_scan.configure(state="disabled")
            self.btn_preview.configure(state="disabled")
            self.btn_clean.configure(state="disabled")
            self.status_label.configure(text="Cleaning system caches...")
            self.progress_bar.set(0)
            self.progress_bar.start()
            
            thread = threading.Thread(target=self._clean_process)
            thread.start()
        else:
            self._log_ui("Clean operation cancelled by user.")

    def _clean_process(self):
        try:
            cleaner = StorageCleaner(self.scan_results)
            self._log_ui("Attempting to create System Restore Point before cleanup...")
            success = cleaner.create_restore_point("Automatic Safe Cleanup Checkpoint")
            if success:
                self._log_ui("[OK] Restore point created successfully.")
            else:
                self._log_ui("[WARN] Failed to create restore point. Check Admin privileges.")
                
            self._log_ui("Executing file removal...")
            res = cleaner.clean(dry_run=False)
            freed = res["freed_space"] / (1024**3)
            
            self._log_ui(f"--- CLEANUP COMPLETE ---")
            self._log_ui(f"Actually Freed: {freed:.2f} GB")
            self._log_ui(f"Removed Items: {res['cleaned_files']}")
            
            if freed < 10.0:
                self._log_ui("\n[INFO] Target was > 10GB. Could not reach target with safe defaults.")
                self._log_ui("Consider running 'System Health Check' or manually uninstalling large games/apps.")
                
            self.status_label.configure(text=f"Cleanup finished. Freed {freed:.2f} GB.")
            
        except Exception as e:
            self._log_ui(f"Error during cleanup: {e}")
            self.status_label.configure(text="Error occurred during cleanup.")
        finally:
            self.btn_scan.configure(state="normal")
            self.progress_bar.stop()
            self.progress_bar.set(1)
            # Re-run scan to update stats
            self.run_scan_thread()

    def run_health_thread(self):
        dialog = ctk.CTkInputDialog(text="This may take up to 30 mins and requires Admin rights. Type 'YES' to proceed.", title="Run System Health Check")
        val = dialog.get_input()
        if val == "YES":
            self.status_label.configure(text="Running System Health Checks...")
            self.progress_bar.set(0)
            self.progress_bar.start()
            thread = threading.Thread(target=self._health_process)
            thread.start()
        else:
            self._log_ui("Health check cancelled.")

    def _health_process(self):
        self._log_ui("\n--- Running System File Checker (SFC) ---")
        code_sfc = SystemHealth.run_sfc()
        if code_sfc == 0:
            self._log_ui("[OK] SFC: No integrity violations found.")
        else:
            self._log_ui("[WARN] SFC found issues or required elevation.")
            
        self._log_ui("\n--- Running Deployment Image Servicing (DISM) ---")
        code_dism = SystemHealth.run_dism()
        if code_dism == 0:
            self._log_ui("[OK] DISM: Component store is healthy.")
        else:
            self._log_ui("[WARN] DISM encountered an issue or required elevation.")
            
        self.status_label.configure(text="Health Check Complete.")
        self.progress_bar.stop()
        self.progress_bar.set(1)

if __name__ == "__main__":
    app = StorageOptimizerApp()
    app.mainloop()
