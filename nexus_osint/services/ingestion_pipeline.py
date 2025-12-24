"""
Ingestion Pipeline for NexusOSINT.

Automatically parses tool output files and ingests structured data
into the database with source attribution.
"""

import os
from typing import Dict, List, Optional, Type
from datetime import datetime, timezone

from nexus_osint.services.parsers.base_parser import BaseParser, ParsedResult, ParsedEntity
from nexus_osint.services.parsers.sherlock_parser import SherlockParser
from nexus_osint.services.parsers.maigret_parser import MaigretParser
from nexus_osint.services.parsers.holehe_parser import HoleheParser
from nexus_osint.services.parsers.generic_parser import GenericParser
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.logger import app_logger


class IngestionPipeline:
    """
    Orchestrates the parsing and ingestion of OSINT tool outputs.
    
    Features:
    - Automatic parser selection based on tool name
    - Entity creation and linking to cases
    - Source attribution tracking
    - Confidence scoring
    """
    
    def __init__(self, db: Optional[OSINTDatabase] = None):
        self.db = db
        self.parsers: Dict[str, BaseParser] = self._init_parsers()
        self.generic_parser = GenericParser()
        
        # Stats tracking
        self.ingestion_stats = {
            "files_processed": 0,
            "entities_created": 0,
            "errors": 0
        }
    
    def _init_parsers(self) -> Dict[str, BaseParser]:
        """Initialize parser registry."""
        return {
            "sherlock": SherlockParser(),
            "maigret": MaigretParser(),
            "holehe": HoleheParser(),
            # Add more parsers as they are created
            # "h8mail": H8mailParser(),
            # "amass": AmassParser(),
        }
    
    def get_parser(self, tool_name: str) -> BaseParser:
        """Get appropriate parser for a tool."""
        return self.parsers.get(tool_name.lower(), self.generic_parser)
    
    def parse_file(self, file_path: str, tool_name: Optional[str] = None) -> ParsedResult:
        """
        Parse a tool output file.
        
        Args:
            file_path: Path to the output file
            tool_name: Optional tool name override
            
        Returns:
            ParsedResult with extracted data
        """
        if not os.path.exists(file_path):
            return ParsedResult(
                tool_name=tool_name or "unknown",
                source_file=file_path,
                success=False,
                error_message="File not found"
            )
        
        # Infer tool name if not provided
        if not tool_name:
            tool_name = self._infer_tool_from_filename(file_path)
        
        parser = self.get_parser(tool_name)
        return parser.parse(file_path)
    
    def ingest(self, file_path: str, case_id: Optional[str] = None, 
               tool_name: Optional[str] = None) -> ParsedResult:
        """
        Parse and ingest a tool output file into the database.
        
        Args:
            file_path: Path to the output file
            case_id: Optional case ID to link entities
            tool_name: Optional tool name override
            
        Returns:
            ParsedResult with ingestion status
        """
        # Parse the file
        result = self.parse_file(file_path, tool_name)
        
        if not result.success:
            self.ingestion_stats["errors"] += 1
            app_logger.error(f"Ingestion failed for {file_path}: {result.error_message}")
            return result
        
        # Ingest to database if available
        if self.db and result.entities:
            for entity in result.entities:
                try:
                    entity_id = self._create_entity(entity, case_id, result.tool_name)
                    self.ingestion_stats["entities_created"] += 1
                    app_logger.info(f"Created entity {entity_id} from {result.tool_name}")
                except Exception as e:
                    app_logger.error(f"Failed to create entity: {e}")
                    self.ingestion_stats["errors"] += 1
        
        # Log activity
        if self.db and case_id:
            try:
                self.db.log_activity(
                    case_id, 
                    "data_ingested", 
                    f"Ingested {result.total_items} items from {result.tool_name}"
                )
            except Exception:
                pass
        
        self.ingestion_stats["files_processed"] += 1
        return result
    
    def _create_entity(self, entity: ParsedEntity, case_id: Optional[str], 
                       tool_name: str) -> str:
        """Create an entity in the database."""
        if not self.db:
            raise ValueError("Database not configured")
        
        # Add source info to metadata
        entity.metadata["ingested_at"] = datetime.now(timezone.utc)
        entity.metadata["source_tool"] = tool_name
        
        # Create entity
        entity_id = self.db.add_or_update_entity(
            entity_type=entity.entity_type,
            names=entity.names,
            digital_footprint=entity.digital_footprint,
            metadata=entity.metadata,
            case_id=case_id
        )
        
        # Create source record
        source_id = self.db.add_source(
            url=f"tool://{tool_name}",
            reliability_score=entity.confidence,
            archive_type="osint_tool"
        )
        
        return entity_id
    
    def _infer_tool_from_filename(self, file_path: str) -> str:
        """Infer tool name from filename patterns."""
        basename = os.path.basename(file_path).lower()
        
        for tool_name in self.parsers.keys():
            if tool_name in basename:
                return tool_name
        
        return "unknown"
    
    def ingest_directory(self, dir_path: str, case_id: Optional[str] = None) -> List[ParsedResult]:
        """
        Ingest all recognizable files in a directory.
        
        Args:
            dir_path: Path to directory
            case_id: Optional case ID to link entities
            
        Returns:
            List of ParsedResults
        """
        results = []
        
        for filename in os.listdir(dir_path):
            file_path = os.path.join(dir_path, filename)
            if os.path.isfile(file_path):
                result = self.ingest(file_path, case_id)
                results.append(result)
        
        return results
    
    def get_stats(self) -> Dict[str, int]:
        """Get ingestion statistics."""
        return self.ingestion_stats.copy()
    
    def reset_stats(self) -> None:
        """Reset ingestion statistics."""
        self.ingestion_stats = {
            "files_processed": 0,
            "entities_created": 0,
            "errors": 0
        }
