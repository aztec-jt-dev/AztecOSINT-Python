"""
Plugin system for NexusOSINT.

Defines the core data structures for the plugin architecture,
enabling dynamic loading of OSINT tools via YAML manifests.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


class InputType(Enum):
    """Supported input types for OSINT tools."""
    USERNAME = "username"
    EMAIL = "email"
    PHONE = "phone"
    DOMAIN = "domain"
    IP = "ip"
    URL = "url"
    NAME = "name"
    KEYWORD = "keyword"
    CUSTOM = "custom"


class OutputFormat(Enum):
    """Supported output formats from OSINT tools."""
    JSON = "json"
    CSV = "csv"
    TXT = "txt"
    XML = "xml"
    HTML = "html"
    UNKNOWN = "unknown"


@dataclass
class PluginManifest:
    """
    Represents the manifest definition of an OSINT tool plugin.
    Loaded from YAML files in the plugins/ directory.
    """
    name: str
    version: str
    category: str
    description: str
    command: str
    args: List[str]
    input_type: InputType
    output_format: OutputFormat
    output_parser: str = "generic"
    timeout: int = 300  # seconds
    requires_auth: bool = False
    auth_env_var: Optional[str] = None
    working_dir: Optional[str] = None
    enabled: bool = True
    
    # v2.0 Fields
    execution_mode: str = "both"  # "kitty", "embedded", or "both"
    help_commands: List[Dict[str, str]] = field(default_factory=list)
    help_text: Optional[str] = None
    
    # Metadata
    author: str = ""
    homepage: str = ""
    license: str = ""
    
    # Path to manifest file (set by loader)
    manifest_path: str = ""

    def get_command_args(self, target: str, output_dir: str) -> List[str]:
        """
        Interpolates placeholders in args with actual values.
        Supported placeholders: {target}, {output_dir}
        """
        interpolated = []
        for arg in self.args:
            interpolated.append(
                arg.replace("{target}", target)
                   .replace("{output_dir}", output_dir)
            )
        return interpolated


@dataclass
class PluginExecutionResult:
    """Result of executing a plugin."""
    plugin_name: str
    success: bool
    exit_code: int
    output_path: Optional[str] = None
    error_message: Optional[str] = None
    duration_seconds: float = 0.0
    raw_stdout: str = ""
    raw_stderr: str = ""


class PluginRegistry:
    """
    Singleton registry for all loaded plugins.
    Provides lookup by name and category.
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._plugins: Dict[str, PluginManifest] = {}
            cls._instance._by_category: Dict[str, List[str]] = {}
        return cls._instance
    
    def register(self, manifest: PluginManifest) -> None:
        """Register a plugin manifest."""
        key = manifest.name.lower()
        self._plugins[key] = manifest
        
        # Index by category
        if manifest.category not in self._by_category:
            self._by_category[manifest.category] = []
        if key not in self._by_category[manifest.category]:
            self._by_category[manifest.category].append(key)
    
    def get(self, name: str) -> Optional[PluginManifest]:
        """Get a plugin by name (case-insensitive)."""
        return self._plugins.get(name.lower())
    
    def get_by_category(self, category: str) -> List[PluginManifest]:
        """Get all plugins in a category."""
        keys = self._by_category.get(category, [])
        return [self._plugins[k] for k in keys if k in self._plugins]
    
    def list_all(self) -> List[PluginManifest]:
        """List all registered plugins."""
        return list(self._plugins.values())
    
    def list_categories(self) -> List[str]:
        """List all available categories."""
        return list(self._by_category.keys())
    
    def list_enabled(self) -> List[PluginManifest]:
        """List only enabled plugins."""
        return [p for p in self._plugins.values() if p.enabled]
    
    def clear(self) -> None:
        """Clear all registered plugins (useful for testing)."""
        self._plugins.clear()
        self._by_category.clear()
    
    def __len__(self) -> int:
        return len(self._plugins)


# Convenience function
def get_registry() -> PluginRegistry:
    """Get the global plugin registry instance."""
    return PluginRegistry()
