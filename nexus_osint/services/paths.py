import os
import sys

class PathService:
    @staticmethod
    def get_project_root() -> str:
        """Returns the absolute path to the project root."""
        # Check if running as a script or frozen exe
        if getattr(sys, 'frozen', False):
            return os.path.dirname(sys.executable)
        
        # Assume we are in nexus_osint/services/paths.py, go up 2 levels
        current_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.dirname(os.path.dirname(current_dir))

    @staticmethod
    def get_tools_dir() -> str:
        return os.path.join(PathService.get_project_root(), "tools")

    @staticmethod
    def get_results_dir() -> str:
        path = os.path.join(PathService.get_project_root(), "results")
        if not os.path.exists(path):
            # Set restrictive permissions: 0700 (owner only)
            os.makedirs(path, mode=0o700)
        return path

    @staticmethod
    def get_tool_script(tool_dir_name: str, script_name: str) -> str:
        return os.path.join(PathService.get_tools_dir(), tool_dir_name, script_name)

    @staticmethod
    def get_plugins_dir() -> str:
        """Returns the path to the plugins directory."""
        return os.path.join(PathService.get_project_root(), "plugins")

    @staticmethod
    def get_plugin_manifest(category: str, name: str) -> str:
        """Returns the path to a specific plugin manifest."""
        return os.path.join(PathService.get_plugins_dir(), category, name, "manifest.yaml")

