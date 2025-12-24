from typing import Dict, Any, List, Optional
import os
import re
import json
from PySide6.QtCore import QThread, Signal, QObject
from PySide6.QtWidgets import QApplication
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.drivers.tool_bridge import ToolExecutor
from nexus_osint.services.parser import ResultParser
from nexus_osint.services.logger import app_logger
from nexus_osint.views.graph_renderer import generate_graph_html
from nexus_osint.views.canvas_renderer import generate_canvas_html
from nexus_osint.services.reporting import ReportingService

# Import controller interfaces for dependency injection
from nexus_osint.controllers.interfaces.i_plugin_controller import IPluginController
from nexus_osint.controllers.interfaces.i_database_controller import IDatabaseController
from nexus_osint.controllers.interfaces.i_session_controller import ISessionController

class WorkerSignals(QObject):
    finished = Signal()
    error = Signal(str)
    result = Signal(object)

class DatabaseWorker(QThread):
    def __init__(self, db_instance: OSINTDatabase, operation: str, **kwargs: Any):
        super().__init__()
        self.db = db_instance
        self.operation = operation
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            result = None
            if self.operation == "search":
                result = self.db.search_entities(self.kwargs.get("query"))
            elif self.operation == "add":
                result = self.db.add_or_update_entity(
                    entity_type=self.kwargs.get("type"),
                    names=self.kwargs.get("names"),
                    digital_footprint=self.kwargs.get("digital_footprint"),
                    case_id=self.kwargs.get("case_id")
                )
            elif self.operation == "connections":
                result = self.db.find_connections(
                    entity_id=self.kwargs.get("entity_id"),
                    depth=self.kwargs.get("depth", 1)
                )
            self.signals.result.emit(result)
        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.finished.emit()

class MainController:
    """
    Orchestrates logic between the UI, specialized controllers, and services.
    
    Refactored to follow Clean Architecture with dependency injection.
    Delegates plugin, database, and session operations to specialized controllers.
    """
    def __init__(
        self, 
        view: Any,
        plugin_controller: IPluginController,
        database_controller: IDatabaseController,
        session_controller: ISessionController,
        config_service: Any = None
    ):
        """
        Initialize MainController with dependency injection.
        
        Args:
            view: Main window view
            plugin_controller: Plugin management controller (injected)
            database_controller: Database operations controller (injected)
            session_controller: Session/case management controller (injected)
            config_service: Configuration service
        """
        self.view = view
        self.config_service = config_service
        
        # Inject specialized controllers
        self.plugin_controller = plugin_controller
        self.database_controller = database_controller
        self.session_controller = session_controller
        
        # Keep database reference for backward compatibility
        self.db = database_controller.get_database_instance()
        
        # Initialize components (tool bridge, parser, signals, etc.)
        self._init_components()

        

    # Initialize tool bridge and other components
    def _init_components(self):
        """Initialize tool bridge, parser, and other components."""
        proxy_url = self.config_service.get("proxy_url") if self.config_service else None
        self.tool_bridge = ToolExecutor(console_manager=self.view.console_manager, proxy_url=proxy_url)
        
        self.parser = ResultParser()
        self.parser.data_parsed.connect(self.handle_parsed_data)
        
        self.active_macro_steps = 0
        self.completed_macro_steps = 0
        
        self.canvas_nodes = []
        self.canvas_links = []
        self.processed_canvas_ids = set()
        self.search_cache: Dict[str, List[Any]] = {}

        
        # Initialize Plugin Manager
        self.plugin_manager = None
        
        # Connect Signals
        self.view.request_add_entity.connect(self.handle_add_entity)
        self.view.request_search.connect(self.handle_search)
        self.view.request_tool_execution.connect(self.handle_tool_execution)
        self.view.request_find_connections.connect(self.handle_find_connections)
        self.view.request_create_case.connect(self.handle_create_case)
        self.view.request_load_cases.connect(self.handle_load_cases)
        self.view.request_set_active_case.connect(self.handle_set_active_case)
        
        if hasattr(self.view, 'request_save_note'):
            self.view.request_save_note.connect(self.handle_save_note)
            
        # Database Management Signals
        if hasattr(self.view, 'request_db_test'):
            self.view.request_db_test.connect(self.handle_db_test)
        if hasattr(self.view, 'request_db_init'):
            self.view.request_db_init.connect(self.handle_db_init)
        if hasattr(self.view, 'request_db_reset'):
            self.view.request_db_reset.connect(self.handle_db_reset)
        if hasattr(self.view, 'request_db_backup'):
            self.view.request_db_backup.connect(self.handle_db_backup)
        if hasattr(self.view, 'request_db_stats'):
            self.view.request_db_stats.connect(self.handle_db_stats)
        if hasattr(self.view, 'request_migrate_db'):
            self.view.request_migrate_db.connect(self.handle_migration)
        if hasattr(self.view, 'request_compare_db'):
            self.view.request_compare_db.connect(self.handle_db_comparison)
            
        # Plugin Signals
        if hasattr(self.view, 'request_install_plugin'):
            self.view.request_install_plugin.connect(self.handle_install_plugin)
        if hasattr(self.view, 'request_delete_plugin'):
            self.view.request_delete_plugin.connect(self.handle_delete_plugin)
        if hasattr(self.view, 'request_update_plugin'):
            self.view.request_update_plugin.connect(self.handle_update_plugin)

        # Reporting Signals
        if hasattr(self.view, 'request_save_settings'):
            self.view.request_save_settings.connect(self.handle_save_settings)
        if hasattr(self.view, 'request_export_dossier'):
            self.view.request_export_dossier.connect(self.handle_export_dossier)
        
        # Load cases on startup
        self.handle_load_cases()
        
    def handle_install_plugin(self, url: str, branch: str):
        """Delegate plugin installation to PluginController."""
        self.view.set_loading(True, f"Cloning {url}...")
        
        result = self.plugin_controller.install_plugin(url, branch)
        
        self.view.set_loading(False)
        
        if result['success']:
            self.view.show_toast(f"Plugin {result['name']} installed successfully")
            if hasattr(self.view, 'plugin_view'):
                self.view.plugin_view.refresh_list()
        else:
            self.view.show_toast(f"Installation failed: {result.get('error')}", is_error=True)

    def handle_db_test(self, connection_details: Dict[str, str]):
        """Delegate database connection testing to DatabaseController."""
        self.view.set_loading(True, "Testing Connection...")
        
        success = self.database_controller.test_connection(connection_details)
        
        self.view.set_loading(False)
        
        if success:
            self.view.show_toast("Connection Successful!")
            if hasattr(self.view, 'database_view'):
                self.view.database_view.update_connection_status(True, "Connected")
        else:
            self.view.show_toast("Connection Failed", is_error=True)
            if hasattr(self.view, 'database_view'):
                self.view.database_view.update_connection_status(False, "Failed")

    def handle_db_init(self):
        """Delegate database initialization to DatabaseController."""
        self.view.set_loading(True, "Initializing Database...")
        try:
            self.database_controller.initialize_database()
            self.view.set_loading(False)
            self.view.show_toast("Database initialized successfully")
            self.handle_db_stats()
        except Exception as e:
            self.view.set_loading(False)
            self.view.show_toast(f"Init failed: {e}", is_error=True)

    def handle_db_reset(self):
        """Delegate database reset to DatabaseController."""
        self.view.set_loading(True, "Resetting Database...")
        try:
            self.database_controller.reset_database()
            self.view.set_loading(False)
            self.view.show_toast("Database reset successfully")
            self.handle_db_stats()
        except Exception as e:
            self.view.set_loading(False)
            self.view.show_toast(f"Reset failed: {e}", is_error=True)

    def handle_db_backup(self, path: str, fmt: str):
        """Delegate database backup to DatabaseController."""
        self.view.set_loading(True, "Exporting Backup...")
        try:
            self.database_controller.backup_database(path, fmt)
            self.view.set_loading(False)
            self.view.show_toast(f"Backup saved to {path}")
        except Exception as e:
            self.view.set_loading(False)
            self.view.show_toast(f"Backup failed: {e}", is_error=True)

    def handle_db_stats(self):
        """Delegate database stats retrieval to DatabaseController."""
        try:
            stats = self.database_controller.get_stats()
            if hasattr(self.view, 'database_view'):
                self.view.database_view.update_stats(stats)
        except Exception as e:
            app_logger.error(f"Failed to get stats: {e}")

    def handle_migration(self):
        self.view.show_toast("Migration not implemented yet.", is_error=True)

    def handle_db_comparison(self):
        self.view.show_toast("DB Comparison not implemented yet.", is_error=True)
        
    def handle_save_settings(self):
        self.view.show_toast("Save Settings not implemented yet.", is_error=True)
        
    def handle_export_dossier(self):
        self.view.show_toast("Export Dossier not implemented yet.", is_error=True)

    def handle_delete_plugin(self, name: str):
        """Delegate plugin deletion to PluginController."""
        success = self.plugin_controller.delete_plugin(name)
        if success:
            self.view.show_toast(f"Plugin {name} deleted")
            if hasattr(self.view, 'plugin_view'):
                self.view.plugin_view.refresh_list()
        else:
            self.view.show_toast(f"Failed to delete {name}", is_error=True)

    def handle_update_plugin(self, name: str):
        """Delegate plugin update to PluginController."""
        self.view.set_loading(True, f"Updating {name}...")
        
        success = self.plugin_controller.update_plugin(name)
        
        self.view.set_loading(False)
        if success:
            self.view.show_toast(f"Plugin {name} updated")
            if hasattr(self.view, 'plugin_view'):
                self.view.plugin_view.refresh_list()
        else:
            self.view.show_toast(f"Update failed for {name}", is_error=True)


    def _user_friendly_error(self, error: Any) -> str:
        err_str = str(error)
        err_str = re.sub(r'(/[a-zA-Z0-9\._-]+)+', '[INTERNAL_PATH]', err_str)
        if "connection refused" in err_str.lower():
            return "Service unreachable. Check network/proxy."
        if "connection refused" in err_str.lower():
            return "Service unreachable. Check network/proxy."
        return err_str

    def get_effective_target(self, target: str) -> str:
        if target: return target
        if self.current_case_profile:
            return self.current_case_profile.get("primary_name", "")
        return ""

    def handle_tool_execution(self, tool_name: str, target: str, extra: Optional[str] = None) -> None:
        try:
            effective_target = target
            if not effective_target and self.current_case_profile:
                # Fallback to case context based on tool input type
                plugin = self.tool_bridge.get_plugin(tool_name)
                if plugin:
                    input_type = plugin.input_type.value
                    if input_type == "email": effective_target = self.current_case_profile.get("primary_email")
                    elif input_type == "domain": effective_target = self.current_case_profile.get("primary_domain")
                    elif input_type == "phone": effective_target = self.current_case_profile.get("primary_phone")
                    elif input_type == "url": effective_target = self.current_case_profile.get("primary_url")
                    else: effective_target = self.current_case_profile.get("primary_name")
            # Parse execution config if present
            execution_config = {}
            if extra:
                try:
                    execution_config = json.loads(extra) if isinstance(extra, str) and extra.startswith("{") else {}
                except json.JSONDecodeError:
                    pass

            # Update context if tool execution was requested manually (e.g. from graph)
            effective_target = target or self.get_effective_target(target)
            
            if not effective_target and tool_name not in ["camphish", "seeker", "tshark"]:
               # Check if parsing tool that doesn't need target? No, usually valid tools need target.
               # Exception: tools that act as servers/listeners.
               pass

            if not effective_target and tool_name not in ["camphish", "seeker", "tshark"]:
                self.view.show_toast(f"No context for {tool_name}", is_error=True)
                return

            # Sanitize logging
            log_target = effective_target or "Active Tool"
            app_logger.info(f"Executing {tool_name} on {log_target}")

            # Handle macros (multi-tool sequences)
            if tool_name.startswith("macro_"):
                self.view.set_loading(True, message=f"Running Macro: {tool_name}", progress=0)
                self.completed_macro_steps = 0
                if tool_name == "macro_identity":
                    self.active_macro_steps = 3
                    self.tool_bridge.execute("sherlock", effective_target)
                    self.tool_bridge.execute("maigret", effective_target)
                    self.tool_bridge.execute("socialscan", effective_target)
                elif tool_name == "macro_email":
                    self.active_macro_steps = 2
                    self.tool_bridge.execute("holehe", effective_target)
                    self.tool_bridge.execute("h8mail", effective_target)
                elif tool_name == "macro_domain":
                    self.active_macro_steps = 3
                    self.tool_bridge.execute("amass", effective_target)
                    self.tool_bridge.execute("dnstwist", effective_target)
                    self.tool_bridge.execute("theharvester", effective_target)
                return

            self.view.set_loading(True, message=f"Launching {tool_name}...")
            
            # Plugin-based execution
            result = self.tool_bridge.execute(tool_name, effective_target, execution_config=execution_config)
            
            if result is None:
                self.view.show_toast(f"Plugin not found: {tool_name}", is_error=True)
            elif not result.success:
                self.view.show_toast(f"Tool Error: {result.error_message}", is_error=True)
            else:
                self.view.update_status(f"Launched {tool_name} for {effective_target}.")
                
        except Exception as e:
            app_logger.error(f"Tool execution failed", exc_info=True)
            self.view.show_toast(f"Tool Error: {self._user_friendly_error(e)}", is_error=True)

    def handle_db_comparison(self, target_uri: str) -> None:
        if not target_uri: return
        try:
            diff = self.db.compare_databases(target_uri)
            if hasattr(self.view, 'show_db_diff'): self.view.show_db_diff(diff)
            self.view.show_toast("Comparison Complete")
        except Exception as e:
            app_logger.error("DB Comparison Error", exc_info=True)
            self.view.show_toast(f"Failed: {self._user_friendly_error(e)}", is_error=True)

    def handle_export_dossier(self, output_path: str) -> None:
        if not self.current_case_id: return
        self.view.set_loading(True, "Generating Dossier...")
        try:
            case = self.db.get_case(self.current_case_id)
            notes = self.db.get_case_notes(self.current_case_id)
            entities = list(self.db.people_orgs.find({"case_id": self.db.ObjectId(self.current_case_id)}))
            ReportingService.generate_dossier(self.current_case_name, case, notes, entities, output_path)
            self.view.set_loading(False)
            self.view.show_toast(f"Dossier Exported")
            self.db.log_activity(self.current_case_id, "report_exported", f"Dossier saved to {output_path}")
        except Exception as e:
            self.view.set_loading(False)
            app_logger.error("Reporting Error", exc_info=True)
            self.view.show_toast(f"Export Failed", is_error=True)

    def handle_save_settings(self, settings: Dict[str, Any]) -> None:
        if not self.config_service: return
        try:
            for key, value in settings.items(): self.config_service.set(key, value)
            if "proxy_url" in settings: self.tool_bridge.set_proxy(settings["proxy_url"])
            if self.config_service.save(): self.view.show_toast("Settings Saved")
        except Exception as e:
            app_logger.error("Error saving settings", exc_info=True)

    def handle_save_note(self, content: str) -> None:
        """Delegate note saving to SessionController."""
        try:
            self.session_controller.save_note(content)
            self.view.show_toast("Note Saved")
            self.handle_load_notes()
        except Exception as e:
            app_logger.error("Save note failed", exc_info=True)
            self.view.show_toast("Failed to save note", is_error=True)

    def handle_load_notes(self) -> None:
        """Delegate note loading to SessionController."""
        if hasattr(self.view, 'update_notes_list'):
            notes = self.session_controller.load_notes()
            self.view.update_notes_list(notes)

    def handle_migration(self, target_uri: str) -> None:
        self.view.set_loading(True, "Migrating...")
        try:
            stats = self.db.migrate_data(target_uri)
            self.view.set_loading(False)
            self.view.show_toast(f"Migration Complete: {stats['migrated']} records")
        except Exception as e:
            self.view.set_loading(False)
            self.view.show_toast(f"Migration Failed", is_error=True)

    def handle_create_case(self, name: str, description: str, profile_data: Dict[str, str] = None) -> None:
        """Delegate case creation to SessionController."""
        try:
            case_id = self.session_controller.create_case(name, description, profile_data)
            self.handle_set_active_case(case_id, name)
            self.view.show_toast(f"Case Created: {name}")
            self.handle_load_cases()
        except Exception as e:
            app_logger.error("Create case failed", exc_info=True)
            self.view.show_toast("Failed to create case", is_error=True)

    def handle_load_cases(self) -> None:
        """Delegate case loading to SessionController."""
        try:
            cases = self.session_controller.load_cases()
            if hasattr(self.view, 'update_case_list'): 
                self.view.update_case_list(cases)
        except Exception as e:
            app_logger.error("Load cases failed", exc_info=True)

    def handle_set_active_case(self, case_id: str, name: str) -> None:
        """Delegate active case setting to SessionController."""
        self.session_controller.set_active_case(case_id, name)
        
        profile = self.session_controller.get_case_profile()
        
        if hasattr(self.view, 'update_case_context'): 
            self.view.update_case_context(name, profile)
        
        self.handle_load_notes()
        self.view.update_status(f"Active Case: {name}")
        self.view.show_toast(f"Switched to Case: {name}")

    def handle_parsed_data(self, result: Dict[str, Any]) -> None:
        tool = result.get('tool', 'Unknown')
        app_logger.info(f"Ingested results from {tool}")
        self.view.show_toast(f"Data Ingested: {tool}")
        if self.active_macro_steps > 0:
            self.completed_macro_steps += 1
            progress = int((self.completed_macro_steps / self.active_macro_steps) * 100)
            self.view.update_progress(progress)
            if self.completed_macro_steps >= self.active_macro_steps:
                self.view.set_loading(False, message="Macro Completed")
                self.view.show_toast("Workflow Completed Successfully")
                self.active_macro_steps = 0

    def handle_search(self, query: str) -> None:
        if not query: return
        if query in self.search_cache:
            self.view.update_entity_list(self.search_cache[query])
            return
        self.view.set_loading(True, f"Searching '{query}'...")
        self.worker = DatabaseWorker(self.db, "search", query=query)
        self.worker.signals.result.connect(lambda res: self._on_search_result(query, res))
        self.worker.signals.error.connect(lambda e: self.view.show_toast(self._user_friendly_error(e), is_error=True))
        self.worker.signals.finished.connect(lambda: self.view.set_loading(False))
        self.worker.start()

    def _on_search_result(self, query: str, results: List[Any]) -> None:
        self.search_cache[query] = results
        self.view.update_entity_list(results)
        self.view.update_status(f"Found {len(results)} matches.")

    def handle_add_entity(self, data: Dict[str, Any]) -> None:
        self.view.set_loading(True, "Saving Entity...")
        names = [{"val": data['name'], "type": "legal", "confidence": {"score": data['confidence'], "source_id": None}}]
        df = {"emails": [{"address": e, "confidence": {"score": 0.9}} for e in data['emails']], "phones": []}
        case_id = self.session_controller.get_active_case_id()
        self.worker = DatabaseWorker(self.db, "add", type=data['type'], names=names, digital_footprint=df, case_id=case_id)
        self.worker.signals.result.connect(lambda oid: self.view.show_toast(f"Entity saved: {oid}"))
        self.worker.signals.error.connect(lambda e: self.view.show_toast(self._user_friendly_error(e), is_error=True))
        self.worker.signals.finished.connect(lambda: self.view.set_loading(False))
        self.worker.start()

    def handle_find_connections(self, entity_id: str) -> None:
        self.view.set_loading(True, "Tracing...")
        self.worker = DatabaseWorker(self.db, "connections", entity_id=entity_id, depth=2)
        self.worker.signals.result.connect(lambda res: self._process_graph_data(entity_id, res))
        self.worker.signals.error.connect(lambda e: self.view.show_toast(self._user_friendly_error(e), is_error=True))
        self.worker.signals.finished.connect(lambda: self.view.set_loading(False))
        self.worker.start()

    def _process_graph_data(self, root_id: str, results: List[Any]) -> None:
        if not results:
            self.view.update_status("No connections found.")
            return
        root = results[0]
        r_oid = str(root.get('_id'))
        if r_oid not in self.processed_canvas_ids:
            self.canvas_nodes.append({"id": r_oid, "label": root.get('names', [{}])[0].get('val', 'Unknown'), "group": root.get('type', 'object'), "color": "#f87171"})
            self.processed_canvas_ids.add(r_oid)
        for conn in root.get('connections', []):
            c_oid = str(conn.get('_id'))
            if c_oid not in self.processed_canvas_ids:
                self.canvas_nodes.append({"id": c_oid, "label": conn.get('names', [{}])[0].get('val', 'Unknown'), "group": conn.get('type', 'object'), "color": "#4ade80"})
                self.processed_canvas_ids.add(c_oid)
            link = {"source": r_oid, "target": c_oid}
            if link not in self.canvas_links: self.canvas_links.append(link)
        self.view.update_graph_view(generate_canvas_html(self.canvas_nodes, self.canvas_links))
        self.view.update_status(f"Canvas updated: {len(self.canvas_nodes)} nodes.")