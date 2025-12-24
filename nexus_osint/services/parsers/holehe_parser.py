"""
Parser for Holehe tool output.
"""

import os
import csv
from typing import Dict, List
from nexus_osint.services.parsers.base_parser import BaseParser, ParsedResult, ParsedEntity


class HoleheParser(BaseParser):
    """
    Parses Holehe CSV output files.
    Holehe checks email usage across websites.
    """
    
    TOOL_NAME = "holehe"
    SUPPORTED_EXTENSIONS = [".csv"]
    
    def parse(self, file_path: str) -> ParsedResult:
        """Parse Holehe CSV output."""
        try:
            accounts = []
            email = self._extract_email_from_filename(file_path)
            
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Holehe CSV columns: service, exists, emailrecovery, phonerecovery, etc.
                    if row.get('exists', '').lower() == 'true':
                        accounts.append({
                            "platform": row.get('service', 'Unknown'),
                            "email_recovery": row.get('emailrecovery', ''),
                            "phone_recovery": row.get('phonerecovery', ''),
                            "verified": True
                        })
            
            result = ParsedResult(
                tool_name=self.TOOL_NAME,
                source_file=file_path,
                accounts_found=accounts,
                emails_found=[email] if email else []
            )
            
            # Create entity
            if email:
                entity = ParsedEntity(
                    entity_type="person",
                    names=[],
                    digital_footprint={
                        "emails": [{"address": email, "confidence": {"score": 1.0}}],
                        "social_accounts": accounts,
                        "phones": []
                    },
                    source_tool=self.TOOL_NAME,
                    confidence=0.9
                )
                result.entities.append(entity)
            
            return result
            
        except Exception as e:
            return self._create_error_result(file_path, str(e))
    
    def _extract_email_from_filename(self, file_path: str) -> str:
        """Extract email from filename pattern: holehe_email@domain.csv"""
        import re
        basename = os.path.basename(file_path)
        
        # Pattern: holehe_email@domain.com.csv
        match = re.search(r'holehe_(.+@.+)\..+$', basename)
        if match:
            return match.group(1)
        
        # Try to find email pattern in filename
        match = re.search(r'([\w.+-]+@[\w-]+\.[\w.-]+)', basename)
        if match:
            return match.group(1)
        
        return ""
