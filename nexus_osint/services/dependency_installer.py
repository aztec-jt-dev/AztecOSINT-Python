import subprocess
import os
import shutil
from typing import Dict

class DependencyInstaller:
    """
    Handles installation of plugin dependencies using Kitty terminal for visibility.
    """
    
    def __init__(self, console_manager=None):
        self.console_manager = console_manager
        self.kitty_bin = shutil.which("kitty")

    def install_dependencies(self, plugin_name: str, install_dir: str, install_cmd: str):
        """
        Run installation commands in a visible terminal.
        """
        title = f"Installing: {plugin_name}"
        
        # Construct a command that runs the install and waits
        # shell command: cd {dir} && {cmd} && read -p "Done"
        
        full_cmd = f"cd {install_dir} && {install_cmd} && echo 'Installation Complete. You can close this tab.' && sleep 10"
        
        if self.kitty_bin:
            # Launch in Kitty tab
            cmd = [self.kitty_bin, "@", "launch", "--type=tab", f"--tab-title={title}", "--hold", "sh", "-c", full_cmd]
            subprocess.Popen(cmd)
            return {"success": True, "method": "kitty"}
        elif self.console_manager:
            # Use embedded console
            self.console_manager.run_command(title, "sh", ["-c", full_cmd])
            return {"success": True, "method": "embedded"}
        else:
            return {"success": False, "error": "No terminal available"}
