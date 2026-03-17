import sys
import os
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

app = QApplication(sys.argv)
from gui.fluent_app import ScanWorker
import traceback


def test_scan():
    worker = ScanWorker()
    print("Testing ScanWorker...")
    worker.run()  # Run synchronously for testing
    if hasattr(worker, "result_data"):
        print("Scan finished successfully!")
    else:
        print("Scan failed to produce result!")


try:
    test_scan()
except Exception as e:
    traceback.print_exc()

import core.app_settings
import core.scanner
import core.cleaner
