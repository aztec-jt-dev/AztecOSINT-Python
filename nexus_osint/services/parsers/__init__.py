"""
Tool output parsers for NexusOSINT automated ingestion.
"""

from nexus_osint.services.parsers.base_parser import BaseParser, ParsedEntity, ParsedResult
from nexus_osint.services.parsers.sherlock_parser import SherlockParser
from nexus_osint.services.parsers.maigret_parser import MaigretParser
from nexus_osint.services.parsers.holehe_parser import HoleheParser
from nexus_osint.services.parsers.generic_parser import GenericParser

__all__ = [
    'BaseParser',
    'ParsedEntity', 
    'ParsedResult',
    'SherlockParser',
    'MaigretParser',
    'HoleheParser',
    'GenericParser'
]
