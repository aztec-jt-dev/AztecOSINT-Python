import os
import shutil
import json
import logging
import subprocess
from typing import List, Dict, Optional
from datetime import datetime

from nexus_osint.core.plugin import PluginManifest, get_registry
from nexus_osint.services.paths import PathService

logger = logging.getLogger(__name__)

class PluginManager:
    """
    Manages the lifecycle of plugins: Install, Update, Remove, Enable, Disable.
    """
    
    def __init__(self):
        self.registry = get_registry()
        self._load_state()

    def _load_state(self):
        # We might persist enabled/disabled state in a JSON file
        # For now, relying on registry loading which scans directories.
        # Future: Load from plugins/state.json
        pass

    def _run_with_retry(self, cmd: List[str], cwd: str = None, retries: int = 3) -> None:
        """Execute subprocess with retry logic."""
        attempt = 0
        while attempt < retries:
            try:
                subprocess.run(cmd, check=True, cwd=cwd, capture_output=True, text=True)
                return
            except subprocess.CalledProcessError as e:
                attempt += 1
                logger.warning(f"Command failed (Attempt {attempt}/{retries}): {' '.join(cmd)}\nError: {e.stderr}")
                if attempt == retries:
                    logger.error(f"Final failure for command: {' '.join(cmd)}")
                    raise e
                import time
                time.sleep(2) # Backoff

    def install_plugin(self, repo_url: str, branch: str = "main") -> Dict:
        """
        Stage 1 of installation: Clone the repo.
        Returns metadata for the second stage (dependency install).
        """
        try:
            # Extract name from URL
            name = repo_url.split("/")[-1].replace(".git", "")
            install_dir = os.path.join(PathService.get_tools_dir(), name)
            
            logger.info(f"Initiating installation for {name} from {repo_url}")
            
            if os.path.exists(install_dir):
                logger.warning(f"Install directory exists for {name}")
                return {"success": False, "error": f"Directory {name} already exists."}
            
            # Clone with retry
            cmd = ["git", "clone", "--depth", "1", "--branch", branch, repo_url, install_dir]
            self._run_with_retry(cmd)
            
            logger.info(f"Successfully cloned {name}")
            
            # Check for manifest
            manifest_path = os.path.join(install_dir, "manifest.yaml")
            manifest_data = None
            if os.path.exists(manifest_path):
                # Load it
                pass # Already has manifest
            else:
                # Generate draft manifest
                manifest_data = self._generate_draft_manifest(name, install_dir)
                
            return {
                "success": True, 
                "path": install_dir, 
                "name": name,
                "has_manifest": os.path.exists(manifest_path),
                "draft_manifest": manifest_data
            }
        except Exception as e:
            logger.error(f"Installation failed for {repo_url}: {e}", exc_info=True)
            return {"success": False, "error": str(e)}

    def _generate_draft_manifest(self, name: str, path: str) -> Dict:
        # Detect requirements
        reqs = []
        if os.path.exists(os.path.join(path, "requirements.txt")):
            reqs.append("pip install -r requirements.txt")
        if os.path.exists(os.path.join(path, "setup.py")):
            reqs.append("pip install .")
            
        return {
            "name": name,
            "category": "tool",
            "command": name,
            "args": ["{target}"],
            "description": "Auto-generated manifest",
            "install_cmd": " && ".join(reqs) if reqs else "echo 'No install steps detected'"
        }

    def delete_plugin(self, plugin_name: str) -> bool:
        """Remove plugin directory and entry."""
        plugin = self.registry.get(plugin_name)
        if not plugin:
            return False
            
        # Assuming plugin.working_dir is the install root
        # Be careful not to delete system paths. Only delete if in tools_dir
        tools_dir = PathService.get_tools_dir()
        if plugin.working_dir and tools_dir in plugin.working_dir:
            try:
                shutil.rmtree(plugin.working_dir)
                # Remove from registry
                # Reload registry to sync
                return True
            except Exception as e:
                logger.error(f"Failed to delete plugin {plugin_name}: {e}")
                return False
        return False

    def update_plugin(self, plugin_name: str) -> bool:
        """Git pull to update plugin."""
        plugin = self.registry.get(plugin_name)
        if not plugin or not plugin.working_dir:
            return False
            
        try:
            # Check if it's a git repo
            if not os.path.exists(os.path.join(plugin.working_dir, ".git")):
                logger.error(f"{plugin_name} is not a git repository.")
                return False
                
            cmd = ["git", "-C", plugin.working_dir, "pull"]
            self._run_with_retry(cmd)
            logger.info(f"Successfully updated {plugin_name}")
            return True
            
        except Exception as e:
            logger.error(f"Update error for {plugin_name}: {e}")
            return False

    def toggle_plugin(self, plugin_name: str, enabled: bool):
        # Implementation to rename _plugin.yaml to plugin.yaml.disabled or similar
        pass
