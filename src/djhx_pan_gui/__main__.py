import sys

from PySide6.QtWidgets import QApplication

from . import MainWindow
from .log_config import init_log_config

init_log_config()
app = QApplication(sys.argv)
window = MainWindow()
window.resize(800, 600)
window.show()
sys.exit(app.exec())