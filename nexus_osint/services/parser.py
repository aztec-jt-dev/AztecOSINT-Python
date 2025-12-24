"""
Result Parser for NexusOSINT.

Enhanced file watcher that monitors the results directory and uses
the IngestionPipeline for structured parsing and entity creation.
"""

import os
import glob
from datetime import datetime, timezone
from PySide6.QtCore import QObject, Signal, QFileSystemWatcher

from nexus_osint.services.ingestion_pipeline import IngestionPipeline
from nexus_osint.services.parsers.base_parser import ParsedResult


class ResultParser(QObject):
    """
    Watches the 'results' directory for new files and triggers
    automated ingestion via the IngestionPipeline.
    
    Signals:
        data_parsed: Emitted when a file is successfully parsed
        ingestion_complete: Emitted with ParsedResult after ingestion
    """
    data_parsed = Signal(dict)  # Legacy signal for backward compatibility
    ingestion_complete = Signal(object)  # New signal with ParsedResult
    
    # Supported file extensions to watch
    WATCHED_EXTENSIONS = ['.json', '.txt', '.csv', '.xml']
    
    def __init__(self, results_dir: str = "results", pipeline: IngestionPipeline = None):
        super().__init__()
        self.results_dir = os.path.abspath(results_dir)
        if not os.path.exists(self.results_dir):
            os.makedirs(self.results_dir, mode=0o700)
        
        self.pipeline = pipeline or IngestionPipeline()
        self.processed_files = set()
        self.current_case_id = None
        
        # Set up file system watcher
        self.watcher = QFileSystemWatcher([self.results_dir])
        self.watcher.directoryChanged.connect(self.scan_directory)
    
    def set_case_context(self, case_id: str) -> None:
        """Set the active case for entity linking."""
        self.current_case_id = case_id
    
    def set_database(self, db) -> None:
        """Set the database for the ingestion pipeline."""
        self.pipeline.db = db
    
    def scan_directory(self) -> None:
        """Scan for new files in the results directory."""
        for ext in self.WATCHED_EXTENSIONS:
            pattern = os.path.join(self.results_dir, f"*{ext}")
            for file_path in glob.glob(pattern):
                if file_path not in self.processed_files:
                    self.process_file(file_path)
    
    def process_file(self, file_path: str) -> None:
        """
        Process a single result file using the ingestion pipeline.
        """
        try:
            # Use the enhanced ingestion pipeline
            result = self.pipeline.ingest(
                file_path, 
                case_id=self.current_case_id
            )
            
            self.processed_files.add(file_path)
            
            # Emit new structured signal
            self.ingestion_complete.emit(result)
            
            # Emit legacy signal for backward compatibility
            legacy_data = {
                "tool": result.tool_name,
                "raw_data": result.raw_data,
                "timestamp": result.timestamp,
                "source_file": file_path,
                "entities_count": len(result.entities),
                "items_found": result.total_items,
                "success": result.success
            }
            self.data_parsed.emit(legacy_data)
            
            if result.success:
                print(f"[Parser] Ingested {result.total_items} items from {result.tool_name}")
            else:
                print(f"[Parser] Error processing {file_path}: {result.error_message}")
                
        except Exception as e:
            print(f"[Parser] Error processing {file_path}: {e}")
    
    def manual_ingest(self, file_path: str, tool_name: str = None) -> ParsedResult:
        """
        Manually trigger ingestion of a specific file.
        
        Args:
            file_path: Path to the file
            tool_name: Optional tool name override
            
        Returns:
            ParsedResult from ingestion
        """
        result = self.pipeline.ingest(file_path, self.current_case_id, tool_name)
        self.processed_files.add(file_path)
        return result
    
    def get_stats(self) -> dict:
        """Get ingestion statistics."""
        return {
            **self.pipeline.get_stats(),
            "files_watched": len(self.processed_files)
        }
