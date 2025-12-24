"""
DatabaseController - Concrete Implementation of IDatabaseController

Manages all database operations including connection management, entity CRUD,
backups, and administrative tasks. Provides thread-safe async operations using
DatabaseWorker for non-blocking UI.

This class extracts database management logic from the God Object MainController.
"""

from typing import Dict, Any, List, Optional
from PySide6.QtCore import QThread, Signal, QObject
from nexus_osint.controllers.interfaces.i_database_controller import IDatabaseController
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.logger import app_logger


class WorkerSignals(QObject):
    """Signals for async database operations."""
    finished = Signal()
    error = Signal(str)
    result = Signal(object)


class DatabaseWorker(QThread):
    """Background worker for database operations to prevent UI freezing."""
    
    def __init__(self, db_instance: OSINTDatabase, operation: str, **kwargs: Any):
        super().__init__()
        self.db = db_instance
        self.operation = operation
        self.kwargs = kwargs
        self.signals = WorkerSignals()
    
    def run(self) -> None:
        """Execute the database operation."""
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
            elif self.operation == "stats":
                result = self.kwargs.get("db").get_stats()
            
            self.signals.result.emit(result)
        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.finished.emit()


class DatabaseController(IDatabaseController):
    """
    Concrete implementation of database management operations.
    
    Responsibilities:
    - Connection testing and management
    - Entity CRUD operations
    - Database administrative tasks
    - Async operations for UI responsiveness
    """
    
    def __init__(self, db_instance: Optional[OSINTDatabase] = None):
        """
        Initialize DatabaseController.
        
        Args:
            db_instance: Optional pre-configured database instance
        """
        self.db = db_instance
        self._workers: List[DatabaseWorker] = []
    
    def set_database_instance(self, db_instance: OSINTDatabase) -> None:
        """
        Set or update the database instance.
        
        Args:
            db_instance: Configured database instance
        """
        self.db = db_instance
    
    def test_connection(self, connection_details: Dict[str, str]) -> bool:
        """
        Test database connection with provided credentials.
        
        Args:
            connection_details: Dict with host, user, pass keys
            
        Returns:
            True if connection successful, False otherwise
        """
        try:
            host = connection_details.get("host")
            user = connection_details.get("user")
            pw = connection_details.get("pass")
            
            # Attempt to create temporary connection
            temp_db = OSINTDatabase(host=host, user=user, pw=pw)
            
            app_logger.info("Database connection test successful")
            return True
            
        except Exception as e:
            app_logger.error(f"Database connection test failed: {e}", exc_info=True)
            return False
    
    def initialize_database(self) -> None:
        """
        Initialize database schema and seed sample data.
        
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            app_logger.info("Initializing database schema")
            
            # Ensure schema version
            self.db._ensure_schema_version()
            
            # Seed sample data
            from nexus_osint.models.sample_data import seed_sample_data
            seed_sample_data(self.db)
            
            app_logger.info("Database initialized successfully")
            
        except Exception as e:
            app_logger.error(f"Database initialization failed: {e}", exc_info=True)
            raise
    
    def reset_database(self) -> None:
        """
        Reset database by dropping all collections.
        
        WARNING: Destructive operation!
        
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            app_logger.warning("Resetting database - all data will be lost")
            
            # Drop collections
            self.db.db.drop_collection("people_orgs")
            self.db.db.drop_collection("cases")
            self.db.db.drop_collection("documents")
            self.db.db.drop_collection("case_notes")
            self.db.db.drop_collection("audit_logs")
            self.db.db.drop_collection("system_info")
            
            # Re-initialize schema
            self.db._ensure_schema_version()
            
            app_logger.info("Database reset complete")
            
        except Exception as e:
            app_logger.error(f"Database reset failed: {e}", exc_info=True)
            raise
    
    def backup_database(self, path: str, format: str = "json") -> None:
        """
        Create database backup.
        
        Args:
            path: Filesystem path to save backup
            format: Backup format ("json" or "bson")
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            app_logger.info(f"Creating database backup to {path}")
            
            import json
            data = {
                "entities": list(self.db.people_orgs.find({}, {"_id": 0})),
                "cases": list(self.db.cases.find({}, {"_id": 0})),
                "documents": list(self.db.documents.find({}, {"_id": 0})),
                "notes": list(self.db.case_notes.find({}, {"_id": 0}))
            }
            
            with open(path, 'w') as f:
                json.dump(data, f, indent=2, default=str)
            
            app_logger.info(f"Backup saved to {path}")
            
        except Exception as e:
            app_logger.error(f"Database backup failed: {e}", exc_info=True)
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get database statistics.
        
        Returns:
            Dict with collection counts and metadata
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            stats = self.db.get_stats()
            return stats
        except Exception as e:
            app_logger.error(f"Failed to get database stats: {e}", exc_info=True)
            return {}
    
    def search_entities(self, query: str) -> List[Any]:
        """
        Search for entities matching query.
        
        Args:
            query: Search query string
            
        Returns:
            List of matching entities
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            results = self.db.search_entities(query)
            app_logger.debug(f"Search '{query}' returned {len(results)} results")
            return results
        except Exception as e:
            app_logger.error(f"Entity search failed: {e}", exc_info=True)
            return []
    
    def add_entity(self, data: Dict[str, Any]) -> str:
        """
        Add new entity to database.
        
        Args:
            data: Entity data with type, name, confidence, emails, etc.
            
        Returns:
            Entity ID as string
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            # Transform data to database format
            names = [{
                "val": data['name'],
                "type": "legal",
                "confidence": {
                    "score": data.get('confidence', 0.9),
                    "source_id": None
                }
            }]
            
            digital_footprint = {
                "emails": [{
                    "address": email,
                    "confidence": {"score": 0.9}
                } for email in data.get('emails', [])],
                "phones": []
            }
            
            entity_id = self.db.add_or_update_entity(
                entity_type=data['type'],
                names=names,
                digital_footprint=digital_footprint,
                case_id=data.get('case_id')
            )
            
            app_logger.info(f"Added entity: {entity_id}")
            return str(entity_id)
            
        except Exception as e:
            app_logger.error(f"Failed to add entity: {e}", exc_info=True)
            raise
    
    def find_connections(self, entity_id: str, depth: int = 2) -> List[Any]:
        """
        Find connections to an entity using graph traversal.
        
        Args:
            entity_id: Starting entity ID
            depth: Traversal depth (default: 2)
            
        Returns:
            List of connected entities
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            connections = self.db.find_connections(entity_id, depth)
            app_logger.debug(f"Found {len(connections)} connections for {entity_id}")
            return connections
        except Exception as e:
            app_logger.error(f"Failed to find connections: {e}", exc_info=True)
            return []
    
    def get_database_instance(self) -> OSINTDatabase:
        """
        Get the underlying database instance.
        
        Returns:
            OSINTDatabase instance
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        return self.db
    
    def create_worker(self, operation: str, **kwargs) -> DatabaseWorker:
        """
        Create a background worker for async operations.
        
        Args:
            operation: Operation type ("search", "add", "connections", etc.)
            **kwargs: Operation-specific parameters
            
        Returns:
            DatabaseWorker instance ready to start
        """
        worker = DatabaseWorker(self.db, operation, **kwargs)
        self._workers.append(worker)
        return worker
