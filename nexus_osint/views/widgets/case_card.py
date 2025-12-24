"""
Case Card Widget - Modern card-based UI component for displaying cases.

Features:
- Status badge with color coding
- Priority stars
- Quick stats display
- Hover effects
- Context menu
- Click to open
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QMenu, QFrame)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QColor, QPalette, QCursor, QAction

from datetime import datetime
from nexus_osint.models.case_schemas import Case, CaseStatus, CasePriority

import logging

logger = logging.getLogger(__name__)


class CaseCard(QFrame):
    """
    Card widget for displaying case information.
    
    Signals:
        case_clicked: Emitted when card is clicked (case_id)
        case_context_menu: Emitted on right-click (case_id, position)
        case_action: Emitted for quick actions (action, case_id)
    """
    
    case_clicked = Signal(str)  # case_id
    case_context_menu = Signal(str, QPoint)  # case_id, position
    case_action = Signal(str, str)  # action, case_id
    
    def __init__(self, case: Case, parent=None):
        super().__init__(parent)
        self.case = case
        self.hovered = False
        
        self.setFixedSize(280, 180)
        self.setup_ui()
        self.apply_styles()
        
        # Enable mouse tracking for hover effects
        self.setMouseTracking(True)
    
    def setup_ui(self):
        """Initialize the UI components."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(8)
        
        # Header: Status badge + Priority
        header = QHBoxLayout()
        
        self.status_badge = self._create_status_badge()
        header.addWidget(self.status_badge)
        
        header.addStretch()
        
        self.priority_label = self._create_priority_display()
        header.addWidget(self.priority_label)
        
        layout.addLayout(header)
        
        # Case name
        self.name_label = QLabel(self.case.name)
        self.name_label.setWordWrap(True)
        self.name_label.setMaximumHeight(50)
        font = QFont()
        font.setPointSize(13)
        font.setBold(True)
        self.name_label.setFont(font)
        self.name_label.setStyleSheet("color: #e2e8f0;")
        layout.addWidget(self.name_label)
        
        # Case number
        case_num = QLabel(f"#{self.case.case_number or 'N/A'}")
        case_num.setStyleSheet("color: #64748b; font-size: 11px;")
        layout.addWidget(case_num)
        
        # Metadata
        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(4)
        
        # Created date
        created = self._format_date(self.case.created_at)
        created_label = QLabel(f"📅 {created}")
        created_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        meta_layout.addWidget(created_label)
        
        # Investigator
        inv_label = QLabel(f"👤 {self.case.investigator}")
        inv_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        meta_layout.addWidget(inv_label)
        
        # Stats
        stats_label = QLabel(f"📊 {self.case.metadata.entity_count} entities")
        stats_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        meta_layout.addWidget(stats_label)
        
        layout.addLayout(meta_layout)
        
        layout.addStretch()
        
        # Footer: Tags
        if self.case.tags:
            tags_text = " ".join([f"#{tag}" for tag in self.case.tags[:2]])
            tags_label = QLabel(tags_text)
            tags_label.setStyleSheet("color: #3b82f6; font-size: 10px;")
            layout.addWidget(tags_label)
    
    def _create_status_badge(self) -> QLabel:
        """Create status badge."""
        badge = QLabel(self.case.status.value.replace('_', ' ').upper())
        badge.setFixedHeight(22)
        badge.setAlignment(Qt.AlignCenter)
        
        # Color based on status
        colors = {
            CaseStatus.ACTIVE: ("#22c55e", "#052e16"),
            CaseStatus.ON_HOLD: ("#eab308", "#422006"),
            CaseStatus.COMPLETED: ("#3b82f6", "#172554"),
            CaseStatus.ARCHIVED: ("#64748b", "#0f172a")
        }
        
        bg, text = colors.get(self.case.status, ("#64748b", "#0f172a"))
        
        badge.setStyleSheet(f"""
            background-color: {bg};
            color: {text};
            font-size: 10px;
            font-weight: bold;
            padding: 3px 8px;
            border-radius: 4px;
        """)
        
        return badge
    
    def _create_priority_display(self) -> QLabel:
        """Create priority stars display."""
        stars = "⭐" * self.case.priority.value
        label = QLabel(stars)
        label.setStyleSheet("font-size: 12px;")
        return label
    
    def _format_date(self, dt: datetime) -> str:
        """Format datetime for display."""
        delta = datetime.utcnow() - dt
        
        if delta.days == 0:
            return "Today"
        elif delta.days == 1:
            return "Yesterday"
        elif delta.days < 7:
            return f"{delta.days} days ago"
        else:
            return dt.strftime("%b %d, %Y")
    
    def apply_styles(self):
        """Apply card styles."""
        self.setStyleSheet("""
            CaseCard {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            CaseCard:hover {
                background-color: #334155;
                border: 1px solid: #3b82f6;
            }
        """)
        
        self.setCursor(Qt.PointingHandCursor)
    
    def mousePressEvent(self, event):
        """Handle mouse press."""
        if event.button() == Qt.LeftButton:
            self.case_clicked.emit(self.case.id or "")
        elif event.button() == Qt.RightButton:
            self.show_context_menu(event.pos())
    
    def show_context_menu(self, position: QPoint):
        """Show context menu."""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e293b;
                color: white;
                border: 1px solid #334155;
                padding: 5px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #3b82f6;
            }
        """)
        
        # Actions
        action_open = QAction("📂 Open Case", self)
        action_open.triggered.connect(lambda: self.case_action.emit("open", self.case.id))
        menu.addAction(action_open)
        
        menu.addSeparator()
        
        action_pin = QAction("📌 Pin" if not self.case.is_pinned else "📌 Unpin", self)
        action_pin.triggered.connect(lambda: self.case_action.emit("toggle_pin", self.case.id))
        menu.addAction(action_pin)
        
        action_archive = QAction("📦 Archive", self)
        action_archive.triggered.connect(lambda: self.case_action.emit("archive", self.case.id))
        menu.addAction(action_archive)
        
        action_duplicate = QAction("📑 Duplicate", self)
        action_duplicate.triggered.connect(lambda: self.case_action.emit("duplicate", self.case.id))
        menu.addAction(action_duplicate)
        
        menu.addSeparator()
        
        action_delete = QAction("🗑️ Delete", self)
        action_delete.triggered.connect(lambda: self.case_action.emit("delete", self.case.id))
        menu.addAction(action_delete)
        
        # Show menu
        menu.exec(self.mapToGlobal(position))
    
    def enterEvent(self, event):
        """Handle mouse enter."""
        self.hovered = True
        self.animate_hover(True)
    
    def leaveEvent(self, event):
        """Handle mouse leave."""
        self.hovered = False
        self.animate_hover(False)
    
    def animate_hover(self, hover: bool):
        """Animate hover effect."""
        # Simple style update (could add QPropertyAnimation for smoother effect)
        if hover:
            self.setStyleSheet("""
                CaseCard {
                    background-color: #334155;
                    border: 2px solid #3b82f6;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                CaseCard {
                    background-color: #1e293b;
                    border: 1px solid #334155;
                    border-radius: 8px;
                }
            """)
    
    def update_case(self, case: Case):
        """Update card with new case data."""
        self.case = case
        # Rebuild UI
        # Clear layout and re-setup
        # (For simplicity, could create new card in production)
