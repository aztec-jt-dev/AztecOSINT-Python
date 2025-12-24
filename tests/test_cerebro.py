import unittest
from unittest.mock import MagicMock, patch
from nexus_osint.services.cerebro_service import CerebroService

class TestCerebroService(unittest.TestCase):
    def setUp(self):
        self.mock_db = MagicMock()
        self.service = CerebroService(self.mock_db)
        self.service.set_api_key("test_key")

    @patch('nexus_osint.services.cerebro_service.requests.post')
    def test_complete_success(self, mock_post):
        # Mock API response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "candidates": [{
                "content": {"parts": [{"text": "AI Response"}]}
            }]
        }
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        response = self.service.complete("Test prompt")
        self.assertEqual(response, "AI Response")
        mock_post.assert_called_once()
        
    @patch('nexus_osint.services.cerebro_service.requests.post')
    def test_complete_no_key(self, mock_post):
        self.service.set_api_key(None)
        response = self.service.complete("Test prompt")
        self.assertIn("GEMINI_API_KEY not found", response)
        mock_post.assert_not_called()

    @patch('nexus_osint.services.cerebro_service.requests.post')
    def test_complete_api_error(self, mock_post):
        mock_post.side_effect = Exception("API Down")
        response = self.service.complete("Test prompt")
        self.assertIn("AI Error", response)

    def test_chat_with_data_logic(self):
        # Mock DB returns
        self.mock_db.cases.find_one.return_value = {"name": "Test Case", "description": "Desc"}
        self.mock_db.people_orgs.find.return_value.limit.return_value = [{"name": "Target1", "type": "person"}]
        self.mock_db.case_notes.find.return_value = [{"timestamp": "2023", "content": "Note1"}]
        
        with patch.object(self.service, 'complete') as mock_complete:
            self.service.chat_with_data("Analyze", "case_123")
            
            # Verify context was built and passed to complete
            mock_complete.assert_called_once()
            args, kwargs = mock_complete.call_args
            context = kwargs.get('context_data')
            self.assertIn("Test Case", context)
            self.assertIn("Target1", context)
            self.assertIn("Note1", context)

    def test_analyze_tool_output(self):
        with patch.object(self.service, 'complete') as mock_complete:
            self.service.analyze_tool_output("Nmap", "Open port 80")
            mock_complete.assert_called_once()
            args, _ = mock_complete.call_args
            self.assertIn("Nmap", args[0])

    def test_generate_narrative(self):
        # Mock DB returns
        self.mock_db.cases.find_one.return_value = {"name": "Narrative Case", "description": "Top Secret"}
        self.mock_db.people_orgs.find.return_value = [{"name": "Suspect X", "type": "person"}]
        self.mock_db.case_notes.find.return_value = [{"content": "Observed at location"}]
        
        with patch.object(self.service, 'complete') as mock_complete:
            self.service.generate_narrative("case_999")
            
            mock_complete.assert_called_once()
            args, kwargs = mock_complete.call_args
            context = kwargs.get('context_data')
            
            self.assertIn("Narrative Case", context)
            self.assertIn("Top Secret", context)
            self.assertIn("Suspect X", context)
            self.assertIn("Observed at location", context)
