"""
Parser for Maigret tool output.
"""

import os
import json
from typing import Dict, List, Any
from nexus_osint.services.parsers.base_parser import BaseParser, ParsedResult, ParsedEntity


class MaigretParser(BaseParser):
    """
    Parses Maigret JSON output files.
    Maigret outputs detailed JSON with site results.
    """
    
    TOOL_NAME = "maigret"
    SUPPORTED_EXTENSIONS = [".json"]
    
    def parse(self, file_path: str) -> ParsedResult:
        """Parse Maigret JSON output."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            username = self._extract_username_from_filename(file_path)
            accounts = self._extract_accounts(data)
            emails = self._extract_emails(data)
            
            result = ParsedResult(
                tool_name=self.TOOL_NAME,
                source_file=file_path,
                accounts_found=accounts,
                emails_found=emails,
                urls_found=[acc['url'] for acc in accounts if 'url' in acc],
                raw_data=data
            )
            
            # Create entity
            if username:
                entity = ParsedEntity(
                    entity_type="person",
                    names=[{"val": username, "type": "username", "confidence": {"score": 0.95}}],
                    digital_footprint={
                        "social_accounts": accounts,
                        "emails": [{"address": e, "confidence": {"score": 0.7}} for e in emails],
                        "phones": []
                    },
                    source_tool=self.TOOL_NAME,
                    confidence=0.85,
                    raw_data=data
                )
                result.entities.append(entity)
            
            return result
            
        except json.JSONDecodeError as e:
            return self._create_error_result(file_path, f"Invalid JSON: {e}")
        except Exception as e:
            return self._create_error_result(file_path, str(e))
    
    def _extract_accounts(self, data: Any) -> List[Dict[str, str]]:
        """Extract accounts from Maigret JSON."""
        accounts = []
        
        # Maigret JSON structure varies, handle common formats
        if isinstance(data, dict):
            # Format: {"username": {"sites": {...}}}
            for username, user_data in data.items():
                if isinstance(user_data, dict):
                    sites = user_data.get('sites', user_data)
                    for site_name, site_data in sites.items():
                        if isinstance(site_data, dict):
                            if site_data.get('status', {}).get('status') == 'Claimed':
                                accounts.append({
                                    "platform": site_name,
                                    "url": site_data.get('url_user', ''),
                                    "verified": True
                                })
        elif isinstance(data, list):
            # Format: [{"site": "...", "url": "..."}]
            for item in data:
                if isinstance(item, dict) and item.get('status') == 'Claimed':
                    accounts.append({
                        "platform": item.get('site', 'Unknown'),
                        "url": item.get('url_user', ''),
                        "verified": True
                    })
        
        return accounts
    
    def _extract_emails(self, data: Any) -> List[str]:
        """Extract any emails found in the data."""
        import re
        emails = set()
        
        # Recursively search for email patterns
        def search(obj):
            if isinstance(obj, str):
                found = re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', obj)
                emails.update(found)
            elif isinstance(obj, dict):
                for v in obj.values():
                    search(v)
            elif isinstance(obj, list):
                for item in obj:
                    search(item)
        
        search(data)
        return list(emails)
