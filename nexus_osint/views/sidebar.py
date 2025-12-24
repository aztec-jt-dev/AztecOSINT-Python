from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QButtonGroup, QLabel, QFrame
from PySide6.QtCore import Signal, Qt, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont


class SidebarButton(QPushButton):
    def __init__(self, icon_text, label_text, index, collapsed=False):
        super().__init__()
        self.index = index
        self._icon = icon_text
        self._label = label_text
        self._collapsed = collapsed
        self._locked = False
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self._update_display()
        self._apply_style()
    
    def _apply_style(self):
        if self._locked:
            self.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: none;
                    border-left: 3px solid transparent;
                    color: #334155;
                    font-size: 9pt;
                    font-weight: 500;
                    text-align: center;
                    padding: 8px 4px;
                    margin: 2px 0;
                }
                QPushButton:hover {
                    color: #475569;
                    background-color: rgba(255, 255, 255, 0.02);
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: none;
                    border-left: 3px solid transparent;
                    color: #64748b;
                    font-size: 9pt;
                    font-weight: 500;
                    text-align: center;
                    padding: 8px 4px;
                    margin: 2px 0;
                }
                QPushButton:checked {
                    color: #3b82f6;
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
                        stop:0 rgba(59, 130, 246, 0.15), 
                        stop:1 rgba(59, 130, 246, 0));
                    border-left: 3px solid #3b82f6;
                }
                QPushButton:hover:!checked {
                    color: #e2e8f0;
                    background-color: rgba(255, 255, 255, 0.05);
                }
            """)
    
    def set_locked(self, locked: bool):
        """Set whether this button is locked (requires case selection)."""
        self._locked = locked
        self._apply_style()
        self._update_display()
    
    def _update_display(self):
        if self._collapsed:
            self.setText(self._icon)
            self.setFixedSize(48, 48)
            self.setToolTip(self._label)
        else:
            self.setText(f"{self._icon}\n{self._label}")
            self.setFixedSize(72, 64)
            self.setToolTip("")
    
    def set_collapsed(self, collapsed):
        self._collapsed = collapsed
        self._update_display()


class Sidebar(QWidget):
    tab_changed = Signal(int)
    collapse_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._collapsed = False
        self._expanded_width = 76
        self._collapsed_width = 52
        self.setFixedWidth(self._expanded_width)
        self.setStyleSheet("""
            QWidget {
                background-color: #020617;
                border-right: 1px solid #1e293b;
            }
        """)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(2, 0, 2, 12)
        self.layout.setSpacing(0)
        
        # Logo / Branding
        self.logo_container = QWidget()
        self.logo_container.setFixedHeight(70)
        logo_layout = QVBoxLayout(self.logo_container)
        logo_layout.setContentsMargins(0, 12, 0, 12)
        logo_layout.setAlignment(Qt.AlignCenter)
        
        self.logo = QLabel("🔮")
        self.logo.setStyleSheet("font-size: 28px; background: transparent;")
        self.logo.setAlignment(Qt.AlignCenter)
        
        self.brand = QLabel("NEXUS")
        self.brand.setStyleSheet("""
            font-size: 10px; 
            font-weight: bold; 
            color: #3b82f6; 
            letter-spacing: 2px;
            background: transparent;
        """)
        self.brand.setAlignment(Qt.AlignCenter)
        
        logo_layout.addWidget(self.logo)
        logo_layout.addWidget(self.brand)
        self.layout.addWidget(self.logo_container)
        
        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background-color: #1e293b; border: none; max-height: 1px;")
        self.layout.addWidget(sep)
        
        self.layout.addSpacing(8)
        
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        self.btn_group.buttonClicked.connect(self._on_btn_clicked)
        
        self.buttons = []
        
        # Main Navigation
        self.add_tab("📂", "Cases", 0)
        self.add_tab("📓", "Notes", 1)
        self.add_tab("💾", "Evidence", 2)
        self.add_tab("👤", "Entities", 3)
        self.add_tab("🛠️", "Arsenal", 4)
        self.add_tab("🕸️", "Graph", 5)
        self.add_tab("🌍", "Map", 6)
        self.add_tab("🎭", "Twin", 11)
        
        self.layout.addStretch()
        
        # Secondary Navigation (bottom section)
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet("background-color: #1e293b; border: none; max-height: 1px;")
        self.layout.addWidget(sep2)
        self.layout.addSpacing(4)
        
        self.add_tab("🗄️", "Database", 7)
        self.add_tab("🧩", "Plugins", 8)
        self.add_tab("💻", "Terminal", 10)
        self.add_tab("⚙️", "Settings", 9)
        
        # Collapse Toggle
        self.collapse_btn = QPushButton("◀")
        self.collapse_btn.setFixedSize(28, 28)
        self.collapse_btn.setCursor(Qt.PointingHandCursor)
        self.collapse_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 6px;
                color: #64748b;
                font-size: 10px;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #e2e8f0;
            }
        """)
        self.collapse_btn.clicked.connect(self.toggle_collapse)
        self.layout.addSpacing(8)
        self.layout.addWidget(self.collapse_btn, alignment=Qt.AlignCenter)

    def add_tab(self, icon, label, index):
        btn = SidebarButton(icon, label, index, self._collapsed)
        self.buttons.append(btn)
        self.layout.addWidget(btn)
        self.btn_group.addButton(btn, index)
        if index == 0:
            btn.setChecked(True)

    def _on_btn_clicked(self, btn):
        self.tab_changed.emit(btn.index)
    
    def toggle_collapse(self):
        self._collapsed = not self._collapsed
        self._apply_collapse_state()
        self.collapse_toggled.emit(self._collapsed)
    
    def _apply_collapse_state(self):
        if self._collapsed:
            self.setFixedWidth(self._collapsed_width)
            self.brand.hide()
            self.collapse_btn.setText("▶")
        else:
            self.setFixedWidth(self._expanded_width)
            self.brand.show()
            self.collapse_btn.setText("◀")
        
        for btn in self.buttons:
            btn.set_collapsed(self._collapsed)
    
    def set_collapsed(self, collapsed):
        """Programmatically set collapsed state (for responsive behavior)."""
        if self._collapsed != collapsed:
            self._collapsed = collapsed
            self._apply_collapse_state()
    
    def set_navigation_locked(self, locked: bool):
        """
        Lock or unlock navigation items based on case selection.
        When locked, only the Cases tab (index 0) is accessible.
        """
        # Indices that should always be unlocked (Cases=0, Settings=9)
        always_unlocked = {0, 9}
        
        for btn in self.buttons:
            if btn.index in always_unlocked:
                btn.set_locked(False)
            else:
                btn.set_locked(locked)
                if locked:
                    btn.setToolTip(f"🔒 Select a case to access {btn._label}")
    
    def is_button_locked(self, index: int) -> bool:
        """Check if a specific button is locked."""
        for btn in self.buttons:
            if btn.index == index:
                return btn._locked
        return False

