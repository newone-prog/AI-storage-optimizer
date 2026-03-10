import sys
import os
from PySide6.QtWidgets import QApplication

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

app = QApplication(sys.argv)
from gui.fluent_app import MainWindow

try:
    window = MainWindow()
    print("MainWindow created successfully!")
except Exception as e:
    import traceback
    traceback.print_exc()
