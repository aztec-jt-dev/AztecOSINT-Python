"""
ISessionController - Interface for Session & Case Management

This interface defines the contract for managing investigation sessions,
including case lifecycle, notes, and context management.

Following the Interface Segregation Principle (ISP), this interface
focuses on session state and case management.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional


class ISessionController(ABC):
    """
    Abstract interface for session and case management.
    
    Responsibilities:
    - Case lifecycle (create, load, activate)
    - Session context management
    - Notes persistence and retrieval
    - Case profile management
    """
    
    @abstractmethod
    def create_case(self, name: str, description: str, profile_data: Optional[Dict[str, str]] = None) -> str:
        """
        Create a new investigation case.
        
        Args:
            name: Case name
            description: Case description
            profile_data: Optional case profile containing:
                - primary_name: str
                - primary_email: str
                - primary_domain: str
                - primary_phone: str
                - primary_url: str
                
        Returns:
            Case ID (ObjectId as string)
            
        Raises:
            CaseCreationError: If case creation fails
        """
        pass
    
    @abstractmethod
    def load_cases(self) -> List[Dict[str, Any]]:
        """
        Load all investigation cases.
        
        Returns:
            List of case documents containing:
                - _id: ObjectId
                - name: str
                - description: str
                - created_at: datetime
                - entities: List[ObjectId]
                - profile: Dict
        """
        pass
    
    @abstractmethod
    def set_active_case(self, case_id: str, name: str) -> None:
        """
        Set the currently active investigation case.
        
        This updates the session context and loads case-specific data.
        
        Args:
            case_id: Case ID to activate
            name: Case name (for display purposes)
            
        Raises:
            CaseNotFoundError: If case doesn't exist
        """
        pass
    
    @abstractmethod
    def get_active_case(self) -> Optional[Dict[str, Any]]:
        """
        Get the currently active case.
        
        Returns:
            Active case document, or None if no case is active
        """
        pass
    
    @abstractmethod
    def get_active_case_id(self) -> Optional[str]:
        """
        Get the ID of the currently active case.
        
        Returns:
            Active case ID, or None if no case is active
        """
        pass
    
    @abstractmethod
    def get_active_case_name(self) -> Optional[str]:
        """
        Get the name of the currently active case.
        
        Returns:
            Active case name, or None if no case is active
        """
        pass
    
    @abstractmethod
    def save_note(self, content: str) -> None:
        """
        Save a note to the active case.
        
        Args:
            content: Note content
            
        Raises:
            NoCaseActiveError: If no case is currently active
        """
        pass
    
    @abstractmethod
    def load_notes(self) -> List[Dict[str, Any]]:
        """
        Load all notes for the active case.
        
        Returns:
            List of note documents containing:
                - author: str
                - timestamp: datetime
                - content: str
                
        Raises:
            NoCaseActiveError: If no case is currently active
        """
        pass
    
    @abstractmethod
    def get_case_profile(self) -> Dict[str, str]:
        """
        Get the profile data for the active case.
        
        Returns:
            Case profile dictionary with keys:
                - primary_name
                - primary_email
                - primary_domain
                - primary_phone
                - primary_url
                
        Returns empty dict if no case is active.
        """
        pass
    
    @abstractmethod
    def update_case_profile(self, profile_data: Dict[str, str]) -> None:
        """
        Update the profile data for the active case.
        
        Args:
            profile_data: Dictionary containing profile fields to update
            
        Raises:
            NoCaseActiveError: If no case is currently active
        """
        pass
