import unittest
from unittest.mock import MagicMock, patch, mock_open
import os
import shutil
from pathlib import Path
from nexus_osint.services.plugin_manager import PluginManager
from nexus_osint.core.plugin import PluginManifest

class TestPluginManager(unittest.TestCase):
    def setUp(self):
        # Mock paths
        self.mock_tools_dir = "/tmp/mock_tools"
        self.patcher_paths = patch('nexus_osint.services.plugin_manager.PathService')
        self.mock_paths = self.patcher_paths.start()
        self.mock_paths.get_tools_dir.return_value = self.mock_tools_dir
        
        # Mock registry
        self.patcher_registry = patch('nexus_osint.services.plugin_manager.get_registry')
        self.mock_get_registry = self.patcher_registry.start()
        self.mock_registry = MagicMock()
        self.mock_get_registry.return_value = self.mock_registry
        
        # Mock logger
        self.patcher_logger = patch('nexus_osint.services.plugin_manager.logger')
        self.mock_logger = self.patcher_logger.start()
        
        # Mock subprocess
        self.patcher_subprocess = patch('nexus_osint.services.plugin_manager.subprocess')
        self.mock_subprocess = self.patcher_subprocess.start()

        self.manager = PluginManager()

    def tearDown(self):
        self.patcher_paths.stop()
        self.patcher_registry.stop()
        self.patcher_logger.stop()
        self.patcher_subprocess.stop()

    @patch('os.path.exists')
    def test_install_plugin_exists(self, mock_exists):
        # Setup
        mock_exists.return_value = True # Directory exists
        
        # Action
        result = self.manager.install_plugin("https://github.com/test/tool.git")
        
        # Assert
        self.assertFalse(result['success'])
        self.assertIn("already exists", result['error'])

    @patch('os.path.exists')
    def test_install_plugin_success_no_manifest(self, mock_exists):
        # Setup
        # exists calls: 1. check dir (False), 2. check manifest (False), 3. check requirements (True), 4. check setup.py (False)
        # Added extras just in case
        mock_exists.side_effect = [False, False, True, False, False, False]
        
        # Mock _run_with_retry to avoid subprocess complexity here
        with patch.object(self.manager, '_run_with_retry') as mock_retry:
            # Action
            result = self.manager.install_plugin("https://github.com/test/tool.git")
            
            # Assert
            self.assertTrue(result['success'], f"Failed with result: {result}")
            self.assertEqual(result['name'], "tool")
            self.assertFalse(result['has_manifest'])
            self.assertIsNotNone(result['draft_manifest'])
            self.assertIn("pip install -r requirements.txt", result['draft_manifest']['install_cmd'])
            
            # Verify retry was called
            mock_retry.assert_called()

    def test_update_plugin_success(self):
        # Setup
        plugin = MagicMock()
        plugin.working_dir = "/tmp/mock_tools/tool"
        self.mock_registry.get.return_value = plugin
        
        with patch('os.path.exists') as mock_exists, \
             patch.object(self.manager, '_run_with_retry') as mock_retry:
            
            mock_exists.return_value = True # .git exists
            
            # Action
            result = self.manager.update_plugin("tool")
            
            # Assert
            self.assertTrue(result)
            mock_retry.assert_called()
            args, _ = mock_retry.call_args
            self.assertIn("pull", args[0])

    def test_delete_plugin_success(self):
        # Setup
        plugin = MagicMock()
        plugin.working_dir = "/tmp/mock_tools/tool"
        self.mock_registry.get.return_value = plugin
        
        with patch('shutil.rmtree') as mock_rm:
            # Action
            result = self.manager.delete_plugin("tool")
            
            # Assert
            self.assertTrue(result)
            mock_rm.assert_called_with("/tmp/mock_tools/tool")
