from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout
from PySide6.QtCore import QSize
from nexus_osint.views.console import ConsoleManager

class TerminalWindow(QMainWindow):
    """
    A dedicated window for the embedded console, useful for detached terminal view.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("NexusOSINT - Integrated Terminal")
        self.resize(800, 600)
        
        self.console_manager = ConsoleManager()
        self.setCentralWidget(self.console_manager)
        
        # Set a minimum size for usability
        self.setMinimumSize(400, 300)
