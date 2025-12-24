import json
import os
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QStackedWidget, QLabel, QLineEdit, QPushButton, 
                               QTextEdit, QComboBox, QTableWidget, QTableWidgetItem,
                               QHeaderView, QFormLayout, QGroupBox, QSplitter, QProgressBar,
                               QMenuBar, QMenu, QFileDialog, QTabWidget, QPlainTextEdit,
                               QScrollArea, QApplication, QSlider, QCheckBox, QFrame)
from PySide6.QtCore import Qt, Signal, QObject, Slot
from PySide6.QtWebChannel import QWebChannel
from nexus_osint.views.styles import DARK_STYLESHEET
from nexus_osint.views.components import ToastNotification, LoadingSpinner
from nexus_osint.views.console import ConsoleManager
from nexus_osint.views.sidebar import Sidebar
from nexus_osint.views.terminal_window import TerminalWindow
from nexus_osint.services.analyzer import AnalysisService
from nexus_osint.views.case_grid_view import CaseGridView
from nexus_osint.models.database import OSINTDatabase

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    WEB_ENGINE_AVAILABLE = True
except ImportError:
    WEB_ENGINE_AVAILABLE = False

class CanvasBridge(QObject):
    node_right_clicked = Signal(str, str, str)
    @Slot(str, str, str)
    def on_node_right_click(self, node_id, label, group):
        self.node_right_clicked.emit(node_id, label, group)

class MainWindow(QMainWindow):
    request_add_entity = Signal(dict)
    request_search = Signal(str)
    request_tool_execution = Signal(str, str, str)
    request_find_connections = Signal(str)
    request_create_case = Signal(str, str, dict)
    request_load_cases = Signal()
    request_set_active_case = Signal(str, str)
    request_save_document = Signal(str, str, str)
    request_save_note = Signal(str)
    request_migrate_db = Signal(str)
    request_compare_db = Signal(str)
    request_save_settings = Signal(dict)
    request_export_dossier = Signal(str)
    
    # Database Signals
    request_db_test = Signal(dict)
    request_db_init = Signal()
    request_db_reset = Signal()
    request_db_backup = Signal(str, str)
    request_db_stats = Signal()
    
    # Plugin Signals
    request_install_plugin = Signal(str, str)
    request_delete_plugin = Signal(str)
    request_update_plugin = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("NexusOSINT - Intelligence Dashboard")
        self.resize(1380, 950)
        self.init_menu_ui()
        self.use_custom_theme = True
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
        if "KDE" in desktop: self.use_custom_theme = False
        if self.use_custom_theme: self.setStyleSheet(DARK_STYLESHEET)
        
        self.toast = ToastNotification(self)
        
        # Case management state
        self._case_active = False
        
        # System status manager
        from nexus_osint.services.system_status import SystemStatusManager
        self.status_manager = SystemStatusManager()
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.root_layout = QHBoxLayout(self.central_widget)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)
        
        # Sidebar
        self.sidebar = Sidebar()
        self.sidebar.tab_changed.connect(self.on_nav_change)
        self.root_layout.addWidget(self.sidebar)
        
        # Lock navigation until case is selected
        self.sidebar.set_navigation_locked(True)
        
        # Main Content Area (Stack + Status Bar)
        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        self.stack = QStackedWidget()
        self.tabs_initialized = {k: False for k in ["cases", "notes", "evidence", "dashboard", "toolbox", "graph", "geoint", "database", "plugins", "settings", "terminal", "digital_twin"]}
        
        pages = [QWidget() for _ in range(12)]
        self.cases_page, self.notes_page, self.evidence_page, self.dashboard_page, self.toolbox_page, self.graph_page, self.geoint_page, self.database_page, self.plugins_page, self.settings_page, self.console_page, self.digital_twin_page = pages
        for p in pages: self.stack.addWidget(p)
        
        content_layout.addWidget(self.stack, 1)
        
        # Status Bar
        self.status_bar = QFrame()
        self.status_bar.setFixedHeight(36)
        self.status_bar.setStyleSheet("""
            QFrame {
                background-color: #0f172a;
                border-top: 1px solid #1e293b;
            }
        """)
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(12, 0, 12, 0)
        status_layout.setSpacing(12)
        
        # Spinner
        self.spinner = LoadingSpinner(self)
        status_layout.addWidget(self.spinner)
        
        # Status Label
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("color: #64748b; font-size: 11px;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        # DB Status Indicator (MOVED - now appears after other status items)
        # Will be added below with version and system status
        
        # Version info
        from nexus_osint.__version__ import get_version_string
        self.version_label = QLabel(f"🔮 {get_version_string()}")
        self.version_label.setStyleSheet("color: #3b82f6; font-size: 11px; font-weight: bold;")
        self.version_label.setToolTip("NexusOSINT Version")
        status_layout.addWidget(self.version_label)
        
        # Separator
        sep1 = QLabel("│")
        sep1.setStyleSheet("color: #334155; font-size: 11px;")
        status_layout.addWidget(sep1)
        
        # System status indicator
        from nexus_osint.services.system_status import SystemStatusManager
        self.status_manager = SystemStatusManager()
        self.system_status = QLabel("● READY")
        self.system_status.setStyleSheet("color: #22c55e; font-size: 11px; font-weight: bold;")
        self.system_status.setToolTip("System Status: Ready")
        status_layout.addWidget(self.system_status)
        
        # Separator
        sep2 = QLabel("│")
        sep2.setStyleSheet("color: #334155; font-size: 11px;")
        status_layout.addWidget(sep2)
        
        # DB status
        self.db_indicator = QLabel("● DB")
        self.db_indicator.setStyleSheet("color: #f59e0b; font-size: 11px; font-weight: bold;")
        self.db_indicator.setToolTip("Database: Connecting...")
        status_layout.addWidget(self.db_indicator)
        
        # Progress Bar
        self.loader = QProgressBar()
        self.loader.setFixedWidth(120)
        self.loader.setFixedHeight(8)
        self.loader.setTextVisible(False)
        self.loader.setStyleSheet("""
            QProgressBar {
                background-color: #1e293b;
                border-radius: 4px;
            }
            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 4px;
            }
        """)
        self.loader.setVisible(False)
        status_layout.addWidget(self.loader)
        
        content_layout.addWidget(self.status_bar)
        self.root_layout.addWidget(content_container)
        
        # Console Manager
        self.console_manager = ConsoleManager()
        console_layout = QVBoxLayout(self.console_page)
        console_layout.setContentsMargins(0, 0, 0, 0)
        console_layout.addWidget(self.console_manager)
        self.tabs_initialized["terminal"] = True
        
        self.init_case_manager_ui()

    def on_nav_change(self, index):
        # Check if navigation is locked (except for Cases=0 and Settings=9)
        if self.sidebar.is_button_locked(index):
            self.show_toast("🔒 Please select a case first", is_error=True)
            # Revert to Cases tab
            self.sidebar.btn_group.button(0).setChecked(True)
            self.stack.setCurrentIndex(0)
            return
        
        self.stack.setCurrentIndex(index)
        if index == 1 and not self.tabs_initialized["notes"]: self.init_notes_ui(); self.tabs_initialized["notes"] = True
        elif index == 2 and not self.tabs_initialized["evidence"]: self.init_evidence_ui(); self.tabs_initialized["evidence"] = True
        elif index == 3 and not self.tabs_initialized["dashboard"]: self.init_dashboard_ui(); self.tabs_initialized["dashboard"] = True
        elif index == 4 and not self.tabs_initialized["toolbox"]: self.init_toolbox_ui(); self.tabs_initialized["toolbox"] = True
        elif index == 5 and not self.tabs_initialized["graph"]: self.init_graph_ui(); self.tabs_initialized["graph"] = True
        elif index == 6 and not self.tabs_initialized["geoint"]: self.init_geoint_ui(); self.tabs_initialized["geoint"] = True
        elif index == 7 and not self.tabs_initialized["database"]: self.init_database_ui(); self.tabs_initialized["database"] = True
        elif index == 8 and not self.tabs_initialized["plugins"]: self.init_plugins_ui(); self.tabs_initialized["plugins"] = True
        elif index == 9 and not self.tabs_initialized["settings"]: self.init_settings_ui(); self.tabs_initialized["settings"] = True
        elif index == 10: pass # Console manager is init in __init__
        elif index == 11 and not self.tabs_initialized["digital_twin"]: self.init_digital_twin_ui(); self.tabs_initialized["digital_twin"] = True
        if index == 0: self.request_load_cases.emit()

    def init_plugins_ui(self):
        from nexus_osint.views.plugin_page import PluginManagerPage
        layout = QVBoxLayout(self.plugins_page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.plugin_view = PluginManagerPage()
        layout.addWidget(self.plugin_view)
        
        # Connect signals
        # We need new signals in MainWindow for plugin actions
        self.plugin_view.request_install_plugin.connect(lambda u, b: self.request_install_plugin.emit(u, b))
        self.plugin_view.request_delete_plugin.connect(lambda n: self.request_delete_plugin.emit(n))
        self.plugin_view.request_update_plugin.connect(lambda n: self.request_update_plugin.emit(n))
            
    def init_database_ui(self):
        from nexus_osint.views.database_page import DatabasePage
        layout = QVBoxLayout(self.database_page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.db_view = DatabasePage()
        layout.addWidget(self.db_view)
        
        # Connect signals
        self.db_view.request_db_test.connect(lambda d: self.request_db_test.emit(d) if hasattr(self, 'request_db_test') else None) # Need to add signal to MainWindow
        self.db_view.request_db_init.connect(lambda: self.request_db_init.emit() if hasattr(self, 'request_db_init') else None)
        self.db_view.request_db_reset.connect(lambda: self.request_db_reset.emit() if hasattr(self, 'request_db_reset') else None)
        self.db_view.request_db_backup.connect(lambda p, f: self.request_db_backup.emit(p, f) if hasattr(self, 'request_db_backup') else None)
        self.db_view.request_db_stats.connect(lambda: self.request_db_stats.emit() if hasattr(self, 'request_db_stats') else None)
        
        # Initial stats
        if hasattr(self, 'request_db_stats'): self.request_db_stats.emit()

    def init_toolbox_ui(self):
        from nexus_osint.views.helper_panel import HelperPanel
        from nexus_osint.core.plugin import get_registry
        
        layout = QHBoxLayout(self.toolbox_page)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # LEFT: Tool List
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # Target Input
        self.tool_target_input = QLineEdit()
        self.tool_target_input.setPlaceholderText("Target...")
        left_layout.addWidget(QLabel("TARGET CONTEXT:"))
        left_layout.addWidget(self.tool_target_input)
        
        # Category Filter
        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["All Tools", "Individual", "Social Media", "Infrastructure", "Email", "Phone"])
        self.cat_filter.currentTextChanged.connect(self.filter_tools)
        left_layout.addWidget(QLabel("CATEGORY:"))
        left_layout.addWidget(self.cat_filter)
        
        # Tool Scroll Area
        self.tool_scroll = QScrollArea()
        self.tool_scroll.setWidgetResizable(True)
        self.tool_container = QWidget()
        self.tool_list_layout = QVBoxLayout(self.tool_container)
        self.tool_list_layout.addStretch()
        self.tool_scroll.setWidget(self.tool_container)
        left_layout.addWidget(self.tool_scroll)

        # SSH Launch Section
        ssh_group = QGroupBox("SSH Launch")
        ssh_layout = QVBoxLayout(ssh_group)
        self.ssh_combo = QComboBox()
        # Placeholder SSH connections; in real app, load from config or .ssh
        self.ssh_combo.addItems(["localhost", "user@remote1", "user@remote2"])
        ssh_layout.addWidget(QLabel("Select SSH Target:"))
        ssh_layout.addWidget(self.ssh_combo)
        self.ssh_launch_btn = QPushButton("Launch SSH (Kitty)")
        self.ssh_launch_btn.clicked.connect(self.launch_ssh)
        ssh_layout.addWidget(self.ssh_launch_btn)
        left_layout.addWidget(ssh_group)
        
        # RIGHT: Helper Panel (Tab widget for Helper vs Cerebro)
        right_panel = QTabWidget()
        self.helper_panel = HelperPanel()
        self.helper_panel.run_tool_requested.connect(self.on_helper_run_tool)
        
        # Cerebro
        # We need a db instance for Cerebro.
        # Temp workaround: create new instance or use MainController's logic if refactored.
        # Creating simple instance like in GraphView
        from nexus_osint.models.database import OSINTDatabase
        from nexus_osint.services.config import ConfigService
        import os
        config = ConfigService()
        key = os.environ.get("GEMINI_API_KEY") # Prioritize env
        
        db = OSINTDatabase(
            host=config.get("db_host", "aztecosint.lnvc8ed.mongodb.net"),
            user=config.get("db_user", "aztecjt_db_user"),
            pw=config.get("db_pass", ""),
            db_name="AztecOSINT"
        )
        
        from nexus_osint.views.cerebro_panel import CerebroPanel
        self.cerebro_panel = CerebroPanel(db)
        if key: self.cerebro_panel.set_api_key(key)
        
        right_panel.addTab(self.helper_panel, "Tool Helper")
        right_panel.addTab(self.cerebro_panel, "Cerebro AI")
        
        # Connect console signal to Cerebro
        self.console_manager.ask_cerebro_requested.connect(self.cerebro_panel.analyze_tool_output)
        
        # Add to main splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)
        
        # Load tools from registry
        self.registry = get_registry()
        self.filter_tools("All Tools")

    def filter_tools(self, cat):
        # Clear existing
        while self.tool_list_layout.count() > 1:
            i = self.tool_list_layout.takeAt(0)
            if i and i.widget(): 
                i.widget().deleteLater()
                
        # Get plugins from registry
        cat_map = {"Individual": "identity", "Social Media": "social", "Infrastructure": "infrastructure", 
                   "Email": "email", "Phone": "phone", "All Tools": None}
                   
        registry_cat = cat_map.get(cat)
        plugins = self.registry.get_by_category(registry_cat) if registry_cat else self.registry.list_all()
        
        for plugin in plugins:
            btn = QPushButton(f"{plugin.name} ({plugin.category})")
            btn.setStyleSheet("text-align: left; padding: 10px;")
            btn.clicked.connect(lambda ch, p=plugin: self.select_tool(p))
            self.tool_list_layout.insertWidget(self.tool_list_layout.count()-1, btn)

    def select_tool(self, plugin):
        self.helper_panel.set_plugin(plugin)
        # We need access to current case context. This is handled by update_case_context
        # But we need to pass current data to helper panel immediately if available
        if hasattr(self, 'current_context_data'):
            self.helper_panel.set_context(self.current_context_data)

    def on_helper_run_tool(self, tool_name, target, mode, args):
        # Emit execution config dict for plugin executor
        self.request_tool_execution.emit(tool_name, target, json.dumps({"mode": mode, "args": args}))

    def launch_ssh(self):
        """Launch an SSH session in Kitty terminal using selected target."""
        target = self.ssh_combo.currentText().strip()
        if not target:
            self.show_toast("No SSH target selected", is_error=True)
            return
        # Determine kitty binary
        kitty_path = shutil.which("kitty")
        title = f"SSH: {target}"
        if kitty_path:
            # Build kitty launch command
            cmd = [kitty_path, "@", "launch", "--type=tab", f"--tab-title={title}", "--hold", f"--cwd={os.getcwd()}", "ssh", target]
            try:
                subprocess.Popen(cmd)
                self.show_toast(f"Launched SSH to {target} in Kitty")
            except Exception as e:
                self.show_toast(f"Failed to launch Kitty SSH: {e}", is_error=True)
        else:
            # Fallback: launch system ssh in new terminal window
            try:
                subprocess.Popen(["ssh", target])
                self.show_toast(f"Launched SSH to {target}")
            except Exception as e:
                self.show_toast(f"Failed to launch SSH: {e}", is_error=True)
        
    def update_case_context(self, n, p):
        self.status_label.setText(f"Case: {n}")
        if hasattr(self, 'tool_target_input'): 
            self.tool_target_input.setPlaceholderText(f"Context: {p.get('primary_name')}")
        
        self.current_context_data = p
        if hasattr(self, 'helper_panel'):
            self.helper_panel.set_context(p)
        
        # Unlock navigation when case is selected
        if n and not self._case_active:
            self._case_active = True
            self.sidebar.set_navigation_locked(False)
            self.show_toast(f"✅ Case '{n}' activated - full navigation unlocked")

    def init_settings_ui(self):
        layout = QVBoxLayout(self.settings_page); layout.setContentsMargins(30, 30, 30, 30)
        tabs = QTabWidget(); layout.addWidget(tabs)
        
        db_tab = QWidget(); db_f = QFormLayout(db_tab)
        self.db_host_input = QLineEdit("aztecosint.lnvc8ed.mongodb.net")
        self.db_user_input = QLineEdit("aztecjt_db_user")
        self.db_pass_input = QLineEdit(); self.db_pass_input.setEchoMode(QLineEdit.Password)
        self.longdo_key_input = QLineEdit("3e9c595a84c02e4dd26a645bca3eba50")
        db_f.addRow("Cluster Host:", self.db_host_input); db_f.addRow("Username:", self.db_user_input); db_f.addRow("Password:", self.db_pass_input); db_f.addRow("Longdo Key:", self.longdo_key_input)
        tabs.addTab(db_tab, "Database")
        
        app_tab = QWidget(); app_f = QFormLayout(app_tab)
        self.scale_slider = QSlider(Qt.Horizontal); self.scale_slider.setRange(80, 150); self.scale_slider.setValue(100)
        app_f.addRow("UI Scaling:", self.scale_slider); tabs.addTab(app_tab, "Appearance")
        
        btn_save = QPushButton("SAVE SETTINGS"); btn_save.clicked.connect(self.save_settings_from_ui); layout.addWidget(btn_save)

    def save_settings_from_ui(self):
        s = {
            "db_host": self.db_host_input.text(), "db_user": self.db_user_input.text(), "db_pass": self.db_pass_input.text(),
            "longdo_key": self.longdo_key_input.text(), "ui_scaling": self.scale_slider.value()/100.0
        }
        self.request_save_settings.emit(s)

    def init_case_manager_ui(self):
        layout = QVBoxLayout(self.cases_page); layout.setContentsMargins(30, 30, 30, 30)
        header = QHBoxLayout(); header.addWidget(QLabel("<b>CASE MANAGEMENT</b>"))
        
        # Instantiate OSINTDatabase if not already available
        if not hasattr(self, 'db') or not self.db:
            try:
                from nexus_osint.services.config import ConfigService
                config = ConfigService()
                db_host = config.get("db_host")
                db_user = config.get("db_user")
                db_pass = config.get("db_pass")
                if db_pass and db_host and db_user:
                    self.db = OSINTDatabase(host=db_host, user=db_user, pw=db_pass)
                else:
                    self.db = OSINTDatabase(connection_string="mongodb://localhost:27017/")
                self.update_db_status(True, "Connected")
            except Exception as e:
                self.db = OSINTDatabase(connection_string="mongodb://localhost:27017/")
                self.update_db_status(False, "Connection Error")
        
        self.case_grid_view = CaseGridView(self.db)
        layout.addWidget(self.case_grid_view)
        self.tabs_initialized["cases"] = True
        
        # Connect signals
        self.case_grid_view.case_selected.connect(self.request_set_active_case)
        self.case_grid_view.case_created.connect(self.request_load_cases)
        self.case_grid_view.case_deleted.connect(self.request_load_cases)
        self.case_grid_view.case_updated.connect(self.request_load_cases)
        
        # Header button
        self.btn_new_case = QPushButton("+ New Case"); 
        self.btn_new_case.clicked.connect(self.case_grid_view.create_new_case)
        header.addStretch(); header.addWidget(self.btn_new_case); layout.addLayout(header)

    def on_case_selected(self, row, col):
        pass # Obsolete

    def update_case_list(self, cases):
        pass # Obsolete

    def init_notes_ui(self):
        layout = QVBoxLayout(self.notes_page); layout.setContentsMargins(30, 30, 30, 30)
        header = QHBoxLayout(); header.addWidget(QLabel("<b>CASE NOTES</b>"))
        btn_export = QPushButton("Export PDF"); btn_export.clicked.connect(self.export_dossier_dialog)
        btn_save = QPushButton("Append Note"); btn_save.clicked.connect(self.save_current_note)
        header.addStretch(); header.addWidget(btn_export); header.addWidget(btn_save); layout.addLayout(header)
        splitter = QSplitter(Qt.Horizontal); self.note_editor = QPlainTextEdit(); self.note_history = QTextEdit(); self.note_history.setReadOnly(True)
        splitter.addWidget(self.note_editor); splitter.addWidget(self.note_history); layout.addWidget(splitter)

    def init_dashboard_ui(self):
        layout = QHBoxLayout(self.dashboard_page); layout.setContentsMargins(20, 20, 20, 20); splitter = QSplitter(Qt.Horizontal)
        left = QWidget(); l_layout = QVBoxLayout(left); s_layout = QHBoxLayout()
        self.search_input = QLineEdit(); self.search_btn = QPushButton("Search"); self.search_btn.clicked.connect(self.emit_search)
        s_layout.addWidget(self.search_input); s_layout.addWidget(self.search_btn)
        self.entity_table = QTableWidget(); self.entity_table.setColumnCount(4); self.entity_table.setHorizontalHeaderLabels(["ID", "TYPE", "NAME", "UPDATED"])
        self.entity_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        l_layout.addLayout(s_layout); l_layout.addWidget(self.entity_table)
        right = QWidget(); r_layout = QVBoxLayout(right); grp = QGroupBox("METADATA"); f_layout = QFormLayout(grp)
        self.type_input = QComboBox(); self.type_input.addItems(["person", "org", "object", "network"])
        self.name_input = QLineEdit(); self.confidence_input = QLineEdit("1.0"); self.email_input = QLineEdit(); self.add_btn = QPushButton("Save Entity")
        self.add_btn.clicked.connect(self.emit_add_entity); f_layout.addRow("Type:", self.type_input); f_layout.addRow("Name:", self.name_input)
        f_layout.addRow("Score:", self.confidence_input); f_layout.addRow("Emails:", self.email_input); f_layout.addRow(self.add_btn)
        self.details_view = QTextEdit(); self.details_view.setReadOnly(True); r_layout.addWidget(grp); r_layout.addWidget(self.details_view)
        splitter.addWidget(left); splitter.addWidget(right); layout.addWidget(splitter)

    def init_graph_ui(self):
        from nexus_osint.views.graph_view import GraphView
        from nexus_osint.controllers.graph_controller import GraphController
        
        layout = QVBoxLayout(self.graph_page)
        layout.setContentsMargins(0, 0, 0, 0)
        
        if WEB_ENGINE_AVAILABLE:
            # Initialize Controller
            # We need to pass the DB instance. MainWindow has self.controller usually, or we access db directly?
            # MainWindow doesn't seem to hold db directly in attributes seen so far, but it emits signals.
            # Wait, MainWindow is a View. It shouldn't hold logic. 
            # But in this architecture (MVC-ish), the View is initializing sub-views.
            # We need the Database instance for GraphController.
            # The MainController holds the DB.
            # Ideally, `init_graph_ui` should just emit "request_init_graph" and Controller does it?
            # Or we pass a reference if available.
            # Let's check where DB comes from. In `init_database_ui`, it instantiates DatabasePage which emits signals.
            # GraphController needs direct DB access to fetch nodes.
            # Let's assume for now we can get it from a global or service, OR we mock it/pass it later.
            # Actually, `nexus_osint.models.database` has `OSINTDatabase`.
            # We can instantiate a read-only connection or reuse one.
            # Better pattern: `GraphView` emits "request_data" and MainController handles it.
            # BUT I wrote GraphController to take `db`.
            # Let's instantiate GraphController here with a new DB connection for now (harmless for MongoDB).
            from nexus_osint.models.database import OSINTDatabase
            from nexus_osint.services.config_service import ConfigService
            
            # Fetch config
            config = ConfigService()
            db = OSINTDatabase(
                host=config.get("db_host", "aztecosint.lnvc8ed.mongodb.net"),
                user=config.get("db_user", "aztecjt_db_user"),
                pw=config.get("db_pass", ""),
                db_name="AztecOSINT"
            )
            
            self.graph_controller = GraphController(db)
            self.graph_view = GraphView(self.graph_controller)
            
            # Connect Context Menu signal
            self.graph_view.show_context_menu_signal.connect(lambda nid: self.show_graph_context_menu(nid, nid, "unknown"))
            
            layout.addWidget(self.graph_view)
        else: 
            layout.addWidget(QLabel("Graph requires WebEngine (pip install PySide6-WebEngine)."))

    def init_geoint_ui(self):
        layout = QVBoxLayout(self.geoint_page); layout.addWidget(QLabel("GEOINT Dashboard"))
        if WEB_ENGINE_AVAILABLE:
            self.map_view = QWebEngineView(); key = os.environ.get("LONGDO_API_KEY", "3e9c595a84c02e4dd26a645bca3eba50")
            # Default agent coordinates
            lat, lon = 13.7563, 100.5018
            html = f"""
            <html>
            <head>
                <script src='https://api.longdo.in.th/map/v3/core.js'></script>
                <style>body, html, #map {{ width: 100%; height: 100%; margin: 0; }}</style>
            </head>
            <body>
                <div id='map'></div>
                <script>
                    window.onload = function() {{
                        if (typeof longdo !== 'undefined') {{
                            var map = new longdo.Map3({{layer:'OSM', id:'map'}}, {{key:'{key}'}});
                            map.Event.bind('ready', function() {{
                                var hub = {{ lon: {lon}, lat: {lat} }};
                                map.Overlays.add(new longdo.Marker(hub, {{title: 'Investigation Hub', icon: {{url: 'https://maps.longdo.com/images/marker/pin_red.png'}}}}));
                                map.location(hub, true); map.zoom(12);
                            }});
                        }}
                    }};
                </script>
            </body>
            </html>
            """
            self.map_view.setHtml(html); layout.addWidget(self.map_view)
        else: layout.addWidget(QLabel("Map requires WebEngine."))

    def init_evidence_ui(self):
        layout = QVBoxLayout(self.evidence_page); tabs = QTabWidget(); doc_tab = QWidget(); img_tab = QWidget()
        tabs.addTab(doc_tab, "Docs"); tabs.addTab(img_tab, "Imgs"); layout.addWidget(tabs)
        d_l = QVBoxLayout(doc_tab); b_d = QPushButton("Upload Doc"); b_d.clicked.connect(self.upload_document); self.doc_preview = QTextEdit(); d_l.addWidget(b_d); d_l.addWidget(self.doc_preview)
        i_l = QVBoxLayout(img_tab); b_i = QPushButton("Upload Image"); b_i.clicked.connect(self.upload_image); self.img_label = QLabel("No Img"); self.exif_view = QTextEdit(); i_l.addWidget(b_i); i_l.addWidget(self.img_label); i_l.addWidget(self.exif_view)

    def show_new_case_dialog(self):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "New Case", "Case Name:")
        if ok and name:
            desc, _ = QInputDialog.getText(self, "New Case", "Description:"); self.request_create_case.emit(name, desc, {})

    def on_case_selected(self, row, col):
        item = self.case_table.item(row, 0); self.request_set_active_case.emit(item.data(Qt.UserRole), item.text())

    def update_case_context(self, n, p):
        self.status_label.setText(f"Case: {n}")
        if hasattr(self, 'tool_target_input'): self.tool_target_input.setPlaceholderText(f"Context: {p.get('primary_name')}")

    def upload_document(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open"); 
        if f: self.set_loading(True, "OCR"); t = AnalysisService.extract_text_from_image(f); self.doc_preview.setText(t); self.set_loading(False); self.request_save_document.emit(f, "doc", t)

    def upload_image(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open");
        if f: self.img_label.setPixmap(QPixmap(f).scaled(200, 200, Qt.KeepAspectRatio)); self.exif_view.setText(json.dumps(AnalysisService.extract_exif(f), indent=2))

    def emit_search(self): self.request_search.emit(self.search_input.text())
    def emit_add_entity(self): self.request_add_entity.emit({"type": self.type_input.currentText(), "name": self.name_input.text(), "confidence": float(self.confidence_input.text() or 1.0), "emails": [self.email_input.text()]})
    def emit_tool(self, t, e=None): self.request_tool_execution.emit(t, self.tool_target_input.text(), e)
    def init_menu_ui(self):
        m = self.menuBar(); v = m.addMenu("View"); v.addAction("Toggle Theme", self.toggle_theme); v.addAction("Terminal Window", self.open_terminal_window)
    def open_terminal_window(self): self.tw = TerminalWindow(self); self.tw.show()
    def toggle_theme(self):
        if self.use_custom_theme: self.setStyleSheet(""); self.use_custom_theme = False; self.show_toast("System Theme")
        else: self.setStyleSheet(DARK_STYLESHEET); self.use_custom_theme = True; self.show_toast("Nexus Dark Theme")
    def set_loading(self, l, message=None, progress=None):
        if l: self.spinner.start(); self.loader.setVisible(True); self.status_label.setText(message if message else "Processing")
        else: self.spinner.stop(); self.loader.setVisible(False); self.status_label.setText("Ready")
    def update_progress(self, v): self.loader.setValue(v)
    def update_status(self, m): self.status_label.setText(m)
    def update_graph_view(self, html_content): 
        if hasattr(self, 'graph_view') and WEB_ENGINE_AVAILABLE:
            self.graph_view.setHtml(html_content)
    def show_toast(self, m, is_error=False): self.toast.show_message(m, is_error=is_error)
    def update_entity_list(self, e):
        self.entity_table.setRowCount(0)
        for x in e:
            r = self.entity_table.rowCount(); self.entity_table.insertRow(r); self.entity_table.setItem(r, 0, QTableWidgetItem(str(x.get('_id'))))
            self.entity_table.setItem(r, 1, QTableWidgetItem(x.get('type'))); self.entity_table.setItem(r, 2, QTableWidgetItem(x.get('names', [{}])[0].get('val')))
    def export_dossier_dialog(self):
        f, _ = QFileDialog.getSaveFileName(self, "Export", "dossier.pdf", "PDF (*.pdf)"); 
        if f: self.request_export_dossier.emit(f)
    def save_current_note(self):
        if self.note_editor.toPlainText(): self.request_save_note.emit(self.note_editor.toPlainText()); self.note_editor.clear()
    def update_notes_list(self, notes):
        h = "".join([f"<div><b>{n.get('author')}</b> ({n.get('timestamp')})<br>{n.get('content')}</div>" for n in notes]); self.note_history.setHtml(h)
    def show_graph_context_menu(self, node_id, label, group):
        menu = QMenu(self); menu.setStyleSheet("QMenu { background-color: #1e293b; color: white; border: 1px solid #38bdf8; }")
        menu.addAction(f"TARGET: {label}").setEnabled(False); menu.addSeparator()
        if group in ["person", "object"]:
            menu.addAction("Sherlock", lambda: self.request_tool_execution.emit("sherlock", label, None))
            menu.addAction("Maigret", lambda: self.request_tool_execution.emit("maigret", label, None))
        if "@" in label or group == "email":
            menu.addAction("Holehe", lambda: self.request_tool_execution.emit("holehe", label, None))
        if "." in label or group == "org":
            menu.addAction("Amass", lambda: self.request_tool_execution.emit("amass", label, None))
            menu.addAction("Shodan", lambda: self.request_tool_execution.emit("shodan", label, None))
        menu.addSeparator(); menu.addAction("Trace Connections", lambda: self.request_find_connections.emit(node_id))
        menu.addAction("Copy ID", lambda: QApplication.clipboard().setText(node_id))
        menu.exec(QCursor.pos())
    
    def resizeEvent(self, event):
        """Handle responsive layout adjustments."""
        super().resizeEvent(event)
        width = event.size().width()
        
        # Auto-collapse sidebar on narrow windows
        if hasattr(self, 'sidebar'):
            if width < 1000:
                self.sidebar.set_collapsed(True)
            elif width >= 1200:
                self.sidebar.set_collapsed(False)
    
    def update_db_status(self, connected: bool, message: str = ""):
        """Update database connection indicator."""
        if connected:
            self.db_indicator.setText("● DB")
            self.db_indicator.setStyleSheet("color: #22c55e; font-size: 11px; font-weight: bold;")
            self.db_indicator.setToolTip(f"Database: Connected")
        else:
            self.db_indicator.setText("● DB")
            self.db_indicator.setStyleSheet("color: #ef4444; font-size: 11px; font-weight: bold;")
            self.db_indicator.setToolTip(f"Database: {message or 'Disconnected'}")
    
    def update_system_status(self, status=None, message: str = ""):
        """
        Update system status indicator.
        
        Args:
            status: SystemStatus enum value or None to refresh
            message: Optional status message
        """
        from nexus_osint.services.system_status import SystemStatus
        
        if status:
            self.status_manager.set_status(status, message)
        
        # Get display info
        text, color, tooltip = self.status_manager.get_status_display()
        
        # Update UI
        self.system_status.setText(text)
        self.system_status.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: bold;")
        self.system_status.setToolTip(tooltip)
    
    def init_digital_twin_ui(self):
        """Initialize Digital Twin Builder UI."""
        from nexus_osint.views.digital_twin_panel import DigitalTwinPanel
        from nexus_osint.ai.photo_analysis import PhotoAnalysisService
        from nexus_osint.ai.video_analysis import VideoAnalysisService
        from nexus_osint.services.digital_twin_service import DigitalTwinService
        from nexus_osint.services.delta_engine import DeltaEngine
        from nexus_osint.services.config_service import ConfigService
        
        try:
            # Get configuration
            config = ConfigService()
            mongo_uri = config.get_mongo_uri()
            
            # Get Gemini API key
            gemini_key = config.get("api_keys", {}).get("gemini")
            if not gemini_key:
                import os
                gemini_key = os.environ.get("GEMINI_API_KEY")
            
            if not gemini_key:
                # Show error and create placeholder
                layout = QVBoxLayout(self.digital_twin_page)
                error_label = QLabel("⚠️ Gemini API key not configured\n\nPlease set GEMINI_API_KEY environment variable or configure in Settings.")
                error_label.setAlignment(Qt.AlignCenter)
                error_label.setStyleSheet("color: #ef4444; font-size: 16px; padding: 40px;")
                layout.addWidget(error_label)
                return
            
            # Initialize services
            photo_service = PhotoAnalysisService(gemini_key)
            video_service = VideoAnalysisService(gemini_key)
            twin_service = DigitalTwinService(mongo_uri, gemini_key)
            delta_engine = DeltaEngine(mongo_uri)
            
            # Create Digital Twin panel
            layout = QVBoxLayout(self.digital_twin_page)
            layout.setContentsMargins(0, 0, 0, 0)
            
            self.digital_twin_panel = DigitalTwinPanel(
                photo_service,
                video_service,
                twin_service,
                delta_engine,
                parent=self
            )
            
            # Connect signals
            self.digital_twin_panel.twin_created.connect(self._on_twin_created)
            self.digital_twin_panel.delta_requested.connect(self._on_delta_requested)
            
            layout.addWidget(self.digital_twin_panel)
            
            self.show_toast("🎭 Digital Twin Builder initialized", is_error=False)
            
        except Exception as e:
            import logging
            logging.error(f"Failed to initialize Digital Twin UI: {e}", exc_info=True)
            
            # Show error UI
            layout = QVBoxLayout(self.digital_twin_page)
            error_label = QLabel(f"❌ Failed to initialize Digital Twin\n\n{str(e)}")
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet("color: #ef4444; font-size: 14px; padding: 40px;")
            layout.addWidget(error_label)
    
    def _on_twin_created(self, snapshot_id: str):
        """Handle Digital Twin creation."""
        self.show_toast(f"✅ Digital Twin created: {snapshot_id}", is_error=False)
        import logging
        logging.info(f"Digital Twin created: {snapshot_id}")
    
    def _on_delta_requested(self, target_id: str):
        """Handle timeline delta analysis request."""
        self.show_toast(f"📊 Generating delta analysis for {target_id}...", is_error=False)
        import logging
        logging.info(f"Delta analysis requested for: {target_id}")