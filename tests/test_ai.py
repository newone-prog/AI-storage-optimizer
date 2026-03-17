import sys
import os
from PySide6.QtWidgets import QApplication
import traceback
import time

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

app = QApplication(sys.argv)
from gui.fluent_app import AdvisorWorker, ChatWorker

# Mock data
mock_scan = {
    "NPM Cache": {"exists": True, "path": "C:\\temp\\npm", "size": 500 * 1024**2},
    "Temp Dummy": {"exists": True, "path": "C:\\temp\\dummy", "size": 200 * 1024**2},
}
mock_adv = {"Node Dev": {"exists": True, "size": 1200 * 1024**2}}
mock_anomalies = [{"score": 0.9, "reason": "Super rapid growth", "path": "C:\\weird"}]


def test_advisor():
    print("Testing AdvisorWorker...")
    worker = AdvisorWorker(mock_scan, mock_adv, [], mock_anomalies, [], "general")
    worker.run()  # Synchronous
    if hasattr(worker, "result_data"):
        recs, plans = worker.result_data
        print(f"Advisor generated {len(recs)} recommendations and {len(plans)} plans.")
        for p in plans:
            print(f"- Plan: {p.title} ({len(p.steps)} steps)")
    else:
        print("Advisor failed!")


def test_chat():
    print("\nTesting ChatWorker (expect 1.5s delay)...")
    start = time.time()
    worker = ChatWorker("Why is my disk full?", mock_scan)
    worker.run()  # Synchronous
    duration = time.time() - start
    if hasattr(worker, "result_data"):
        print(f"Chat Worker replied in {duration:.2f}s: {worker.result_data[0]}")
    else:
        print("Chat failed!")


try:
    test_advisor()
    test_chat()
except Exception as e:
    traceback.print_exc()
