import unittest
from unittest.mock import MagicMock, patch
import mongomock

from nexus_osint.controllers.main_controller import MainController
from nexus_osint.models.database import OSINTDatabase

class TestMainControllerIntegration(unittest.TestCase):
    def setUp(self):
        # Mock View
        self.mock_view = MagicMock()
        self.mock_view.console_manager = MagicMock()
        
        # Mock DB
        self.client = mongomock.MongoClient()
        self.db = OSINTDatabase("mongodb://localhost", db_name="test_integration")
        self.db.client = self.client
        self.db.db = self.client["test_integration"]
        self.db.cases = self.db.db.cases
        self.db.people_orgs = self.db.db.people_orgs
        self.db.case_notes = self.db.db.case_notes
        self.db.audit_logs = self.db.db.audit_logs
        
        # Mock config service
        self.mock_config = MagicMock()
        self.mock_config.get.return_value = None
        
        # Create controller with mocked dependencies
        with patch.object(MainController, '__init__', lambda self: None):
            self.controller = MainController.__new__(MainController)
            self.controller.view = self.mock_view
            self.controller.db = self.db
            self.controller.config_service = self.mock_config
            self.controller.tool_bridge = MagicMock()
            self.controller.parser = MagicMock()
            self.controller.active_macro_steps = 0
            self.controller.completed_macro_steps = 0
            self.controller.current_case_id = None
            self.controller.current_case_name = "None"
            self.controller.current_case_profile = {}
            self.controller.canvas_nodes = []
            self.controller.canvas_links = []
            self.controller.processed_canvas_ids = set()
            self.controller.search_cache = {}

    def tearDown(self):
        self.client.drop_database("test_integration")

    def test_create_case_workflow(self):
        # Action
        self.controller.handle_create_case("Case 001", "Integration Test")
        
        # Verification
        # 1. Controller state updated
        self.assertEqual(self.controller.current_case_name, "Case 001")
        self.assertIsNotNone(self.controller.current_case_id)
        
        # 2. Database contains the new case
        case_list = self.db.list_cases()
        self.assertEqual(len(case_list), 1)
        self.assertEqual(case_list[0]["name"], "Case 001")
        
        # 3. UI was updated
        self.mock_view.show_toast.assert_called_with("Case Created: Case 001")

    def test_tool_execution_context(self):
        # Setup case with profile data
        profile = {"primary_name": "johndoe"}
        cid = self.db.create_case("Case 002", "Context Test", profile_data=profile)
        self.controller.handle_set_active_case(cid, "Case 002")
        
        # Mock ToolExecutor with new API
        self.controller.tool_bridge = MagicMock()
        self.controller.tool_bridge.get_plugin.return_value = MagicMock(input_type=MagicMock(value="username"))
        self.controller.tool_bridge.execute.return_value = MagicMock(success=True)
        
        # Action: Run a tool WITHOUT a target
        self.controller.handle_tool_execution("sherlock", "", None)
        
        # Verification: Tool bridge was called with the CONTEXTUAL target via execute()
        self.controller.tool_bridge.execute.assert_called_with("sherlock", "johndoe", execution_config={})
