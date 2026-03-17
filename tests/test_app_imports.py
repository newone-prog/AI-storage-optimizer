import sys
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

print("1. Creating app")
app = QApplication(sys.argv)
print("2. App created")

# Ensure project root is in path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

print("3. Importing MainWindow")
from gui.fluent_app import MainWindow

print("4. MainWindow imported")

print("5. Creating window")
window = MainWindow()
print("6. Window created")

sys.exit(0)
