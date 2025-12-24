"""
Case Grid View - Main case management interface.

Features:
- Card grid layout
- Search and filter
- Sort options
- Create/edit/delete cases
- Load case into workspace
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                               QPushButton, QComboBox, QScrollArea, QLabel,
                               QDialog, QFormLayout, QTextEdit, QDialogButtonBox,
                               QMessageBox, QFrame, QSpinBox)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont

from datetime import datetime
from typing import List, Optional

from nexus_osint.models.case_schemas import (
    Case, CaseStatus, CaseType, CasePriority,
    CaseFilter, CaseSort, CaseSortField
)
from nexus_osint.views.widgets.case_card import CaseCard
from bson import ObjectId

import logging

logger = logging.getLogger(__name__)


class FlowLayout(QVBoxLayout):
    """Simple flow layout for case cards (simplified - would use proper FlowLayout in production)."""
    pass


class CreateCaseDialog(QDialog):
    """Dialog for creating/editing cases."""
    
    def __init__(self, parent=None, case: Optional[Case] = None):
        super().__init__(parent)
        self.case = case
        self.editing = case is not None
        
        self.setWindowTitle("Edit Case" if self.editing else "Create New Case")
        self.setMinimumWidth(500)
        self.setup_ui()
    
    def setup_ui(self):
        """Initialize dialog UI."""
        layout = QFormLayout(self)
        
        # Case name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter case name...")
        if self.case:
            self.name_input.setText(self.case.name)
        layout.addRow("Case Name*:", self.name_input)
        
        # Case type
        self.type_combo = QComboBox()
        self.type_combo.addItems([t.value for t in CaseType])
        if self.case:
            self.type_combo.setCurrentText(self.case.case_type.value)
        layout.addRow("Type:", self.type_combo)
        
        # Priority
        self.priority_spin = QSpinBox()
        self.priority_spin.setMinimum(1)
        self.priority_spin.setMaximum(5)
        self.priority_spin.setValue(self.case.priority.value if self.case else 3)
        layout.addRow("Priority (1-5):", self.priority_spin)
        
        # Status (only for editing)
        if self.editing:
            self.status_combo = QComboBox()
            self.status_combo.addItems([s.value for s in CaseStatus])
            if self.case:
                self.status_combo.setCurrentText(self.case.status.value)
            layout.addRow("Status:", self.status_combo)
        
        # Investigator
        self.investigator_input = QLineEdit()
        self.investigator_input.setText(self.case.investigator if self.case else "Unknown")
        layout.addRow("Investigator:", self.investigator_input)
        
        # Description
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(100)
        if self.case:
            self.description_input.setPlainText(self.case.description)
        layout.addRow("Description:", self.description_input)
        
        # Tags
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("tag1, tag2, tag3")
        if self.case and self.case.tags:
            self.tags_input.setText(", ".join(self.case.tags))
        layout.addRow("Tags:", self.tags_input)
        
        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def get_case_data(self) -> Case:
        """Get case data from form."""
        tags = [t.strip() for t in self.tags_input.text().split(",") if t.strip()]
        
        if self.case:
            # Update existing
            self.case.name = self.name_input.text()
            self.case.case_type = CaseType(self.type_combo.currentText())
            self.case.priority = CasePriority(self.priority_spin.value())
            self.case.investigator = self.investigator_input.text()
            self.case.description = self.description_input.toPlainText()
            self.case.tags = tags
            
            if hasattr(self, 'status_combo'):
                self.case.status = CaseStatus(self.status_combo.currentText())
            
            self.case.update_timestamp()
            
            return self.case
        else:
            # Create new
            return Case(
                name=self.name_input.text(),
                case_type=CaseType(self.type_combo.currentText()),
                priority=CasePriority(self.priority_spin.value()),
                investigator=self.investigator_input.text(),
                description=self.description_input.toPlainText(),
                tags=tags
            )


class CaseGridView(QWidget):
    """
    Main case management interface.
    
    Signals:
        case_selected: Emitted when case is opened (case_id)
        case_created: Emitted when new case is created (case_id)
        case_updated: Emitted when case is updated (case_id)
        case_deleted: Emitted when case is deleted (case_id)
    """
    
    case_selected = Signal(str)  # case_id
    case_created = Signal(str)  # case_id
    case_updated = Signal(str)  # case_id
    case_deleted = Signal(str)  # case_id
    
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.cases: List[Case] = []
        self.current_filter = CaseFilter()
        self.current_sort = CaseSort()
        
        self.setup_ui()
        
        # Load cases
        QTimer.singleShot(100, self.load_cases)
    
    def setup_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Header
        header = self._create_header()
        layout.addLayout(header)
        
        # Search and filters
        filter_bar = self._create_filter_bar()
        layout.addLayout(filter_bar)
        
        # Stats bar
        self.stats_label = QLabel("Loading...")
        self.stats_label.setStyleSheet("color: #64748b; font-size: 12px;")
        layout.addWidget(self.stats_label)
        
        # Case grid (scroll area)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.grid_container = QWidget()
        self.grid_layout = QVBoxLayout(self.grid_container)
        self.grid_layout.setSpacing(15)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        
        self.scroll_area.setWidget(self.grid_container)
        
        layout.addWidget(self.scroll_area, 1)
    
    def _create_header(self) -> QHBoxLayout:
        """Create header with title and modern action buttons."""
        header = QHBoxLayout()
        
        title = QLabel("📁 Case Management")
        font = QFont()
        font.setPointSize(18)
        font.setBold(True)
        title.setFont(font)
        title.setStyleSheet("color: #3b82f6;")
        header.addWidget(title)
        
        header.addStretch()
        
        # Modern action buttons with sleek styling
        button_style = """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #3b82f6, stop:1 #2563eb);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
                font-size: 13px;
                font-weight: 600;
                min-width: 100px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #2563eb, stop:1 #1d4ed8);
                transform: translateY(-1px);
            }
            QPushButton:pressed {
                background: #1e40af;
                transform: translateY(0px);
            }
            QPushButton:disabled {
                background: #334155;
                color: #64748b;
            }
        """
        
        delete_button_style = """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ef4444, stop:1 #dc2626);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
                font-size: 13px;
                font-weight: 600;
                min-width: 100px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #dc2626, stop:1 #b91c1c);
            }
            QPushButton:pressed {
                background: #991b1b;
            }
            QPushButton:disabled {
                background: #334155;
                color: #64748b;
            }
        """
        
        # ADD button
        self.btn_add = QPushButton("➕ ADD")
        self.btn_add.setStyleSheet(button_style)
        self.btn_add.setCursor(Qt.PointingHandCursor)
        self.btn_add.clicked.connect(self.create_new_case)
        self.btn_add.setToolTip("Create a new case")
        header.addWidget(self.btn_add)
        
        # LOAD button
        self.btn_load = QPushButton("📂 LOAD")
        self.btn_load.setStyleSheet(button_style)
        self.btn_load.setCursor(Qt.PointingHandCursor)
        self.btn_load.clicked.connect(self._quick_load_case)
        self.btn_load.setToolTip("Quick load selected case")
        self.btn_load.setEnabled(False)  # Enabled when case selected
        header.addWidget(self.btn_load)
        
        # RENAME button
        self.btn_rename = QPushButton("✏️ RENAME")
        self.btn_rename.setStyleSheet(button_style)
        self.btn_rename.setCursor(Qt.PointingHandCursor)
        self.btn_rename.clicked.connect(self._rename_case)
        self.btn_rename.setToolTip("Rename selected case")
        self.btn_rename.setEnabled(False)  # Enabled when case selected
        header.addWidget(self.btn_rename)
        
        # DELETE button (red gradient)
        self.btn_delete = QPushButton("🗑️ DELETE")
        self.btn_delete.setStyleSheet(delete_button_style)
        self.btn_delete.setCursor(Qt.PointingHandCursor)
        self.btn_delete.clicked.connect(self._delete_selected_case)
        self.btn_delete.setToolTip("Delete selected case")
        self.btn_delete.setEnabled(False)  # Enabled when case selected
        header.addWidget(self.btn_delete)
        
        # Track selected case for button states
        self.selected_case_id = None
        
        return header
    
    def _create_filter_bar(self) -> QHBoxLayout:
        """Create search and filter controls."""
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)
        
        # Search
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search cases...")
        self.search_input.textChanged.connect(self.on_search_changed)
        self.search_input.setFixedWidth(300)
        filter_bar.addWidget(self.search_input)
        
        # Status filter
        filter_bar.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Active", "On Hold", "Completed", "Archived"])
        self.status_filter.currentTextChanged.connect(self.on_filter_changed)
        filter_bar.addWidget(self.status_filter)
        
        # Sort
        filter_bar.addWidget(QLabel("Sort:"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Recent", "Name", "Priority", "Created"])
        self.sort_combo.currentTextChanged.connect(self.on_sort_changed)
        filter_bar.addWidget(self.sort_combo)
        
        filter_bar.addStretch()
        
        # Refresh button
        self.btn_refresh = QPushButton("🔄")
        self.btn_refresh.clicked.connect(self.load_cases)
        filter_bar.addWidget(self.btn_refresh)
        
        return filter_bar
    
    def load_cases(self):
        """Load cases from database."""
        try:
            self._load_cases_sync()
        except Exception as e:
            logger.error(f"Failed to load cases: {e}", exc_info=True)
            self.stats_label.setText("Error loading cases.")
    
    def _build_query(self) -> dict:
        """Build MongoDB query from current filter."""
        query = {}
        
        # Archived filter
        query["is_archived"] = self.current_filter.is_archived
        
        # Status filter
        if self.current_filter.status:
            query["status"] = {"$in": [s.value for s in self.current_filter.status]}
        
        # Search term (regex search)
        if self.current_filter.search_term:
            regex = {"$regex": self.current_filter.search_term, "$options": "i"}
            query["$or"] = [
                {"name": regex},
                {"description": regex},
                {"tags": regex}
            ]
            
        return query

    def _load_cases_sync(self):
        """Synchronous case loading."""
        if not self.db:
            self.stats_label.setText("Database not connected.")
            return

        # Build query
        query = self._build_query()
        
        # Determine sort
        sort_map = {
            CaseSortField.UPDATED_AT: ("updated_at", -1),
            CaseSortField.NAME: ("name", 1),
            CaseSortField.PRIORITY: ("priority", -1),
            CaseSortField.CREATED_AT: ("created_at", -1)
        }
        
        sort_field, sort_dir = sort_map.get(self.current_sort.field, ("updated_at", -1))
        
        # Execute Query
        cursor = self.db.cases.find(query).sort(sort_field, sort_dir).limit(100)
        
        self.cases = []
        for doc in cursor:
            self.cases.append(Case.from_mongo(doc))
            
        # Update UI
        self._update_grid()
        self._update_stats()
            
    def _update_grid(self):
        """Update case grid with loaded cases."""
        # Clear existing cards
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                # Clear nested layouts (rows)
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget(): sub.widget().deleteLater()
                item.layout().deleteLater()
        
        if not self.cases:
            # Empty state
            empty_label = QLabel("No cases found.\nClick '+ New Case' to create your first case.")
            empty_label.setAlignment(Qt.AlignCenter)
            empty_label.setStyleSheet("color: #64748b; font-size: 14px; padding: 60px;")
            self.grid_layout.addWidget(empty_label)
            return
        
        # Create cards in rows of 3
        row_layout = None
        for i, case in enumerate(self.cases):
            if i % 3 == 0:
                row_layout = QHBoxLayout()
                row_layout.setSpacing(15)
                self.grid_layout.addLayout(row_layout)
            
            card = CaseCard(case)
            card.case_clicked.connect(self.on_case_clicked)
            card.case_action.connect(self.on_case_action)
            
            row_layout.addWidget(card)
        
        # Add stretch to fill remaining space
        if row_layout:
            row_layout.addStretch()
        
        self.grid_layout.addStretch()
    
    def _update_stats(self):
        """Update stats label."""
        total = self.db.cases.count_documents({"is_archived": False})
        archived = self.db.cases.count_documents({"is_archived": True})
        self.stats_label.setText(f"Total: {total} active, {archived} archived")
    
    def on_search_changed(self, text: str):
        """Handle search text change."""
        self.current_filter.search_term = text if text else None
        QTimer.singleShot(500, self.load_cases)
    
    def on_filter_changed(self, status_text: str):
        """Handle filter change."""
        if status_text == "All":
            self.current_filter.status = None
            self.current_filter.is_archived = False
        elif status_text == "Archived":
             self.current_filter.status = None
             self.current_filter.is_archived = True
        else:
            status_map = {
                "Active": CaseStatus.ACTIVE,
                "On Hold": CaseStatus.ON_HOLD,
                "Completed": CaseStatus.COMPLETED
            }
            self.current_filter.status = [status_map.get(status_text)]
            self.current_filter.is_archived = False
        
        self.load_cases()
    
    def on_sort_changed(self, sort_text: str):
        """Handle sort change."""
        sort_map = {
            "Recent": CaseSortField.UPDATED_AT,
            "Name": CaseSortField.NAME,
            "Priority": CaseSortField.PRIORITY,
            "Created": CaseSortField.CREATED_AT
        }
        self.current_sort.field = sort_map.get(sort_text, CaseSortField.UPDATED_AT)
        self.load_cases()
    
    def create_new_case(self):
        """Show create case dialog."""
        dialog = CreateCaseDialog(self)
        
        if dialog.exec() == QDialog.Accepted:
            case_data = dialog.get_case_data()
            self._create_case_sync(case_data)
    
    def _create_case_sync(self, case: Case):
        """Synchronous case creation."""
        try:
            # Generate case number if missing
            if not case.case_number:
                count = self.db.cases.count_documents({})
                date_str = datetime.utcnow().strftime("%Y%m%d")
                case.case_number = f"CS-{date_str}-{count+1:04d}"

            doc = case.to_mongo()
            result = self.db.cases.insert_one(doc)
            case_id = str(result.inserted_id)
            
            self.case_created.emit(case_id)
            self.load_cases()
            QMessageBox.information(self, "Success", f"Case '{case.name}' created successfully!")
            
        except Exception as e:
            logger.error(f"Failed to create case: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to create case: {str(e)}")
    
    def on_case_clicked(self, case_id: str):
        """Handle case card click."""
        self.selected_case_id = case_id
        self.btn_load.setEnabled(True)
        self.btn_rename.setEnabled(True)
        self.btn_delete.setEnabled(True)
        self.case_selected.emit(case_id)
    
    def on_case_action(self, action: str, case_id: str):
        """Handle case quick actions."""
        if action == "open":
            self.case_selected.emit(case_id)
        elif action == "archive":
            self._update_case_field(case_id, {"is_archived": True, "status": CaseStatus.ARCHIVED})
        elif action == "delete":
            self._confirm_delete_case(case_id)
        elif action == "toggle_pin":
            # Toggle logic requires fetching first
            case_doc = self.db.cases.find_one({"_id": ObjectId(case_id)})
            if case_doc:
                new_state = not case_doc.get("is_pinned", False)
                self._update_case_field(case_id, {"is_pinned": new_state})
        elif action == "duplicate":
             self._duplicate_case(case_id)

    def _update_case_field(self, case_id: str, updates: dict):
        """Helper to update case fields."""
        try:
            updates["updated_at"] = datetime.utcnow()
            self.db.cases.update_one({"_id": ObjectId(case_id)}, {"$set": updates})
            self.load_cases()
        except Exception as e:
            logger.error(f"Update failed: {e}")

    def _duplicate_case(self, case_id: str):
        """Duplicate a case."""
        try:
            source_doc = self.db.cases.find_one({"_id": ObjectId(case_id)})
            if source_doc:
                source = Case.from_mongo(source_doc)
                new_case = Case(
                    name=f"{source.name} (Copy)",
                    case_type=source.case_type,
                    description=f"Duplicated from: {source.name}",
                    investigator=source.investigator,
                    tags=source.tags.copy(),
                    settings=source.settings.copy()
                )
                self._create_case_sync(new_case)
        except Exception as e:
            logger.error(f"Duplicate failed: {e}")

    def _confirm_delete_case(self, case_id: str):
        """Confirm and delete case."""
        reply = QMessageBox.question(
            self,
            "Delete Case",
            "Are you sure you want to permanently delete this case?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self.db.cases.delete_one({"_id": ObjectId(case_id)})
                self.case_deleted.emit(case_id)
                self.load_cases()
            except Exception as e:
                logger.error(f"Delete failed: {e}")

    def _quick_load_case(self):
        """Quick load the selected case."""
        if self.selected_case_id:
            self.case_selected.emit(self.selected_case_id)
            QMessageBox.information(self, "Case Loaded", "Case loaded successfully!")
    
    def _rename_case(self):
        """Rename the selected case."""
        if not self.selected_case_id: return
        from PySide6.QtWidgets import QInputDialog
        try:
            case_doc = self.db.cases.find_one({"_id": ObjectId(self.selected_case_id)})
            if case_doc:
                new_name, ok = QInputDialog.getText(self, "Rename Case", "Enter new case name:", text=case_doc.get("name"))
                if ok and new_name:
                    self._update_case_field(self.selected_case_id, {"name": new_name})
        except Exception as e:
            logger.error(f"Rename failed: {e}")

    def _delete_selected_case(self):
        if self.selected_case_id:
            self._confirm_delete_case(self.selected_case_id)

