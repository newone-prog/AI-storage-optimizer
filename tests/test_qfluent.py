import sys
from PySide6.QtWidgets import QApplication
from qfluentwidgets import FluentWindow, FluentIcon
from gui.views.planner_interface import PlannerInterface

app = QApplication(sys.argv)
win = FluentWindow()
interface = PlannerInterface(win)
print("ObjectName before:", interface.objectName())
win.addSubInterface(interface, FluentIcon.LAYOUT, 'Planner')
print("Added successfully!")
