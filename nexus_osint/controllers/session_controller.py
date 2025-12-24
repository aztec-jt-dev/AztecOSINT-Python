"""
SessionController - Concrete Implementation of ISessionController

Manages investigation session state including case lifecycle, notes,
and context management. Provides centralized access to the active case
and its associated data.

This class extracts session/case management logic from the God Object MainController.
"""

from typing import Dict, Any, List, Optional
from nexus_osint.controllers.interfaces.i_session_controller import ISessionController
from nexus_osint.models.database import OSINTDatabase
from nexus_osint.services.logger import app_logger


class SessionController(ISessionController):
    """
    Concrete implementation of session and case management.
    
    Responsibilities:
    - Case lifecycle (create, load, activate)
    - Session context tracking
    - Notes persistence
    - Case profile management
    """
    
    def __init__(self, db_instance: Optional[OSINTDatabase] = None):
        """
        Initialize SessionController.
        
        Args:
            db_instance: Optional pre-configured database instance
        """
        self.db = db_instance
        self.current_case_id: Optional[str] = None
        self.current_case_name: Optional[str] = None
        self.current_case_profile: Dict[str, str] = {}
    
    def set_database_instance(self, db_instance: OSINTDatabase) -> None:
        """
        Set or update the database instance.
        
        Args:
            db_instance: Configured database instance
        """
        self.db = db_instance
    
    def create_case(
        self, 
        name: str, 
        description: str, 
        profile_data: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Create a new investigation case.
        
        Args:
            name: Case name
            description: Case description
            profile_data: Optional case profile (primary_name, primary_email, etc.)
            
        Returns:
            Case ID as string
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            app_logger.info(f"Creating case: {name}")
            
            case_id = self.db.create_case(name, description, profile_data=profile_data)
            
            app_logger.info(f"Case created with ID: {case_id}")
            return str(case_id)
            
        except Exception as e:
            app_logger.error(f"Failed to create case: {e}", exc_info=True)
            raise
    
    def load_cases(self) -> List[Dict[str, Any]]:
        """
        Load all investigation cases.
        
        Returns:
            List of case documents
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            cases = self.db.list_cases()
            app_logger.debug(f"Loaded {len(cases)} cases")
            return cases
            
        except Exception as e:
            app_logger.error(f"Failed to load cases: {e}", exc_info=True)
            return []
    
    def set_active_case(self, case_id: str, name: str) -> None:
        """
        Set the currently active investigation case.
        
        Loads case profile and prepares session context.
        
        Args:
            case_id: Case ID to activate
            name: Case name
            
        Raises:
            RuntimeError: If no database instance is configured
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        try:
            app_logger.info(f"Setting active case: {name} ({case_id})")
            
            self.current_case_id = case_id
            self.current_case_name = name
            
            # Load case profile
            case_doc = self.db.get_case(case_id)
            if case_doc:
                self.current_case_profile = case_doc.get("profile", {})
            else:
                app_logger.warning(f"Case document not found for ID: {case_id}")
                self.current_case_profile = {}
            
            app_logger.info(f"Active case set: {name}")
            
        except Exception as e:
            app_logger.error(f"Failed to set active case: {e}", exc_info=True)
            raise
    
    def get_active_case(self) -> Optional[Dict[str, Any]]:
        """
        Get the currently active case document.
        
        Returns:
            Active case document, or None if no case is active
        """
        if not self.current_case_id or not self.db:
            return None
        
        try:
            case_doc = self.db.get_case(self.current_case_id)
            return case_doc
        except Exception as e:
            app_logger.error(f"Failed to get active case: {e}", exc_info=True)
            return None
    
    def get_active_case_id(self) -> Optional[str]:
        """Get the ID of the currently active case."""
        return self.current_case_id
    
    def get_active_case_name(self) -> Optional[str]:
        """Get the name of the currently active case."""
        return self.current_case_name
    
    def save_note(self, content: str) -> None:
        """
        Save a note to the active case.
        
        Args:
            content: Note content
            
        Raises:
            RuntimeError: If no database instance or active case
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        if not self.current_case_id:
            raise RuntimeError("No active case selected")
        
        try:
            app_logger.info(f"Saving note to case {self.current_case_name}")
            
            self.db.add_case_note(self.current_case_id, content)
            self.db.log_activity(self.current_case_id, "note_added", "Added case note")
            
            app_logger.info("Note saved successfully")
            
        except Exception as e:
            app_logger.error(f"Failed to save note: {e}", exc_info=True)
            raise
    
    def load_notes(self) -> List[Dict[str, Any]]:
        """
        Load all notes for the active case.
        
        Returns:
            List of note documents
            
        Raises:
            RuntimeError: If no database instance or active case
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        if not self.current_case_id:
            return []
        
        try:
            notes = self.db.get_case_notes(self.current_case_id)
            app_logger.debug(f"Loaded {len(notes)} notes for case {self.current_case_name}")
            return notes
            
        except Exception as e:
            app_logger.error(f"Failed to load notes: {e}", exc_info=True)
            return []
    
    def get_case_profile(self) -> Dict[str, str]:
        """
        Get the profile data for the active case.
        
        Returns:
            Case profile dictionary
        """
        return self.current_case_profile.copy()
    
    def update_case_profile(self, profile_data: Dict[str, str]) -> None:
        """
        Update the profile data for the active case.
        
        Args:
            profile_data: Dictionary containing profile fields to update
            
        Raises:
            RuntimeError: If no database instance or active case
        """
        if not self.db:
            raise RuntimeError("No database instance configured")
        
        if not self.current_case_id:
            raise RuntimeError("No active case selected")
        
        try:
            app_logger.info(f"Updating case profile for {self.current_case_name}")
            
            # Update in-memory profile
            self.current_case_profile.update(profile_data)
            
            # Update in database
            self.db.cases.update_one(
                {"_id": self.db.ObjectId(self.current_case_id)},
                {"$set": {"profile": self.current_case_profile}}
            )
            
            app_logger.info("Case profile updated successfully")
            
        except Exception as e:
            app_logger.error(f"Failed to update case profile: {e}", exc_info=True)
            raise
