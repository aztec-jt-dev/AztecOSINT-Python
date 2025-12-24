from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QGroupBox, QFormLayout, QLineEdit, QProgressBar, QMessageBox,
    QFrame, QGridLayout, QFileDialog
)
from PySide6.QtCore import Qt, Signal, QTimer
import json

class DatabasePage(QWidget):
    request_db_test = Signal(dict)
    request_db_init = Signal()
    request_db_reset = Signal()
    request_db_backup = Signal(str, str) # path, format
    request_db_stats = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        # Header
        header = QLabel("DATABASE MANAGEMENT")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(header)

        # 1. Connection & Status
        self.create_connection_section(layout)

        # 2. Statistics
        self.create_stats_section(layout)

        # 3. Operations (Init, Reset, Backup)
        self.create_operations_section(layout)
        
        layout.addStretch()

    def create_connection_section(self, parent_layout):
        group = QGroupBox("Connection Settings")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; font-weight: bold; } QGroupBox::title { color: #94a3b8; }")
        layout = QHBoxLayout(group)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Form
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        self.host_input = QLineEdit("aztecosint.lnvc8ed.mongodb.net")
        self.user_input = QLineEdit("aztecjt_db_user")
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.Password)
        self.pass_input.setPlaceholderText("••••••••")
        
        form.addRow("Cluster Host:", self.host_input)
        form.addRow("Username:", self.user_input)
        form.addRow("Password:", self.pass_input)
        
        # Actions
        actions_widget = QWidget()
        actions = QVBoxLayout(actions_widget)
        
        btn_test = QPushButton("Test Connection")
        btn_test.setStyleSheet("background-color: #0ea5e9; color: white; padding: 8px;")
        btn_test.clicked.connect(self.emit_test_connection)
        
        self.status_label = QLabel("Status: Unknown")
        self.status_label.setStyleSheet("color: #94a3b8;")
        
        actions.addWidget(btn_test)
        actions.addWidget(self.status_label)
        actions.addStretch()
        
        layout.addWidget(form_widget, stretch=2)
        layout.addWidget(actions_widget, stretch=1)
        
        parent_layout.addWidget(group)

    def create_stats_section(self, parent_layout):
        group = QGroupBox("Database Statistics")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; font-weight: bold; } QGroupBox::title { color: #94a3b8; }")
        layout = QGridLayout(group)
        layout.setContentsMargins(20, 20, 20, 20)
        
        self.stat_labels = {}
        metrics = [
            ("Collections", "0"),
            ("Total Documents", "0"),
            ("Data Size", "0 MB"),
            ("Users", "0"),
            ("Cases", "0"),
            ("Entities", "0"),
            ("Schema Version", "1.0")
        ]
        
        for i, (label, val) in enumerate(metrics):
            lbl_title = QLabel(label)
            lbl_title.setStyleSheet("color: #94a3b8; font-size: 12px;")
            
            lbl_val = QLabel(val)
            lbl_val.setStyleSheet("color: #38bdf8; font-size: 20px; font-weight: bold;")
            self.stat_labels[label] = lbl_val
            
            row = i // 3
            col = i % 3
            
            container = QWidget()
            cl = QVBoxLayout(container)
            cl.addWidget(lbl_title)
            cl.addWidget(lbl_val)
            layout.addWidget(container, row, col)
            
        btn_refresh = QPushButton("Refresh Stats")
        btn_refresh.setFixedWidth(120)
        btn_refresh.clicked.connect(lambda: self.request_db_stats.emit())
        layout.addWidget(btn_refresh, 2, 2, alignment=Qt.AlignRight)
        
        parent_layout.addWidget(group)

    def create_operations_section(self, parent_layout):
        group = QGroupBox("Schema & Data Operations")
        group.setStyleSheet("QGroupBox { border: 1px solid #334155; margin-top: 10px; font-weight: bold; } QGroupBox::title { color: #94a3b8; }")
        layout = QHBoxLayout(group)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        
        # Initialize
        btn_init = QPushButton("Initialize / Seed")
        btn_init.setStyleSheet("background-color: #22c55e; color: white; padding: 15px; font-weight: bold;")
        btn_init.clicked.connect(self.emit_init)
        
        # Backup
        btn_backup = QPushButton("Export Backup")
        btn_backup.setStyleSheet("background-color: #f59e0b; color: white; padding: 15px; font-weight: bold;")
        btn_backup.clicked.connect(self.emit_backup)
        
        # Reset
        btn_reset = QPushButton("RESET DATABASE")
        btn_reset.setStyleSheet("background-color: #ef4444; color: white; padding: 15px; font-weight: bold;")
        btn_reset.clicked.connect(self.emit_reset)
        
        layout.addWidget(btn_init)
        layout.addWidget(btn_backup)
        layout.addWidget(btn_reset)
        
        parent_layout.addWidget(group)

    def emit_test_connection(self):
        self.status_label.setText("Status: Testing...")
        self.status_label.setStyleSheet("color: #fbbf24;") # Amber
        self.request_db_test.emit({
            "host": self.host_input.text(),
            "user": self.user_input.text(),
            "pass": self.pass_input.text()
        })

    def update_connection_status(self, success, message):
        if success:
            self.status_label.setText("Status: Connected ✓")
            self.status_label.setStyleSheet("color: #4ade80;") # Green
        else:
            self.status_label.setText(f"Status: Failed ({message})")
            self.status_label.setStyleSheet("color: #f87171;") # Red

    def update_stats(self, stats):
        # stats = {"collections": 5, "docs": 120, "size": 1024, "cases": 2, "entities": 50, "users": 1}
        self.stat_labels["Collections"].setText(str(stats.get("collections", 0)))
        self.stat_labels["Total Documents"].setText(str(stats.get("docs", 0)))
        size_mb = stats.get("size", 0) / (1024*1024)
        self.stat_labels["Data Size"].setText(f"{size_mb:.2f} MB")
        self.stat_labels["Cases"].setText(str(stats.get("cases", 0)))
        self.stat_labels["Entities"].setText(str(stats.get("entities", 0)))
        self.stat_labels["Users"].setText(str(stats.get("users", 0)))
        self.stat_labels["Schema Version"].setText(str(stats.get("schema_version", "1.0")))

    def emit_init(self):
        reply = QMessageBox.question(self, "Initialize Database", 
                                     "This will create collections and seed sample 'johndoe' data.\nContinue?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.request_db_init.emit()

    def emit_reset(self):
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(self, "RESET DATABASE", 
                                       "WARNING: THIS WILL DELETE ALL DATA!\n\nType 'DELETE ALL' to confirm:")
        if ok and text == "DELETE ALL":
            self.request_db_reset.emit()
        elif ok:
            QMessageBox.warning(self, "Cancelled", "Incorrect confirmation text.")

    def emit_backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Backup", "backup.json", "JSON (*.json);;MongoDB Dump (*.gz)")
        if path:
            fmt = "json" if path.endswith(".json") else "mongodump"
            self.request_db_backup.emit(path, fmt)
