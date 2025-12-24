"""
Tests for the Ingestion Pipeline.
"""

import pytest
import os
import tempfile
from datetime import datetime

from nexus_osint.services.ingestion_pipeline import IngestionPipeline
from nexus_osint.services.parsers.base_parser import ParsedResult, ParsedEntity
from nexus_osint.services.parsers.sherlock_parser import SherlockParser
from nexus_osint.services.parsers.maigret_parser import MaigretParser
from nexus_osint.services.parsers.holehe_parser import HoleheParser
from nexus_osint.services.parsers.generic_parser import GenericParser


class TestSherlockParser:
    """Tests for the Sherlock parser."""
    
    def test_parse_sherlock_output(self, tmp_path):
        """Test parsing Sherlock TXT output."""
        content = """
[+] Twitter: https://twitter.com/johndoe
[+] GitHub: https://github.com/johndoe
[+] Instagram: https://instagram.com/johndoe
[-] Facebook: Not Found
"""
        file_path = tmp_path / "sherlock_johndoe.txt"
        file_path.write_text(content)
        
        parser = SherlockParser()
        result = parser.parse(str(file_path))
        
        assert result.success
        assert result.tool_name == "sherlock"
        assert len(result.accounts_found) == 3
        assert any(acc['platform'] == 'Twitter' for acc in result.accounts_found)
    
    def test_extract_username_from_filename(self):
        """Test username extraction from filename."""
        parser = SherlockParser()
        
        assert parser._extract_username_from_filename("sherlock_johndoe.txt") == "johndoe"
        assert parser._extract_username_from_filename("johndoe_sherlock.txt") == "johndoe"


class TestMaigretParser:
    """Tests for the Maigret parser."""
    
    def test_parse_maigret_json(self, tmp_path):
        """Test parsing Maigret JSON output."""
        content = {
            "johndoe": {
                "sites": {
                    "Twitter": {"status": {"status": "Claimed"}, "url_user": "https://twitter.com/johndoe"},
                    "Instagram": {"status": {"status": "Claimed"}, "url_user": "https://instagram.com/johndoe"},
                    "Facebook": {"status": {"status": "Unknown"}, "url_user": ""}
                }
            }
        }
        
        import json
        file_path = tmp_path / "maigret_johndoe.json"
        file_path.write_text(json.dumps(content))
        
        parser = MaigretParser()
        result = parser.parse(str(file_path))
        
        assert result.success
        assert len(result.accounts_found) == 2  # Only Claimed accounts
    
    def test_extract_emails(self):
        """Test email extraction from JSON."""
        parser = MaigretParser()
        data = {"some_field": "Contact: test@example.com", "nested": {"email": "user@domain.org"}}
        
        emails = parser._extract_emails(data)
        assert "test@example.com" in emails
        assert "user@domain.org" in emails


class TestHoleheParser:
    """Tests for the Holehe parser."""
    
    def test_parse_holehe_csv(self, tmp_path):
        """Test parsing Holehe CSV output."""
        content = """service,exists,emailrecovery,phonerecovery
twitter,True,****@gmail.com,
instagram,True,,+1***
facebook,False,,
"""
        file_path = tmp_path / "holehe_test@example.com.csv"
        file_path.write_text(content)
        
        parser = HoleheParser()
        result = parser.parse(str(file_path))
        
        assert result.success
        assert len(result.accounts_found) == 2  # Only exists=True
        assert "test@example.com" in result.emails_found


class TestGenericParser:
    """Tests for the generic fallback parser."""
    
    def test_extract_emails(self):
        """Test email extraction."""
        parser = GenericParser()
        content = "Contact us at info@example.com or support@test.org"
        emails = parser._extract_emails(content)
        
        assert "info@example.com" in emails
        assert "support@test.org" in emails
    
    def test_extract_urls(self):
        """Test URL extraction."""
        parser = GenericParser()
        content = "Visit https://example.com and http://test.org/page"
        urls = parser._extract_urls(content)
        
        assert any("example.com" in url for url in urls)
        assert any("test.org" in url for url in urls)
    
    def test_extract_phones(self):
        """Test phone number extraction."""
        parser = GenericParser()
        content = "Call +1-555-123-4567 or (555) 987-6543"
        phones = parser._extract_phones(content)
        
        assert len(phones) >= 1


class TestIngestionPipeline:
    """Tests for the IngestionPipeline."""
    
    def test_parser_selection(self):
        """Test automatic parser selection."""
        pipeline = IngestionPipeline()
        
        assert isinstance(pipeline.get_parser("sherlock"), SherlockParser)
        assert isinstance(pipeline.get_parser("maigret"), MaigretParser)
        assert isinstance(pipeline.get_parser("holehe"), HoleheParser)
        assert isinstance(pipeline.get_parser("unknown_tool"), GenericParser)
    
    def test_infer_tool_from_filename(self):
        """Test tool name inference from filename."""
        pipeline = IngestionPipeline()
        
        assert pipeline._infer_tool_from_filename("sherlock_user.txt") == "sherlock"
        assert pipeline._infer_tool_from_filename("maigret_report.json") == "maigret"
        assert pipeline._infer_tool_from_filename("random_output.txt") == "unknown"
    
    def test_parse_without_db(self, tmp_path):
        """Test parsing without database connection."""
        content = "[+] Twitter: https://twitter.com/test"
        file_path = tmp_path / "sherlock_test.txt"
        file_path.write_text(content)
        
        pipeline = IngestionPipeline(db=None)
        result = pipeline.parse_file(str(file_path), "sherlock")
        
        assert result.success
        assert result.tool_name == "sherlock"
    
    def test_stats_tracking(self, tmp_path):
        """Test ingestion statistics."""
        content = "[+] Twitter: https://twitter.com/test"
        file_path = tmp_path / "sherlock_test.txt"
        file_path.write_text(content)
        
        pipeline = IngestionPipeline(db=None)
        pipeline.ingest(str(file_path))
        
        stats = pipeline.get_stats()
        assert stats["files_processed"] == 1
    
    def test_file_not_found(self):
        """Test handling of missing files."""
        pipeline = IngestionPipeline()
        result = pipeline.parse_file("/nonexistent/path.txt")
        
        assert not result.success
        assert "not found" in result.error_message.lower()


class TestParsedEntity:
    """Tests for ParsedEntity data structure."""
    
    def test_to_db_format(self):
        """Test conversion to database format."""
        entity = ParsedEntity(
            entity_type="person",
            names=[{"val": "johndoe", "type": "username"}],
            digital_footprint={"emails": [], "phones": []},
            source_tool="sherlock",
            confidence=0.9
        )
        
        db_format = entity.to_db_format()
        
        assert db_format["type"] == "person"
        assert db_format["metadata"]["source_tool"] == "sherlock"
        assert db_format["metadata"]["confidence_score"] == 0.9
        assert "ingested_at" in db_format["metadata"]
