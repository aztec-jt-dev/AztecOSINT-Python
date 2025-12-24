"""
Plugin loader for NexusOSINT.

Discovers, validates, and loads plugin manifests from YAML files.
"""

import os
import glob
from typing import List, Optional, Tuple
import yaml

from nexus_osint.core.plugin import (
    PluginManifest, 
    PluginRegistry, 
    InputType, 
    OutputFormat,
    get_registry
)
from nexus_osint.services.paths import PathService


class PluginValidationError(Exception):
    """Raised when a plugin manifest fails validation."""
    pass


class PluginLoader:
    """
    Discovers and loads plugin manifests from the plugins directory.
    """
    
    REQUIRED_FIELDS = ['name', 'version', 'category', 'command', 'args', 'input_type']
    
    def __init__(self, plugins_dir: Optional[str] = None):
        self.plugins_dir = plugins_dir or PathService.get_plugins_dir()
        self.errors: List[Tuple[str, str]] = []  # (path, error_message)
    
    def discover_manifests(self) -> List[str]:
        """
        Find all manifest.yaml files in the plugins directory.
        Returns list of absolute paths.
        """
        pattern = os.path.join(self.plugins_dir, "**", "manifest.yaml")
        return glob.glob(pattern, recursive=True)
    
    def load_manifest(self, path: str) -> Optional[PluginManifest]:
        """
        Load and validate a single manifest file.
        Returns PluginManifest on success, None on failure.
        """
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            if not data:
                self.errors.append((path, "Empty manifest file"))
                return None
            
            # Validate required fields
            for field in self.REQUIRED_FIELDS:
                if field not in data:
                    self.errors.append((path, f"Missing required field: {field}"))
                    return None
            
            # Parse enums safely
            try:
                input_type = InputType(data.get('input_type', 'custom'))
            except ValueError:
                input_type = InputType.CUSTOM
            
            try:
                output_format = OutputFormat(data.get('output_format', 'unknown'))
            except ValueError:
                output_format = OutputFormat.UNKNOWN
            
            # Create manifest
            manifest = PluginManifest(
                name=data['name'],
                version=str(data['version']),
                category=data['category'],
                description=data.get('description', ''),
                command=data['command'],
                args=data['args'] if isinstance(data['args'], list) else [data['args']],
                input_type=input_type,
                output_format=output_format,
                output_parser=data.get('output_parser', 'generic'),
                timeout=int(data.get('timeout', 300)),
                requires_auth=bool(data.get('requires_auth', False)),
                auth_env_var=data.get('auth_env_var'),
                working_dir=data.get('working_dir'),
                enabled=bool(data.get('enabled', True)),
                author=data.get('author', ''),
                homepage=data.get('homepage', ''),
                license=data.get('license', ''),
                manifest_path=path
            )
            
            return manifest
            
        except yaml.YAMLError as e:
            self.errors.append((path, f"YAML parse error: {e}"))
            return None
        except Exception as e:
            self.errors.append((path, f"Load error: {e}"))
            return None
    
    def load_all(self) -> List[PluginManifest]:
        """
        Discover and load all plugin manifests.
        Returns list of successfully loaded manifests.
        """
        self.errors.clear()
        manifests = []
        
        for path in self.discover_manifests():
            manifest = self.load_manifest(path)
            if manifest:
                manifests.append(manifest)
        
        return manifests
    
    def load_and_register(self) -> int:
        """
        Load all manifests and register them in the global registry.
        Returns count of successfully registered plugins.
        """
        registry = get_registry()
        manifests = self.load_all()
        
        for manifest in manifests:
            registry.register(manifest)
        
        return len(manifests)
    
    def get_errors(self) -> List[Tuple[str, str]]:
        """Get list of (path, error_message) tuples from last load."""
        return self.errors.copy()


def load_plugins() -> int:
    """
    Convenience function to load all plugins into the global registry.
    Returns count of loaded plugins.
    """
    loader = PluginLoader()
    return loader.load_and_register()
