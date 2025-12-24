import unittest
from unittest.mock import patch, MagicMock
from nexus_osint.services.analyzer import AnalysisService
from nexus_osint.services.paths import PathService
import os

class TestPathService(unittest.TestCase):
    def test_get_project_root(self):
        root = PathService.get_project_root()
        # Assumes the tests are run from the project root or similar
        self.assertTrue(os.path.isdir(os.path.join(root, "nexus_osint")))

    def test_get_tools_dir(self):
        tools_dir = PathService.get_tools_dir()
        self.assertTrue(tools_dir.endswith("tools"))

class TestAnalysisService(unittest.TestCase):
    @patch('pytesseract.image_to_string')
    @patch('PIL.Image.open')
    def test_extract_text_from_image(self, mock_open, mock_ocr):
        mock_ocr.return_value = "Test OCR Text"
        text = AnalysisService.extract_text_from_image("dummy_path.png")
        
        mock_open.assert_called_with("dummy_path.png")
        self.assertEqual(text, "Test OCR Text")

    @patch('builtins.open')
    @patch('exifread.process_file')
    def test_extract_exif(self, mock_process_file, mock_open):
        mock_tags = {
            "Image Make": "TestCam",
            "EXIF DateTimeOriginal": "2023:10:27 10:00:00",
            "GPS GPSLatitude": "[13, 45, 23.123]"
        }
        mock_process_file.return_value = mock_tags
        
        tags = AnalysisService.extract_exif("dummy_path.jpg")
        
        self.assertEqual(tags["Image Make"], str(mock_tags["Image Make"]))
        self.assertIn("GPS GPSLatitude", tags)
