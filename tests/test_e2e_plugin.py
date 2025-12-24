import unittest
from unittest.mock import MagicMock, patch
import os
import shutil
import tempfile
from nexus_osint.controllers.main_controller import MainController
from nexus_osint.services.plugin_manager import PluginManager
from nexus_osint.core.plugin import get_registry, PluginRegistry
from nexus_osint.core.plugin_loader import PluginLoader

class TestE2EPluginLifecycle(unittest.TestCase):
    def setUp(self):
        # Reset Singleton
        PluginRegistry._instance = None
        
        # Setup temporary directories for tools
        self.test_dir = tempfile.mkdtemp()
        self.tools_dir = os.path.join(self.test_dir, "tools")
        os.makedirs(self.tools_dir, exist_ok=True)
        
        # Patch PathService to use temp dir
        self.patcher_paths = patch('nexus_osint.services.paths.PathService.get_tools_dir', return_value=self.tools_dir)
        self.patcher_paths.start()
        
        # Patch MainWindow (View)
        self.mock_view = MagicMock()
        self.mock_view.console_manager = MagicMock()
        
        # Initialize Controller
        with patch('nexus_osint.controllers.main_controller.OSINTDatabase') as mock_db_cls:
            self.mock_db = mock_db_cls.return_value
            self.mock_config = MagicMock()
            self.mock_config.get.return_value = "mock_value"
            
            self.controller = MainController(self.mock_view, "mongodb://mock", self.mock_config)
            # self.controller.db is usually set in init or we override it
            self.controller.db = self.mock_db
            
            # Ensure PluginManager uses our patched paths
            self.controller._ensure_plugin_manager()
            # We also need to patch the registry used by PluginManager to look in our temp dir
            # But registry loads from plugins/ dir usuall.
            # PluginManager installs to tools_dir.
            # We need PluginLoader to look at tools_dir if we want it to show up?
            # Or does PluginManager install to tools_dir and Registry loads from there?
            # Architecture Check: PluginLoader loads from 'plugins/' AND 'tools/'?
            # Let's check PluginLoader. For now, assuming tools_dir is scanned or we mock registry manually after install.
            pass

    def tearDown(self):
        self.patcher_paths.stop()
        shutil.rmtree(self.test_dir)

    @patch('nexus_osint.services.plugin_manager.PluginManager._run_with_retry')
    @patch('nexus_osint.services.dependency_installer.DependencyInstaller.install_dependencies')
    def test_e2e_install_and_execute(self, mock_deps, mock_clone):
        # 1. Simulate User Requesting Install "ClatScope"
        # ------------------------------------------------
        repo_url = "https://github.com/Clats97/ClatScope.git"
        branch = "main"
        
        # Mock Clone success side effect: Create directory and manifest on disk
        def side_effect_clone(cmd, cwd=None, retries=3):
            # Create the directory that git clone would have
            plugin_name = "ClatScope"
            install_path = os.path.join(self.tools_dir, plugin_name)
            os.makedirs(install_path, exist_ok=True)
            
            # Create a mock manifest
            manifest_content = """
name: ClatScope
category: Intelligence
version: 1.0.0
description: E2E Test Plugin
command: python clatscope.py
args: ["-t", "{target}"]
input_type: domain
            """
            with open(os.path.join(install_path, "manifest.yaml"), "w") as f:
                f.write(manifest_content.strip())
                
        mock_clone.side_effect = side_effect_clone
        
        # Mock Dependency Install success
        mock_deps.return_value = {"success": True, "method": "embedded"}
        
        # EXECUTE INSTALL
        self.controller.handle_install_plugin(repo_url, branch)
        
        # VERIFY INSTALL
        mock_clone.assert_called()
        mock_deps.assert_called()
        self.mock_view.show_toast.assert_any_call("Cloned ClatScope. Installing dependencies...")
        
        # Verify it exists on disk
        self.assertTrue(os.path.exists(os.path.join(self.tools_dir, "ClatScope", "manifest.yaml")))
        
        # 2. Verify Registry Update
        # --------------------------
        # Controller calls view.plugin_view.refresh_list()
        # We want to ensure the registry actually sees it.
        # We need to manually trigger load because PluginManager doesn't auto-reload registry in handle_install_plugin logic 
        # (it relies on UI refresh which might, but registry is singleton).
        # Actually, MainController logic:
        # if res['success']: ... refresh_list()
        
        # Force reload registry for test verification
        from nexus_osint.core.plugin import get_registry
        from nexus_osint.core.plugin_loader import PluginLoader
        loader = PluginLoader(plugins_dir=self.tools_dir)
        loader.load_and_register()
        
        registry = get_registry()
        plugin = registry.get("ClatScope")
        self.assertIsNotNone(plugin, f"ClatScope not found in registry. Plugins: {list(registry._plugins.keys())}")
        self.assertEqual(plugin.category, "Intelligence")

        # 3. Simulate Execution
        # ---------------------
        # User clicks "Run" on ClatScope
        target = "test_target"
        
        # Mock ToolBridge/Executor
        with patch('nexus_osint.drivers.tool_bridge.subprocess.run') as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="Found info on test_target", stderr="")
            
            self.controller.handle_tool_execution("ClatScope", target)
            
            # Verify execution
            # Since console_manager is available, it prefers embedded mode.
            # So check console_manager.run_command call
            self.mock_view.console_manager.run_command.assert_called()
            args, _ = self.mock_view.console_manager.run_command.call_args
            # args[0] is title, args[1] is command, args[2] is args list
            self.assertIn("ClatScope", args[0])
            self.assertIn("python clatscope.py", args[1])
            self.assertIn("-t", args[2])
            self.assertIn("test_target", args[2])
