from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, 
    QDialog, QFormLayout, QTextEdit, QMessageBox, QProgressBar
)
from PySide6.QtCore import Qt, Signal, QTimer
from nexus_osint.core.plugin import get_registry

class InstallDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Install Plugin")
        self.resize(500, 200)
        layout = QVBoxLayout(self)
        
        form = QFormLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://github.com/username/repo")
        self.branch_input = QLineEdit("main")
        
        form.addRow("Git URL:", self.url_input)
        form.addRow("Branch:", self.branch_input)
        
        layout.addLayout(form)
        
        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_install = QPushButton("Install")
        btn_install.clicked.connect(self.accept)
        
        btns.addStretch()
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_install)
        layout.addLayout(btns)

    def get_data(self):
        return self.url_input.text(), self.branch_input.text()

class PluginManagerPage(QWidget):
    request_install_plugin = Signal(str, str) # url, branch
    request_delete_plugin = Signal(str)
    request_update_plugin = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Header
        header = QWidget()
        hl = QHBoxLayout(header)
        hl.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Plugin Manager")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #f8fafc;")
        hl.addWidget(title)
        hl.addStretch()
        
        btn_install = QPushButton("+ Install Plugin")
        btn_install.setStyleSheet("background-color: #10b981; color: white; padding: 6px 12px; border-radius: 4px;")
        btn_install.clicked.connect(self.show_install_dialog)
        hl.addWidget(btn_install)
        
        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.refresh_list)
        hl.addWidget(btn_refresh)
        
        layout.addWidget(header)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Category", "Version", "Description", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        layout.addWidget(self.table)
        
        self.refresh_list()

    def refresh_list(self):
        registry = get_registry()
        plugins = registry.list_all()
        self.table.setRowCount(0)
        
        for p in plugins:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            self.table.setItem(row, 0, QTableWidgetItem(p.name))
            self.table.setItem(row, 1, QTableWidgetItem(p.category))
            self.table.setItem(row, 2, QTableWidgetItem(p.version))
            self.table.setItem(row, 3, QTableWidgetItem(p.description))
            
            # Actions
            action_widget = QWidget()
            h_layout = QHBoxLayout(action_widget)
            h_layout.setContentsMargins(2, 2, 2, 2)
            
            btn_update = QPushButton("Update")
            btn_update.setStyleSheet("background-color: #3b82f6; color: white; padding: 4px;")
            btn_update.clicked.connect(lambda ch, n=p.name: self.request_update_plugin.emit(n))
            
            btn_del = QPushButton("Delete")
            btn_del.setStyleSheet("background-color: #ef4444; color: white; padding: 4px;")
            btn_del.clicked.connect(lambda ch, n=p.name: self.delete_plugin(n))
            
            h_layout.addWidget(btn_update)
            h_layout.addWidget(btn_del)
            self.table.setCellWidget(row, 4, action_widget)

    def show_install_dialog(self):
        dlg = InstallDialog(self)
        if dlg.exec():
            url, branch = dlg.get_data()
            if url:
                self.request_install_plugin.emit(url, branch)

    def delete_plugin(self, name):
        reply = QMessageBox.question(self, "Delete Plugin", f"Are you sure you want to delete '{name}'?\nThis will remove files from disk.", 
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.request_delete_plugin.emit(name)
