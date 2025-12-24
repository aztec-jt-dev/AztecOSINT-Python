"""
Tests for the Plugin System.
"""

import pytest
import os
import tempfile
from unittest.mock import patch, MagicMock

from nexus_osint.core.plugin import (
    PluginManifest, 
    PluginRegistry, 
    InputType, 
    OutputFormat,
    PluginExecutionResult,
    get_registry
)
from nexus_osint.core.plugin_loader import PluginLoader, PluginValidationError


class TestPluginManifest:
    """Tests for the PluginManifest dataclass."""
    
    def test_basic_manifest(self):
        """Test creating a basic manifest."""
        manifest = PluginManifest(
            name="TestTool",
            version="1.0.0",
            category="identity",
            description="A test tool",
            command="testtool",
            args=["{target}", "--output", "{output_dir}/out.json"],
            input_type=InputType.USERNAME,
            output_format=OutputFormat.JSON
        )
        
        assert manifest.name == "TestTool"
        assert manifest.version == "1.0.0"
        assert manifest.input_type == InputType.USERNAME
        assert manifest.timeout == 300  # Default
        assert manifest.enabled == True  # Default
    
    def test_command_interpolation(self):
        """Test argument placeholder replacement."""
        manifest = PluginManifest(
            name="Test",
            version="1.0",
            category="test",
            description="",
            command="test",
            args=["{target}", "--out", "{output_dir}/{target}.json"],
            input_type=InputType.USERNAME,
            output_format=OutputFormat.JSON
        )
        
        result = manifest.get_command_args("johndoe", "/tmp/results")
        
        assert result[0] == "johndoe"
        assert result[1] == "--out"
        assert result[2] == "/tmp/results/johndoe.json"


class TestPluginRegistry:
    """Tests for the PluginRegistry singleton."""
    
    def setup_method(self):
        """Clear registry before each test."""
        get_registry().clear()
    
    def test_singleton(self):
        """Test that registry is a singleton."""
        reg1 = get_registry()
        reg2 = get_registry()
        assert reg1 is reg2
    
    def test_register_and_get(self):
        """Test registering and retrieving plugins."""
        registry = get_registry()
        
        manifest = PluginManifest(
            name="Sherlock",
            version="0.14.4",
            category="identity",
            description="",
            command="sherlock",
            args=["{target}"],
            input_type=InputType.USERNAME,
            output_format=OutputFormat.TXT
        )
        
        registry.register(manifest)
        
        result = registry.get("sherlock")  # Case-insensitive
        assert result is not None
        assert result.name == "Sherlock"
    
    def test_get_by_category(self):
        """Test getting plugins by category."""
        registry = get_registry()
        
        for name in ["Sherlock", "Maigret"]:
            registry.register(PluginManifest(
                name=name, version="1.0", category="identity",
                description="", command=name.lower(), args=[],
                input_type=InputType.USERNAME, output_format=OutputFormat.TXT
            ))
        
        registry.register(PluginManifest(
            name="Amass", version="1.0", category="infrastructure",
            description="", command="amass", args=[],
            input_type=InputType.DOMAIN, output_format=OutputFormat.TXT
        ))
        
        identity_plugins = registry.get_by_category("identity")
        assert len(identity_plugins) == 2
        
        infra_plugins = registry.get_by_category("infrastructure")
        assert len(infra_plugins) == 1
    
    def test_list_enabled(self):
        """Test listing only enabled plugins."""
        registry = get_registry()
        
        registry.register(PluginManifest(
            name="Enabled", version="1.0", category="test",
            description="", command="enabled", args=[],
            input_type=InputType.USERNAME, output_format=OutputFormat.TXT,
            enabled=True
        ))
        
        registry.register(PluginManifest(
            name="Disabled", version="1.0", category="test",
            description="", command="disabled", args=[],
            input_type=InputType.USERNAME, output_format=OutputFormat.TXT,
            enabled=False
        ))
        
        enabled = registry.list_enabled()
        assert len(enabled) == 1
        assert enabled[0].name == "Enabled"


class TestPluginLoader:
    """Tests for the PluginLoader."""
    
    def setup_method(self):
        """Clear registry before each test."""
        get_registry().clear()
    
    def test_load_valid_manifest(self, tmp_path):
        """Test loading a valid manifest file."""
        manifest_content = """
name: TestTool
version: "1.0.0"
category: identity
description: A test OSINT tool
command: testtool
args:
  - "{target}"
input_type: username
output_format: json
"""
        # Create temp plugin directory
        plugin_dir = tmp_path / "test_plugin"
        plugin_dir.mkdir()
        manifest_path = plugin_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content)
        
        loader = PluginLoader(str(tmp_path))
        manifest = loader.load_manifest(str(manifest_path))
        
        assert manifest is not None
        assert manifest.name == "TestTool"
        assert manifest.input_type == InputType.USERNAME
    
    def test_missing_required_field(self, tmp_path):
        """Test that missing required fields are caught."""
        manifest_content = """
name: IncompletePlugin
version: "1.0.0"
# Missing: category, command, args, input_type
"""
        plugin_dir = tmp_path / "incomplete"
        plugin_dir.mkdir()
        manifest_path = plugin_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content)
        
        loader = PluginLoader(str(tmp_path))
        manifest = loader.load_manifest(str(manifest_path))
        
        assert manifest is None
        assert len(loader.errors) > 0
    
    def test_invalid_yaml(self, tmp_path):
        """Test handling of invalid YAML."""
        manifest_content = """
name: Invalid
  version: bad indentation
"""
        plugin_dir = tmp_path / "invalid"
        plugin_dir.mkdir()
        manifest_path = plugin_dir / "manifest.yaml"
        manifest_path.write_text(manifest_content)
        
        loader = PluginLoader(str(tmp_path))
        manifest = loader.load_manifest(str(manifest_path))
        
        assert manifest is None
        assert len(loader.errors) > 0
    
    def test_discover_manifests(self, tmp_path):
        """Test discovering all manifests in a directory tree."""
        # Create nested structure
        for category in ["identity", "social"]:
            cat_dir = tmp_path / category
            cat_dir.mkdir()
            for tool in ["tool1", "tool2"]:
                tool_dir = cat_dir / tool
                tool_dir.mkdir()
                (tool_dir / "manifest.yaml").write_text(f"""
name: {tool}_{category}
version: "1.0"
category: {category}
command: {tool}
args: []
input_type: username
""")
        
        loader = PluginLoader(str(tmp_path))
        manifests = loader.discover_manifests()
        
        assert len(manifests) == 4  # 2 categories × 2 tools
    
    def test_load_and_register(self, tmp_path):
        """Test loading and registering all plugins."""
        plugin_dir = tmp_path / "identity" / "sherlock"
        plugin_dir.mkdir(parents=True)
        (plugin_dir / "manifest.yaml").write_text("""
name: Sherlock
version: "0.14.4"
category: identity
command: sherlock
args: ["{target}"]
input_type: username
""")
        
        loader = PluginLoader(str(tmp_path))
        count = loader.load_and_register()
        
        assert count == 1
        assert get_registry().get("sherlock") is not None


class TestPluginExecutionResult:
    """Tests for PluginExecutionResult."""
    
    def test_success_result(self):
        """Test successful execution result."""
        result = PluginExecutionResult(
            plugin_name="sherlock",
            success=True,
            exit_code=0,
            output_path="/tmp/results",
            duration_seconds=5.5
        )
        
        assert result.success
        assert result.exit_code == 0
        assert result.error_message is None
    
    def test_failure_result(self):
        """Test failed execution result."""
        result = PluginExecutionResult(
            plugin_name="sherlock",
            success=False,
            exit_code=1,
            error_message="Connection timeout",
            duration_seconds=30.0
        )
        
        assert not result.success
        assert result.exit_code == 1
        assert "timeout" in result.error_message.lower()
