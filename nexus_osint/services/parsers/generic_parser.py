"""
Generic fallback parser for unknown tool outputs.
"""

import os
import json
import re
from typing import Any
from nexus_osint.services.parsers.base_parser import BaseParser, ParsedResult


class GenericParser(BaseParser):
    """
    Generic parser that attempts to extract common data patterns
    from any tool output file.
    """
    
    TOOL_NAME = "generic"
    SUPPORTED_EXTENSIONS = [".txt", ".json", ".csv", ".xml", ".log"]
    
    def parse(self, file_path: str) -> ParsedResult:
        """Parse any file and extract common patterns."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            
            # Try to infer tool from filename
            tool_name = self._infer_tool_name(file_path)
            
            # Extract common patterns
            emails = self._extract_emails(content)
            urls = self._extract_urls(content)
            phones = self._extract_phones(content)
            domains = self._extract_domains(content)
            
            # Try to parse as JSON if applicable
            raw_data = None
            if file_path.endswith('.json'):
                try:
                    raw_data = json.loads(content)
                except json.JSONDecodeError:
                    pass
            
            return ParsedResult(
                tool_name=tool_name,
                source_file=file_path,
                emails_found=emails,
                urls_found=urls,
                phones_found=phones,
                domains_found=domains,
                raw_data=raw_data
            )
            
        except Exception as e:
            return self._create_error_result(file_path, str(e))
    
    def _infer_tool_name(self, file_path: str) -> str:
        """Try to infer tool name from filename."""
        basename = os.path.basename(file_path).lower()
        
        known_tools = [
            'sherlock', 'maigret', 'holehe', 'h8mail', 'amass',
            'nuclei', 'theharvester', 'shodan', 'dnstwist', 'socialscan'
        ]
        
        for tool in known_tools:
            if tool in basename:
                return tool
        
        return "unknown"
    
    def _extract_emails(self, content: str) -> list:
        """Extract email addresses from content."""
        pattern = r'[\w.+-]+@[\w-]+\.[\w.-]+'
        return list(set(re.findall(pattern, content)))
    
    def _extract_urls(self, content: str) -> list:
        """Extract URLs from content."""
        pattern = r'https?://[^\s<>"\'{}|\\^`\[\]]+'
        urls = re.findall(pattern, content)
        # Clean trailing punctuation
        cleaned = [url.rstrip('.,;:)') for url in urls]
        return list(set(cleaned))
    
    def _extract_phones(self, content: str) -> list:
        """Extract phone numbers from content."""
        patterns = [
            r'\+\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',  # International
            r'\(\d{3}\)\s?\d{3}[-.]?\d{4}',  # US (xxx) xxx-xxxx
            r'\d{3}[-.]?\d{3}[-.]?\d{4}',    # US xxx-xxx-xxxx
        ]
        phones = set()
        for pattern in patterns:
            phones.update(re.findall(pattern, content))
        return list(phones)
    
    def _extract_domains(self, content: str) -> list:
        """Extract domain names from content."""
        # Simple domain pattern (not in URL context)
        pattern = r'\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b'
        domains = set()
        for match in re.findall(pattern, content):
            # Filter out common false positives
            if not match.startswith('http') and '/' not in match:
                if match.count('.') <= 3:  # Reasonable domain
                    domains.add(match.lower())
        return list(domains)
