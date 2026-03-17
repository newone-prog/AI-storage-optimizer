import sys
import os
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

app = QApplication(sys.argv)
from gui.fluent_app import AdvisorWorker

mock_scan = {
    "NPM Cache": {"exists": True, "path": "C:\\temp\\npm", "size": 500 * 1024**2},
    "Temp Dummy": {"exists": True, "path": "C:\\temp\\dummy", "size": 200 * 1024**2},
}
mock_adv = {"Node Dev": {"exists": True, "size": 1200 * 1024**2}}
mock_anomalies = [{"score": 0.9, "reason": "Super rapid growth", "path": "C:\\weird"}]

worker = AdvisorWorker(mock_scan, mock_adv, [], mock_anomalies, [], "general")
worker.run()  # Synchronous
recs, plans = worker.result_data
print(f"Recommendations: {recs}")
print(f"Plans: {plans}")
