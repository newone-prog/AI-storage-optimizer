import sys
import os
import ctypes
import traceback
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox


def log_crash(error_msg):
    with open("crash_report.txt", "a") as f:
        f.write(f"\n--- CRASH AT {os.getpid()} ---\n")
        f.write(error_msg)
        f.write("\n" + "-" * 30 + "\n")


def global_exception_handler(exctype, value, tb):
    error_info = "".join(traceback.format_exception(exctype, value, tb))
    print(error_info)
    log_crash(error_info)
    sys.exit(1)


sys.excepthook = global_exception_handler


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


# Ensure the script runs in its own directory, specifically for UAC 'runas' elevation
os.chdir(os.path.dirname(os.path.abspath(__file__)))

try:
    # Check and request Admin
    if not is_admin():
        print("Requesting administrator privileges...")
        # Add a flag to indicate we are trying to elevate
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        sys.exit()

    # Create the application BEFORE importing any GUI modules
    app = QApplication(sys.argv)

    # Ensure project root is in path
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

    # Initialize Apple theme before any widgets are constructed
    from gui.apple_theme import theme_manager

    theme_manager.set_theme("dark")

    from gui.fluent_app import MainWindow

    if __name__ == "__main__":
        # Create and show window
        window = MainWindow()
        window.show()

        sys.exit(app.exec())

except Exception:
    error_info = traceback.format_exc()
    print(error_info)
    log_crash(error_info)
    # Also try to show a message box if app exists
    try:
        if "app" in locals():
            QMessageBox.critical(
                None,
                "Startup Error",
                f"The application failed to start:\n\n{error_info}",
            )
    except:
        pass
    sys.exit(1)
