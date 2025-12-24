"""
Base parser class for OSINT tool output parsing.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone


@dataclass
class ParsedEntity:
    """
    Represents an entity extracted from tool output.
    Maps to the database entity schema.
    """
    entity_type: str  # 'person', 'organization', 'object'
    names: List[Dict[str, Any]] = field(default_factory=list)
    digital_footprint: Dict[str, List[Dict]] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_data: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.5
    source_tool: str = ""
    
    def to_db_format(self) -> Dict[str, Any]:
        """Convert to database-compatible format."""
        return {
            "type": self.entity_type,
            "names": self.names,
            "digital_footprint": self.digital_footprint,
            "metadata": {
                **self.metadata,
                "source_tool": self.source_tool,
                "ingested_at": datetime.now(timezone.utc),
                "confidence_score": self.confidence
            },
            "raw_data": self.raw_data
        }


@dataclass
class ParsedResult:
    """
    Result of parsing a tool output file.
    Contains extracted entities and metadata.
    """
    tool_name: str
    source_file: str
    entities: List[ParsedEntity] = field(default_factory=list)
    accounts_found: List[Dict[str, str]] = field(default_factory=list)
    emails_found: List[str] = field(default_factory=list)
    domains_found: List[str] = field(default_factory=list)
    phones_found: List[str] = field(default_factory=list)
    urls_found: List[str] = field(default_factory=list)
    raw_data: Any = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    success: bool = True
    error_message: Optional[str] = None
    
    @property
    def total_items(self) -> int:
        """Total number of items found."""
        return (
            len(self.entities) + 
            len(self.accounts_found) + 
            len(self.emails_found) + 
            len(self.domains_found) +
            len(self.phones_found) +
            len(self.urls_found)
        )


class BaseParser(ABC):
    """
    Abstract base class for tool output parsers.
    Each tool should have its own parser implementation.
    """
    
    # Override in subclasses
    TOOL_NAME: str = "generic"
    SUPPORTED_EXTENSIONS: List[str] = [".txt", ".json", ".csv", ".xml"]
    
    @abstractmethod
    def parse(self, file_path: str) -> ParsedResult:
        """
        Parse tool output file and extract structured data.
        
        Args:
            file_path: Path to the tool output file
            
        Returns:
            ParsedResult with extracted entities and metadata
        """
        pass
    
    def can_parse(self, file_path: str) -> bool:
        """Check if this parser can handle the given file."""
        import os
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.SUPPORTED_EXTENSIONS
    
    def _create_error_result(self, file_path: str, error: str) -> ParsedResult:
        """Create an error result."""
        return ParsedResult(
            tool_name=self.TOOL_NAME,
            source_file=file_path,
            success=False,
            error_message=error
        )
    
    def _extract_username_from_filename(self, file_path: str) -> Optional[str]:
        """Extract target username from typical filename patterns."""
        import os
        import re
        
        basename = os.path.basename(file_path)
        # Pattern: tool_username.ext or username_tool.ext
        patterns = [
            rf"{self.TOOL_NAME}_(.+?)\.",  # sherlock_johndoe.txt
            rf"(.+?)_{self.TOOL_NAME}\.",  # johndoe_sherlock.txt
        ]
        
        for pattern in patterns:
            match = re.search(pattern, basename, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None
