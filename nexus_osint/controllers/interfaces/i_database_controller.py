"""
IDatabaseController - Interface for Database Operations

This interface defines the contract for all database-related operations,
including connection management, entity CRUD, and administrative tasks.

Following the Interface Segregation Principle (ISP), this interface
focuses on database operations and data persistence.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class IDatabaseController(ABC):
    """
    Abstract interface for database operations and management.
    
    Responsibilities:
    - Connection testing and management
    - Database initialization and schema management
    - Entity CRUD operations
    - Backup and restore operations
    - Statistics and monitoring
    """
    
    @abstractmethod
    def test_connection(self, connection_details: Dict[str, str]) -> bool:
        """
        Test database connection with provided credentials.
        
        Args:
            connection_details: Dict containing:
                - host: str - Database host
                - user: str - Username
                - pass: str - Password
                
        Returns:
            True if connection successful, False otherwise
            
        Raises:
            DatabaseConnectionError: If connection fails
        """
        pass
    
    @abstractmethod
    def initialize_database(self) -> None:
        """
        Initialize database schema and seed sample data.
        
        Creates necessary collections, indexes, and inserts sample data
        for testing and development.
        
        Raises:
            DatabaseInitializationError: If initialization fails
        """
        pass
    
    @abstractmethod
    def reset_database(self) -> None:
        """
        Reset database by dropping all collections and re-initializing schema.
        
        WARNING: This is a destructive operation that cannot be undone.
        
        Raises:
            DatabaseResetError: If reset fails
        """
        pass
    
    @abstractmethod
    def backup_database(self, path: str, format: str = "json") -> None:
        """
        Create a backup of the database.
        
        Args:
            path: Filesystem path to save backup
            format: Backup format ("json" or "bson")
            
        Raises:
            DatabaseBackupError: If backup fails
        """
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """
        Retrieve database statistics.
        
        Returns:
            Dict containing:
                - total_entities: int
                - total_cases: int
                - total_documents: int
                - storage_size: int (bytes)
                - last_backup: Optional[datetime]
        """
        pass
    
    @abstractmethod
    def search_entities(self, query: str) -> List[Any]:
        """
        Search for entities matching the query.
        
        Args:
            query: Search query string
            
        Returns:
            List of matching entity documents
        """
        pass
    
    @abstractmethod
    def add_entity(self, data: Dict[str, Any]) -> str:
        """
        Add a new entity to the database.
        
        Args:
            data: Entity data dictionary containing:
                - type: str ("person", "org", "object", "network")
                - name: str
                - confidence: float
                - emails: List[str]
                - additional metadata
                
        Returns:
            Entity ID (ObjectId as string)
            
        Raises:
            EntityValidationError: If data is invalid
        """
        pass
    
    @abstractmethod
    def find_connections(self, entity_id: str, depth: int = 2) -> List[Any]:
        """
        Find connections to an entity using graph traversal.
        
        Args:
            entity_id: Entity ID to start from
            depth: Maximum traversal depth (default: 2)
            
        Returns:
            List of connected entity documents
        """
        pass
    
    @abstractmethod
    def get_database_instance(self) -> Any:
        """
        Get the underlying database instance for advanced operations.
        
        Returns:
            OSINTDatabase instance
            
        Note:
            This method provides escape hatch for operations not covered
            by the interface. Use with caution as it breaks abstraction.
        """
        pass
