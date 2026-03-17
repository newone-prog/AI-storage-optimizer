import sys
import os
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

app = QApplication(sys.argv)
from gui.fluent_app import MainWindow

try:
    window = MainWindow()
    print("MainWindow created successfully!")
except Exception as e:
    import traceback

    traceback.print_exc()
