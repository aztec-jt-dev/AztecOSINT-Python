"""
Tests for the PluginExecutor (formerly ToolExecutor).

Updated to work with the new plugin-based architecture.
"""

import unittest
from unittest.mock import patch, MagicMock
from nexus_osint.drivers.tool_bridge import PluginExecutor
from nexus_osint.core.plugin import get_registry


class TestPluginExecutor(unittest.TestCase):
    
    @patch('shutil.which')
    def setUp(self, mock_which):
        # Mock 'kitty' being present on the system
        mock_which.return_value = "/usr/bin/kitty"
        get_registry().clear()  # Clear registry for fresh tests
        self.executor = PluginExecutor()

    def test_plugin_loading(self):
        """Verify plugins are loaded on executor initialization."""
        registry = self.executor.get_registry()
        # Should have loaded at least the basic plugins
        self.assertGreater(len(registry), 0)
    
    def test_list_categories(self):
        """Test listing plugin categories."""
        categories = self.executor.list_categories()
        self.assertIsInstance(categories, list)
    
    def test_get_plugin(self):
        """Test getting a plugin by name (case-insensitive)."""
        # Load plugins first
        plugins = self.executor.list_plugins()
        if plugins:
            plugin = self.executor.get_plugin(plugins[0].name.lower())
            self.assertIsNotNone(plugin)
    
    def test_execute_nonexistent_plugin(self):
        """Test that executing a nonexistent plugin returns None."""
        result = self.executor.execute("nonexistent_tool_xyz", "target")
        self.assertIsNone(result)
    
    @patch('subprocess.run')
    def test_execute_with_fallback(self, mock_run):
        """Test plugin execution falls back to Kitty when no console manager."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        
        # Ensure we have plugins loaded
        plugins = self.executor.list_plugins()
        if plugins:
            # Disable embedded mode to test Kitty fallback
            self.executor.use_embedded = False
            result = self.executor.execute(plugins[0].name, "testuser")
            # Should have called subprocess.run
            self.assertTrue(mock_run.called or result is not None)
    
    def test_set_proxy(self):
        """Test proxy configuration."""
        self.executor.set_proxy("http://proxy.example.com:8080")
        self.assertEqual(self.executor.proxy_url, "http://proxy.example.com:8080")
    
    def test_backward_compatibility_alias(self):
        """Test that ToolExecutor alias still works."""
        from nexus_osint.drivers.tool_bridge import ToolExecutor
        self.assertEqual(ToolExecutor, PluginExecutor)


if __name__ == '__main__':
    unittest.main()
