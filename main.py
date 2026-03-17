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


def is_frozen():
    """Check if running as a PyInstaller bundle."""
    return getattr(sys, "frozen", False)


def hide_console_window():
    """
    Hide the console window that opens alongside the GUI.
    Works for both development (python main.py) and when
    re-launched via ShellExecuteW for admin elevation.
    """
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            SW_HIDE = 0
            ctypes.windll.user32.ShowWindow(hwnd, SW_HIDE)
    except Exception:
        pass


# Ensure the script runs in its own directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

try:
    # When running as a frozen .exe, the UAC manifest already handles elevation
    # (uac_admin=True in the .spec file). Only do manual elevation when running
    # as a plain .py script during development.
    if not is_admin() and not is_frozen():
        print("Requesting administrator privileges...")
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        sys.exit()

    # Hide the console window -- all output goes to the in-app terminal now
    hide_console_window()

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
