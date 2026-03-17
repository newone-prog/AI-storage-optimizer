import sys
from PySide6.QtCore import QCoreApplication
from gui.fluent_app import ScanWorker

def on_finished(*args):
    print(f"Scan Finished: {args}")
    sys.exit(0)

def on_error(msg):
    print(f"Scan Error: {msg}")
    sys.exit(1)

app = QCoreApplication(sys.argv)
worker = ScanWorker()
worker.finished.connect(on_finished)
worker.error.connect(on_error)
worker.start()
app.exec()
