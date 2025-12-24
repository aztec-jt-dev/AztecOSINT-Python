from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTabWidget, QTextEdit, 
                               QPushButton, QHBoxLayout, QLabel)
from PySide6.QtCore import QProcess, Qt, Signal, QByteArray, QObject
from PySide6.QtGui import QFont, QColor, QTextCursor
from typing import List, Optional, Dict

import html
import os

class ConsoleSession(QWidget):
    """
    Represents a single tab in the embedded terminal.
    Runs a QProcess and displays output.
    """
    finished = Signal(int, QProcess.ExitStatus)
    ask_cerebro_requested = Signal(str)
    
    def __init__(self, command: str, args: List[str], parent: Optional[QWidget] = None, env: Optional[Dict[str, str]] = None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        # Toolbar
        self.toolbar = QWidget()
        self.toolbar_layout = QHBoxLayout(self.toolbar)
        self.toolbar_layout.setContentsMargins(5, 5, 5, 5)
        
        self.btn_ask_cerebro = QPushButton("Ask Cerebro")
        self.btn_ask_cerebro.setStyleSheet("background-color: #8b5cf6; color: white; padding: 5px 10px; border-radius: 4px;")
        self.btn_ask_cerebro.clicked.connect(self.on_ask_cerebro)
        
        self.toolbar_layout.addStretch()
        self.toolbar_layout.addWidget(self.btn_ask_cerebro)
        
        self.layout.addWidget(self.toolbar)
        
        self.output_area = QTextEdit()
        self.output_area.setReadOnly(True)
        # Modern dark theme for console output
        self.output_area.setStyleSheet(
            """
            QTextEdit {
                background-color: #0f172a; 
                color: #a7f3d0; /* Light green */
                font-family: 'Consolas', 'Monospace'; 
                font-size: 10pt;
                border: none;
                padding: 10px;
                border-radius: 6px;
            }
        """
        )
        self.layout.addWidget(self.output_area)
        
        self.process = QProcess(self)
        
        # Apply Environment (Proxy support)
        if env:
            q_env = self.process.processEnvironment()
            for key, val in env.items():
                q_env.insert(key, val)
            self.process.setProcessEnvironment(q_env)

        self.process.readyReadStandardOutput.connect(self.read_stdout)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.finished.connect(self.on_finished)
        
        self.command_str = f"{command} {' '.join(args)}"
        self.append_text(f"> Starting: {self.command_str}\n", "#eab308") 
        
        # Start the process
        try:
            self.process.start(command, args)
        except Exception as e:
            self.append_text(f"[ERROR] Failed to start process: {e}\n", "#f87171") 

    def read_stdout(self) -> None: 
        """Reads and displays stdout."""
        data = self.process.readAllStandardOutput().data().decode('utf-8', errors='replace')
        self.append_text(data)

    def read_stderr(self) -> None:
        """Reads and displays stderr."""
        data = self.process.readAllStandardError().data().decode('utf-8', errors='replace')
        self.append_text(data, "#f87171") # Red for error

    def append_text(self, text: str, color: str = "#a7f3d0") -> None: # Default light green
        """Appends text to the output area with optional color."""
        cursor = self.output_area.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        
        clean_text = html.escape(text).replace("\n", "<br>")
        html_msg = f"<span style='color:{color}'>{clean_text}</span>"
            
        cursor.insertHtml(html_msg)
        self.output_area.ensureCursorVisible()

    def on_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        status_text = "Success" if exit_code == 0 else f"Failed (Code: {exit_code})"
        color = "#a7f3d0" if exit_code == 0 else "#f87171"
        self.append_text(f"\n> Process finished: {status_text}\n", color)
        self.finished.emit(exit_code, exit_status)

    def on_ask_cerebro(self):
        """Emits signal with current output content."""
        content = self.output_area.toPlainText()
        self.ask_cerebro_requested.emit(content)

class ConsoleManager(QWidget):
    """
    Manages multiple ConsoleSessions in a TabWidget.
    """
    ask_cerebro_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0,0,0,0)
        
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        # Style the tab bar for consistency
        self.tabs.setStyleSheet(
            """
            QTabWidget::pane { border: none; }
            QTabBar::tab { background: #1e293b; border: 1px solid #334155; padding: 8px 15px; margin-right: 2px; color: #94a3b8; border-top-left-radius: 6px; border-top-right-radius: 6px; }
            QTabBar::tab:selected { background: #38bdf8; color: #0f172a; font-weight: bold; }
            QTabBar::tab:hover { background: #334155; }
        """
        )
        self.layout.addWidget(self.tabs)
    
    def run_command(self, title: str, command: str, args: List[str], env: Optional[Dict[str, str]] = None) -> ConsoleSession:
        """
        Opens a new tab and runs the specified command.
        """
        session = ConsoleSession(command, args, env=env)
        # Forward signal
        session.ask_cerebro_requested.connect(self.ask_cerebro_requested.emit)
        
        index = self.tabs.addTab(session, title)
        self.tabs.setCurrentIndex(index)
        return session

    def close_tab(self, index: int) -> None:
        """Closes the tab at the given index, terminating the process if running."""
        widget = self.tabs.widget(index)
        if widget and isinstance(widget, ConsoleSession):
            if widget.process.state() == QProcess.Running:
                widget.process.terminate() # Try graceful termination
                widget.process.waitForFinished(3000) # Wait a bit
                if widget.process.state() == QProcess.Running:
                    widget.process.kill() # Force kill if still running
            self.tabs.removeTab(index)