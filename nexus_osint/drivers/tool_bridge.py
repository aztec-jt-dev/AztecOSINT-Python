"""
ToolExecutor - Plugin-based OSINT tool execution for NexusOSINT.

This module has been refactored from 238 lines of hardcoded tool methods
to a dynamic plugin-based system. Tools are now defined via YAML manifests
in the plugins/ directory.
"""

import subprocess
import shutil
import shlex
import os
import time
from typing import Optional, Dict, List

from nexus_osint.core.plugin import (
    PluginManifest,
    PluginExecutionResult,
    PluginRegistry,
    get_registry
)
from nexus_osint.core.plugin_loader import load_plugins, PluginLoader
from nexus_osint.services.paths import PathService


class PluginExecutor:
    """
    Executes OSINT tools defined by plugin manifests.
    Supports two execution modes:
    1. Embedded Console (Preferred): Runs process inside the app via ConsoleManager
    2. External Terminal (Fallback): Runs in system terminal (Kitty)
    """
    
    def __init__(self, console_manager=None, proxy_url: str = None):
        self.console_manager = console_manager
        self.proxy_url = proxy_url
        self.kitty_bin = shutil.which("kitty")
        self.use_embedded = True
        
        # Load plugins on initialization
        self._ensure_plugins_loaded()
    
    def _ensure_plugins_loaded(self) -> None:
        """Ensure plugins are loaded into the registry."""
        registry = get_registry()
        if len(registry) == 0:
            loader = PluginLoader()
            count = loader.load_and_register()
            if loader.errors:
                for path, error in loader.errors:
                    print(f"[PluginExecutor] Warning: {path} - {error}")
            print(f"[PluginExecutor] Loaded {count} plugins")
    
    def set_console_manager(self, manager) -> None:
        """Set the console manager for embedded execution."""
        self.console_manager = manager

    def set_proxy(self, url: str) -> None:
        """Set proxy URL for tool execution."""
        self.proxy_url = url
    
    def get_registry(self) -> PluginRegistry:
        """Get the plugin registry."""
        return get_registry()
    
    def list_plugins(self) -> List[PluginManifest]:
        """List all available plugins."""
        return get_registry().list_all()
    
    def list_by_category(self, category: str) -> List[PluginManifest]:
        """List plugins by category."""
        return get_registry().get_by_category(category)
    
    def list_categories(self) -> List[str]:
        """List all plugin categories."""
        return get_registry().list_categories()
    
    def get_plugin(self, name: str) -> Optional[PluginManifest]:
        """Get a plugin by name."""
        return get_registry().get(name)
    
    def execute(self, plugin_name: str, target: str, execution_config: Dict = None) -> Optional[PluginExecutionResult]:
        """
        Execute a plugin by name with the given target.
        
        Args:
            plugin_name: Name of the plugin to execute (case-insensitive)
            target: Target input (username, email, domain, etc.)
            execution_config: Optional config dict with 'mode' and 'args'
        
        Returns:
            PluginExecutionResult on success, None if plugin not found
        """
        plugin = get_registry().get(plugin_name)
        if not plugin:
            print(f"[PluginExecutor] Plugin not found: {plugin_name}")
            return None
        
        return self.execute_plugin(plugin, target, execution_config)
    
    def execute_plugin(self, plugin: PluginManifest, target: str, execution_config: Dict = None) -> PluginExecutionResult:
        """
        Execute a plugin manifest with the given target.
        
        Args:
            plugin: PluginManifest to execute
            target: Target input
        
        Returns:
            PluginExecutionResult with execution details
        """
        start_time = time.time()
        output_dir = PathService.get_results_dir()
        tools_dir = PathService.get_tools_dir()
        
        # Build command args with interpolation
        args = []
        for arg in plugin.args:
            interpolated = (arg
                .replace("{target}", target)
                .replace("{output_dir}", output_dir)
                .replace("{tools_dir}", tools_dir)
            )
            args.append(interpolated)
        
        # Build full command
        command = plugin.command
        title = f"{plugin.name}: {target}"
        
        # Prepare environment
        env = {}
        if self.proxy_url:
            env["HTTP_PROXY"] = self.proxy_url
            env["HTTPS_PROXY"] = self.proxy_url
            env["ALL_PROXY"] = self.proxy_url
        
        # Check for auth requirements
        if plugin.requires_auth and plugin.auth_env_var:
            auth_value = os.environ.get(plugin.auth_env_var)
            if auth_value:
                env[plugin.auth_env_var] = auth_value
            else:
                return PluginExecutionResult(
                    plugin_name=plugin.name,
                    success=False,
                    exit_code=-1,
                    error_message=f"Missing required auth: {plugin.auth_env_var}",
                    duration_seconds=time.time() - start_time
                )
        
        # Determine execution mode
        # Priority: Config > Manifest > Global Preference
        requested_mode = (execution_config or {}).get("mode", "").lower()
        if not requested_mode:
            requested_mode = getattr(plugin, 'execution_mode', 'both')
            
        use_kitty = False
        if requested_mode == "kitty":
            use_kitty = True
        elif requested_mode == "embedded":
            use_kitty = False
        else:
            # "both" or unspecified - use global preference or fallback
            if self.console_manager and self.use_embedded:
                use_kitty = False
            else:
                use_kitty = True

        # Execute via appropriate backend
        try:
            if not use_kitty and self.console_manager:
                # Run in embedded console
                self.console_manager.run_command(title, command, args, env=env or None)
                
                return PluginExecutionResult(
                    plugin_name=plugin.name,
                    success=True,
                    exit_code=0,  # Will be updated by console manager
                    output_path=output_dir,
                    duration_seconds=time.time() - start_time
                )
            elif use_kitty and self.kitty_bin:
                # Run in Kitty terminal
                # For Kitty, we want to start in the app dir or tool dir
                cwd = plugin.working_dir if plugin.working_dir else os.getcwd()
                
                # Command to launch new tab
                cmd = [self.kitty_bin, "@", "launch", "--type=tab", f"--tab-title={title}", "--hold", f"--cwd={cwd}"]
                cmd.append(command)
                cmd.extend(args)
                
                # We don't capture output here because it's interactive
                # Ideally, we should tee the output or use kitty's pipe feature, 
                # but for now we just launch it.
                result = subprocess.run(
                    cmd, 
                    check=False, 
                    env={**os.environ, **env} if env else None,
                    capture_output=False, # Don't capture, let it show in terminal
                    timeout=5 # Just launching shouldn't take long
                )
                
                return PluginExecutionResult(
                    plugin_name=plugin.name,
                    success=result.returncode == 0,
                    exit_code=result.returncode,
                    output_path=output_dir, # User must manually save/import for now
                    duration_seconds=time.time() - start_time
                )
            else:
                # Fallback to direct subprocess if no UI available
                if not self.use_embedded: # Was explicitly requested but no Kitty
                     # ... (keep existing fallback logic logic roughly same but just standard subprocess)
                     pass
                     
                cmd = [command] + args
                
                result = subprocess.run(
                    cmd, 
                    check=False, 
                    env={**os.environ, **env} if env else None,
                    capture_output=True,
                    text=True,
                    timeout=plugin.timeout
                )
                
                return PluginExecutionResult(
                    plugin_name=plugin.name,
                    success=result.returncode == 0,
                    exit_code=result.returncode,
                    output_path=output_dir,
                    duration_seconds=time.time() - start_time,
                    raw_stdout=result.stdout,
                    raw_stderr=result.stderr
                )
                    
        except subprocess.TimeoutExpired:
            return PluginExecutionResult(
                plugin_name=plugin.name,
                success=False,
                exit_code=-1,
                error_message=f"Execution timed out after {plugin.timeout}s",
                duration_seconds=plugin.timeout
            )
        except Exception as e:
            return PluginExecutionResult(
                plugin_name=plugin.name,
                success=False,
                exit_code=-1,
                error_message=str(e),
                duration_seconds=time.time() - start_time
            )


# Backward compatibility alias
ToolExecutor = PluginExecutor