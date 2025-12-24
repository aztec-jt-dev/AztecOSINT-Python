
import os
import json
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtCore import QUrl, QObject, Slot, Signal

from nexus_osint.controllers.graph_controller import GraphController
from nexus_osint.services.paths import PathService

class GraphBridge(QObject):
    """Bridge for JS <-> Python communication."""
    
    def __init__(self, controller, view):
        super().__init__()
        self.controller = controller
        self.view = view

    @Slot(str)
    def expand_node(self, node_id):
        # Triggered when a node is clicked in JS
        print(f"Expanding node: {node_id}")
        # Logic to fetch more nodes would go here
        
    @Slot(str)
    def context_menu(self, node_id):
        # Triggered on right click
        print(f"Context menu for: {node_id}")
        # We can emit a signal to the view to show a menu at cursor pos
        self.view.show_context_menu_signal.emit(node_id)

    @Slot()
    def on_graph_ready(self):
        print("Graph is ready. Loading initial data...")
        data = self.controller.get_initial_graph()
        self.view.update_graph(data)

class GraphView(QWidget):
    show_context_menu_signal = Signal(str)

    def __init__(self, controller: GraphController, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.init_ui()

    def init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.web_view = QWebEngineView()
        self.web_view.setStyleSheet("background-color: #0f172a;")
        
        # Setup Channel
        self.channel = QWebChannel()
        self.bridge = GraphBridge(self.controller, self)
        self.channel.registerObject("bridge", self.bridge)
        self.web_view.page().setWebChannel(self.channel)
        
        # Load Page
        # Assuming nexus_osint is mapped or using absolute path
        # Let's construct absolute path to html
        # Using PathService or relative to this file
        
        # Hardcoding path for reliability in this context
        html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../routes/html/graph.html"))
        self.web_view.load(QUrl.fromLocalFile(html_path))
        
        self.layout.addWidget(self.web_view)

        # Connect internal signal
        self.show_context_menu_signal.connect(self.handle_context_menu)

    def update_graph(self, data):
        """Push data to JS."""
        json_data = json.dumps(data)
        script = f"updateGraph({json_data});"
        self.web_view.page().runJavaScript(script)

    def handle_context_menu(self, node_id):
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QCursor
        
        menu = QMenu(self)
        action_run = menu.addAction(f"Run Tools on {node_id}")
        action_details = menu.addAction("View Details")
        
        action = menu.exec(QCursor.pos())
        
        if action == action_run:
            QMessageBox.information(self, "Plugin Execution", f"Would run plugins on {node_id}")
        elif action == action_details:
             QMessageBox.information(self, "Details", f"Details for {node_id}")
