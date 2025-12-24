"""
IPluginController - Interface for Plugin Management Operations

This interface defines the contract for all plugin-related operations,
including installation, updates, deletion, and listing.

Following the Interface Segregation Principle (ISP), this interface
focuses solely on plugin lifecycle management.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class IPluginController(ABC):
    """
    Abstract interface for plugin lifecycle management.
    
    Responsibilities:
    - Install plugins from remote repositories
    - Update existing plugins
    - Delete plugins
    - List installed plugins with metadata
    """
    
    @abstractmethod
    def install_plugin(self, url: str, branch: str = "main") -> Dict[str, Any]:
        """
        Install a plugin from a Git repository.
        
        Args:
            url: Git repository URL (https or ssh)
            branch: Branch name to clone (default: "main")
            
        Returns:
            Dict containing:
                - success: bool - Installation success status
                - name: str - Plugin name
                - path: str - Installation directory path
                - error: Optional[str] - Error message if failed
                - draft_manifest: Optional[Dict] - Generated manifest data
                
        Raises:
            PluginInstallError: If installation fails
        """
        pass
    
    @abstractmethod
    def delete_plugin(self, name: str) -> bool:
        """
        Delete an installed plugin.
        
        Args:
            name: Plugin name to delete
            
        Returns:
            True if deletion successful, False otherwise
            
        Raises:
            PluginNotFoundError: If plugin doesn't exist
        """
        pass
    
    @abstractmethod
    def update_plugin(self, name: str) -> bool:
        """
        Update a plugin to the latest version from its repository.
        
        Args:
            name: Plugin name to update
            
        Returns:
            True if update successful, False otherwise
            
        Raises:
            PluginNotFoundError: If plugin doesn't exist
            PluginUpdateError: If update fails
        """
        pass
    
    @abstractmethod
    def get_plugin_list(self) -> List[Dict[str, Any]]:
        """
        Retrieve list of all installed plugins.
        
        Returns:
            List of plugin metadata dictionaries, each containing:
                - name: str
                - version: str
                - description: str
                - path: str
                - manifest: Dict (if available)
        """
        pass
    
    @abstractmethod
    def get_plugin(self, name: str) -> Optional[Any]:
        """
        Get a specific plugin by name.
        
        Args:
            name: Plugin name
            
        Returns:
            Plugin object if found, None otherwise
        """
        pass
