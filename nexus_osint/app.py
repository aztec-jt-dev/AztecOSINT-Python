import sys
import os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from nexus_osint.views.main_window import MainWindow
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.config import ConfigService
from nexus_osint.services.dep_manager import DependencyManager
from nexus_osint.views.splash import InitializationSplash
from nexus_osint.server import start_server

class ServerThread(QThread):
    """Background thread for FastAPI server."""
    def run(self):
        start_server()

class InitWorker(QThread):
    finished = Signal(bool)
    status = Signal(str)
    progress = Signal(int)

    def run(self):
        manager = DependencyManager()
        # Connect internal manager signals to worker signals
        manager.status_update.connect(self.status.emit)
        manager.progress_update.connect(self.progress.emit)
        manager.run_checks()
        self.finished.emit(True)

def main():
    # Fix for certain Linux graphics drivers and WebEngine
    os.environ["QTWEBENGINE_DISABLE_GPU"] = "1"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --disable-software-rasterizer"
    
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    
    app = QApplication(sys.argv)
    app.setApplicationName("NexusOSINT")
    
    # 1. Show Splash
    splash = InitializationSplash()
    splash.show()
    
    # 2. Config 
    config = ConfigService()
    
    # 3. Start API Server
    server_thread = ServerThread()
    server_thread.start()
    
    # 4. Background Initialization
    worker = InitWorker()
    worker.status.connect(splash.update_status)
    worker.progress.connect(splash.update_progress)
    
    # Store references to prevent garbage collection
    app._main_window = None
    app._controller = None
    app._server_thread = server_thread
    
    def start_main_app():
        # Use a small delay to ensure splash is done and garbage collected
        try:
            print("[AppInit] Starting main app...")
            splash.hide()
            print("[AppInit] Splash hidden")
            
            print("[AppInit] Config loaded")
            
            print("[AppInit] Creating MainWindow...")
            app._main_window = MainWindow()
            print("[AppInit] MainWindow created")
            
            # Initialize Database
            print("[AppInit] Initializing database connection...")
            db_host = config.get("db_host")
            db_user = config.get("db_user")
            db_pass = config.get("db_pass")
            
            try:
                if db_pass and db_host and db_user:
                    db = OSINTDatabase(host=db_host, user=db_user, pw=db_pass)
                    app._main_window.update_db_status(True, "Connected to Atlas")
                else:
                    db = OSINTDatabase(connection_string="mongodb://localhost:27017/")
                    app._main_window.update_db_status(True, "Connected to Local")
            except Exception as e:
                print(f"[AppInit] Database error: {e}")
                try:
                    db = OSINTDatabase(connection_string="mongodb://localhost:27017/")
                    app._main_window.update_db_status(True, "Fallback to Local")
                except:
                    print("[AppInit] FATAL: No database available")
                    db = OSINTDatabase(connection_string="mongodb://localhost:27017/")  # Allow app to start
            
            # Initialize specialized controllers with DI
            print("[AppInit] Initializing controllers...")
            from nexus_osint.controllers import (
                PluginController,
                DatabaseController,
                SessionController,
                MainController
            )
            
            plugin_ctrl = PluginController(app._main_window.console_manager)
            db_ctrl = DatabaseController(db)
            session_ctrl = SessionController(db)
            
            # Create MainController with injected dependencies
            print("[AppInit] Creating MainController with DI...")
            app._controller = MainController(
                view=app._main_window,
                plugin_controller=plugin_ctrl,
                database_controller=db_ctrl,
                session_controller=session_ctrl,
                config_service=config
            )
            print("[AppInit] Controller created")
            
            print("[AppInit] Showing window...")
            app._main_window.show()
            
            # Show toast for server
            app._main_window.toast.show_message("API Server running at http://127.0.0.1:8000")
            
            print("[AppInit] Window shown - initialization complete!")
            splash.deleteLater()
        except Exception as e:
            import traceback
            print(f"[AppInit] CRASH: {e}")
            traceback.print_exc()

    worker.finished.connect(lambda: QTimer.singleShot(500, start_main_app))
    worker.start()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
