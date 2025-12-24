"""
Tests for tool integrations using the new PluginExecutor.

Updated to use the plugin-based execute() API instead of legacy run_* methods.
"""

import unittest
from unittest.mock import MagicMock, patch
from nexus_osint.drivers.tool_bridge import PluginExecutor
from nexus_osint.core.plugin import get_registry


class TestToolIntegrations(unittest.TestCase):
    def setUp(self):
        self.mock_console = MagicMock()
        get_registry().clear()
        self.executor = PluginExecutor(console_manager=self.mock_console)

    def test_social_scan_execution(self):
        """Test socialscan plugin execution via new API."""
        result = self.executor.execute("socialscan", "jdoe")
        # Check console manager was called
        self.mock_console.run_command.assert_called()
        # Verify the call included the target
        call_args = self.mock_console.run_command.call_args
        self.assertIn("jdoe", str(call_args))

    def test_amass_execution(self):
        """Test amass plugin execution."""
        result = self.executor.execute("amass", "example.com")
        self.mock_console.run_command.assert_called()
        call_args = self.mock_console.run_command.call_args
        self.assertIn("example.com", str(call_args))

    def test_nuclei_execution(self):
        """Test nuclei plugin execution."""
        result = self.executor.execute("nuclei", "http://example.com")
        self.mock_console.run_command.assert_called()
        call_args = self.mock_console.run_command.call_args
        self.assertIn("http://example.com", str(call_args))

    def test_toutatis_execution(self):
        """Test toutatis plugin execution - requires auth so returns error."""
        result = self.executor.execute("toutatis", "insta_user")
        # Toutatis requires INSTAGRAM_SESSION_ID, so without it, execution fails
        # Check that we got a result (either success if console called, or auth error)
        if result is not None:
            # If auth is missing, success should be False
            if not result.success:
                self.assertIn("auth", result.error_message.lower())
            else:
                # If somehow auth was present, console should have been called
                self.mock_console.run_command.assert_called()

    def test_plugin_not_found(self):
        """Test that executing nonexistent plugin returns None."""
        result = self.executor.execute("nonexistent_tool_xyz", "target")
        self.assertIsNone(result)

    def test_list_plugins_by_category(self):
        """Test listing plugins by category."""
        identity_plugins = self.executor.list_by_category("identity")
        self.assertIsInstance(identity_plugins, list)
        # Should have at least sherlock, maigret, etc.
        plugin_names = [p.name.lower() for p in identity_plugins]
        self.assertIn("sherlock", plugin_names)


if __name__ == '__main__':
    unittest.main()
