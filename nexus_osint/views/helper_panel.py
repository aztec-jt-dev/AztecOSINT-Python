from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QTextEdit, QScrollArea, QFrame, QLineEdit, QGroupBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QClipboard, QGuiApplication

from nexus_osint.core.plugin import PluginManifest

class HelperPanel(QWidget):
    """
    Side panel displaying tool help, context variables, and execution options.
    """
    run_tool_requested = Signal(str, str, str, str)  # tool_name, target, mode, args

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_plugin = None
        self.context_data = {}
        self.init_ui()

    def init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 10, 10, 10)
        self.layout.setSpacing(10)

        # Header
        self.header = QLabel("Tool Helper")
        self.header.setStyleSheet("font-size: 16px; font-weight: bold; color: #38bdf8;")
        self.layout.addWidget(self.header)

        # Context Variables
        self.create_context_section()

        # Quick Commands
        self.create_commands_section()

        # Full Help
        self.create_help_section()

        # Execution Controls
        self.create_execution_controls()

        # Start hidden/empty
        self.setVisible(False)

    def create_context_section(self):
        group = QGroupBox("Context Variables")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; } QGroupBox::title { color: #94a3b8; }")
        layout = QVBoxLayout(group)
        
        self.context_label = QLabel("No active case context")
        self.context_label.setStyleSheet("color: #cbd5e1; font-style: italic;")
        self.context_label.setWordWrap(True)
        layout.addWidget(self.context_label)
        
        self.layout.addWidget(group)

    def create_commands_section(self):
        group = QGroupBox("Quick Commands")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; } QGroupBox::title { color: #94a3b8; }")
        layout = QVBoxLayout(group)
        
        self.commands_area = QWidget()
        self.commands_layout = QVBoxLayout(self.commands_area)
        self.commands_layout.setContentsMargins(0, 0, 0, 0)
        
        scroll = QScrollArea()
        scroll.setWidget(self.commands_area)
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(150)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        layout.addWidget(scroll)
        self.layout.addWidget(group)

    def create_help_section(self):
        group = QGroupBox("Full Help")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; } QGroupBox::title { color: #94a3b8; }")
        layout = QVBoxLayout(group)
        
        # Search bar
        self.help_search = QLineEdit()
        self.help_search.setPlaceholderText("Search help...")
        self.help_search.textChanged.connect(self.filter_help)
        layout.addWidget(self.help_search)
        
        self.help_text = QTextEdit()
        self.help_text.setReadOnly(True)
        self.help_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        layout.addWidget(self.help_text)
        
        self.layout.addWidget(group)

    def create_execution_controls(self):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.btn_kitty = QPushButton("Run in Kitty")
        self.btn_kitty.setStyleSheet("background-color: #0ea5e9; color: white; padding: 8px; border-radius: 4px;")
        self.btn_kitty.clicked.connect(lambda: self.emit_run("kitty"))
        
        self.btn_embedded = QPushButton("Run Embedded")
        self.btn_embedded.setStyleSheet("background-color: #334155; color: white; padding: 8px; border-radius: 4px;")
        self.btn_embedded.clicked.connect(lambda: self.emit_run("embedded"))
        
        layout.addWidget(self.btn_kitty)
        layout.addWidget(self.btn_embedded)
        
        self.layout.addWidget(container)

    def set_plugin(self, plugin: PluginManifest):
        self.current_plugin = plugin
        self.header.setText(f"{plugin.name} v{plugin.version}")
        self.setVisible(True)
        
        # Set help text
        if plugin.help_text:
            self.help_text.setText(plugin.help_text)
        else:
            self.help_text.setText(f"No help text available for {plugin.name}.\nTry checking 'man {plugin.command}' or '{plugin.command} --help'.")
            
        # Update commands
        self.update_commands_list()
        
        # Update buttons based on execution mode
        mode = getattr(plugin, 'execution_mode', 'both')
        self.btn_kitty.setVisible(mode in ['kitty', 'both'])
        self.btn_embedded.setVisible(mode in ['embedded', 'both'])

    def set_context(self, context: dict):
        self.context_data = context
        if not context:
            self.context_label.setText("No active case context")
        else:
            lines = []
            for k, v in context.items():
                if v:
                    lines.append(f"<b>{k}:</b> {v}")
            self.context_label.setText("<br>".join(lines))
        
        # Refresh commands with new context
        if self.current_plugin:
            self.update_commands_list()

    def update_commands_list(self):
        # Clear existing
        while self.commands_layout.count():
            item = self.commands_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
        # Default target
        target = self.context_data.get('primary_name', '{target}')
        
        commands = getattr(self.current_plugin, 'help_commands', [])
        if not commands:
            # Add default generic command
            commands = [{'pattern': f'{self.current_plugin.command} {target}', 'description': 'Default scan'}]
            
        for cmd in commands:
            pattern = cmd.get('pattern', '')
            desc = cmd.get('description', '')
            
            # Substitute target
            final_cmd = pattern.replace('{target}', target).replace('{command}', self.current_plugin.command)
            
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 2, 0, 2)
            
            lbl = QLabel(f"<b>{desc}:</b><br><code style='color:#a5f3fc'>{final_cmd}</code>")
            lbl.setWordWrap(True)
            
            btn_copy = QPushButton("📋")
            btn_copy.setFixedSize(30, 30)
            btn_copy.setToolTip("Copy to clipboard")
            btn_copy.clicked.connect(lambda c=final_cmd: QGuiApplication.clipboard().setText(c))
            
            row_layout.addWidget(lbl)
            row_layout.addWidget(btn_copy)
            
            self.commands_layout.addWidget(row)
            
        self.commands_layout.addStretch()

    def filter_help(self, text):
        if not text:
            cursor = self.help_text.textCursor()
            cursor.clearSelection()
            self.help_text.setTextCursor(cursor)
            return
            
        self.help_text.find(text)

    def emit_run(self, mode):
        if self.current_plugin:
            target = self.context_data.get('primary_name', '')
            self.run_tool_requested.emit(self.current_plugin.name, target, mode, "")
