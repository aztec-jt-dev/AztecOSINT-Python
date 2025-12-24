import unittest
import os
from nexus_osint.services.reporting import ReportingService

class TestReportingService(unittest.TestCase):
    def test_generate_dossier_smoke(self):
        output_path = "test_dossier.pdf"
        case_name = "Test Case"
        case_data = {"description": "Testing PDF generation", "status": "active"}
        notes = [{"author": "analyst", "content": "## Markdown Note", "timestamp": "2023-01-01"}]
        entities = [{"type": "person", "names": [{"val": "John Doe"}]}]
        
        try:
            path = ReportingService.generate_dossier(case_name, case_data, notes, entities, output_path)
            self.assertTrue(os.path.exists(path))
            self.assertTrue(os.path.getsize(path) > 0)
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

    def test_empty_notes_entities(self):
        output_path = "test_empty.pdf"
        try:
            path = ReportingService.generate_dossier("Empty Case", {}, [], [], output_path)
            self.assertTrue(os.path.exists(path))
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)
