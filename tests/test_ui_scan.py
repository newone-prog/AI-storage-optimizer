import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from gui.fluent_app import MainWindow

def run_test():
    app = QApplication(sys.argv)
    window = MainWindow()
    
    QTimer.singleShot(1000, lambda: window.start_scan())

    def print_terminal_log():
        log_text = window.terminal.textEdit.toPlainText()
        print("====== TERMINAL LOG ======")
        print(log_text)
        print("==========================")
        app.quit()

    QTimer.singleShot(45000, print_terminal_log)
    app.exec()

if __name__ == "__main__":
    run_test()
