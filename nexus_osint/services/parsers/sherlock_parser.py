"""
Parser for Sherlock tool output.
"""

import os
import re
from typing import Dict, List
from nexus_osint.services.parsers.base_parser import BaseParser, ParsedResult, ParsedEntity


class SherlockParser(BaseParser):
    """
    Parses Sherlock output files.
    Sherlock outputs a TXT file with found usernames and URLs.
    """
    
    TOOL_NAME = "sherlock"
    SUPPORTED_EXTENSIONS = [".txt"]
    
    def parse(self, file_path: str) -> ParsedResult:
        """Parse Sherlock TXT output."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            
            username = self._extract_username_from_filename(file_path)
            accounts = self._extract_accounts(content)
            
            result = ParsedResult(
                tool_name=self.TOOL_NAME,
                source_file=file_path,
                accounts_found=accounts,
                urls_found=[acc['url'] for acc in accounts if 'url' in acc]
            )
            
            # Create entity if we have accounts
            if accounts and username:
                entity = ParsedEntity(
                    entity_type="person",
                    names=[{"val": username, "type": "username", "confidence": {"score": 0.9}}],
                    digital_footprint={
                        "social_accounts": accounts,
                        "emails": [],
                        "phones": []
                    },
                    source_tool=self.TOOL_NAME,
                    confidence=0.8
                )
                result.entities.append(entity)
            
            return result
            
        except Exception as e:
            return self._create_error_result(file_path, str(e))
    
    def _extract_accounts(self, content: str) -> List[Dict[str, str]]:
        """Extract found accounts from Sherlock output."""
        accounts = []
        
        # Sherlock output format: "[+] Site: URL"
        # or "Site: URL" for found accounts
        patterns = [
            r'\[\+\]\s*(\w+):\s*(https?://\S+)',  # [+] Twitter: https://...
            r'^(\w+):\s*(https?://\S+)',           # Twitter: https://...
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            for match in matches:
                site, url = match
                accounts.append({
                    "platform": site,
                    "url": url,
                    "verified": True
                })
        
        return accounts
