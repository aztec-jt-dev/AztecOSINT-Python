"""
PluginController - Concrete Implementation of IPluginController

Manages the complete lifecycle of plugins including installation from Git repositories,
updates, deletion, and listing. Delegates to PluginManager and DependencyInstaller
for low-level operations.

This class extracts plugin management logic from the God Object MainController.
"""

from typing import Dict, Any, List, Optional
import os
import threading
from nexus_osint.controllers.interfaces.i_plugin_controller import IPluginController
from nexus_osint.services.plugin_manager import PluginManager
from nexus_osint.services.dependency_installer import DependencyInstaller
from nexus_osint.services.logger import app_logger


class PluginController(IPluginController):
    """
    Concrete implementation of plugin lifecycle management.
    
    Responsibilities:
    - Clone plugins from Git repositories
    - Install plugin dependencies
    - Update existing plugins
    - Delete plugins
    - List and query installed plugins
    """
    
    def __init__(self, console_manager: Any):
        """
        Initialize PluginController.
        
        Args:
            console_manager: Console manager for displaying installation progress
        """
        self.plugin_manager = PluginManager()
        self.console_manager = console_manager
        self.dependency_installer = DependencyInstaller(console_manager)
    
    def install_plugin(self, url: str, branch: str = "main") -> Dict[str, Any]:
        """
        Install a plugin from a Git repository.
        
        This method:
        1. Clones the repository
        2. Generates manifest if not present
        3. Installs dependencies
        
        Args:
            url: Git repository URL
            branch: Branch to clone (default: "main")
            
        Returns:
            Dict with:
                - success: bool
                - name: str (plugin name)
                - path: str (installation directory)
                - error: Optional[str]
                - draft_manifest: Optional[Dict]
        """
        try:
            app_logger.info(f"Installing plugin from {url} (branch: {branch})")
            
            # Clone repository
            result = self.plugin_manager.install_plugin(url, branch)
            
            if not result['success']:
                app_logger.error(f"Plugin clone failed: {result.get('error')}")
                return result
            
            plugin_name = result['name']
            install_dir = result['path']
            manifest = result.get('draft_manifest')
            
            # Determine installation command
            install_cmd = "echo 'No install required'"
            if manifest:
                install_cmd = manifest.get('install_cmd', install_cmd)
            elif os.path.exists(os.path.join(install_dir, "requirements.txt")):
                install_cmd = "pip install -r requirements.txt"
            
            app_logger.info(f"Installing dependencies for {plugin_name}")
            
            # Install dependencies
            dep_result = self.dependency_installer.install_dependencies(
                plugin_name, 
                install_dir, 
                install_cmd
            )
            
            if not dep_result['success']:
                app_logger.warning(f"Dependency installation may have issues: {dep_result}")
            
            # Save manifest if generated
            if manifest:
                import yaml
                manifest_path = os.path.join(install_dir, "_plugin.yaml")
                with open(manifest_path, 'w') as f:
                    yaml.dump(manifest, f)
                app_logger.info(f"Saved draft manifest to {manifest_path}")
            
            result['dependency_install'] = dep_result
            app_logger.info(f"Plugin {plugin_name} installed successfully")
            
            return result
            
        except Exception as e:
            app_logger.error(f"Plugin installation failed: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }
    
    def delete_plugin(self, name: str) -> bool:
        """
        Delete an installed plugin.
        
        Args:
            name: Plugin name
            
        Returns:
            True if successful, False otherwise
        """
        try:
            app_logger.info(f"Deleting plugin: {name}")
            success = self.plugin_manager.delete_plugin(name)
            
            if success:
                app_logger.info(f"Plugin {name} deleted successfully")
            else:
                app_logger.warning(f"Failed to delete plugin {name}")
            
            return success
            
        except Exception as e:
            app_logger.error(f"Plugin deletion failed: {e}", exc_info=True)
            return False
    
    def update_plugin(self, name: str) -> bool:
        """
        Update a plugin to the latest version.
        
        Performs a git pull in the plugin directory.
        
        Args:
            name: Plugin name
            
        Returns:
            True if successful, False otherwise
        """
        try:
            app_logger.info(f"Updating plugin: {name}")
            success = self.plugin_manager.update_plugin(name)
            
            if success:
                app_logger.info(f"Plugin {name} updated successfully")
            else:
                app_logger.warning(f"Failed to update plugin {name}")
            
            return success
            
        except Exception as e:
            app_logger.error(f"Plugin update failed: {e}", exc_info=True)
            return False
    
    def get_plugin_list(self) -> List[Dict[str, Any]]:
        """
        Get list of all installed plugins.
        
        Returns:
            List of plugin metadata dictionaries
        """
        try:
            plugins = self.plugin_manager.list_plugins()
            app_logger.debug(f"Retrieved {len(plugins)} plugins")
            return plugins
        except Exception as e:
            app_logger.error(f"Failed to list plugins: {e}", exc_info=True)
            return []
    
    def get_plugin(self, name: str) -> Optional[Any]:
        """
        Get a specific plugin by name.
        
        Args:
            name: Plugin name
            
        Returns:
            Plugin object if found, None otherwise
        """
        try:
            plugin = self.plugin_manager.get_plugin(name)
            return plugin
        except Exception as e:
            app_logger.error(f"Failed to get plugin {name}: {e}", exc_info=True)
            return None
