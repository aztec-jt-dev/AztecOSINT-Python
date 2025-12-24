"""
Case Management Schemas - Pydantic models for case data.

Defines the structure for case storage in MongoDB with validation.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from enum import Enum

from pydantic import BaseModel, Field
from bson import ObjectId


class CaseStatus(str, Enum):
    """Case status enumeration."""
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class CaseType(str, Enum):
    """Case type enumeration."""
    INVESTIGATION = "investigation"
    RESEARCH = "research"
    AUDIT = "audit"
    SURVEILLANCE = "surveillance"
    FORENSIC = "forensic"
    BACKGROUND_CHECK = "background_check"


class CasePriority(int, Enum):
    """Case priority levels (1-5, 5 highest)."""
    LOWEST = 1
    LOW = 2
    MEDIUM = 3
    HIGH = 4
    CRITICAL = 5


class CaseMetadata(BaseModel):
    """Case metadata for quick stats."""
    entity_count: int = 0
    evidence_count: int = 0
    note_count: int = 0
    attachment_count: int = 0
    last_activity: Optional[datetime] = None
    progress_percentage: int = 0  # 0-100


class Case(BaseModel):
    """
    Main case model for OSINT investigations.
    
    Represents a complete investigation case with all metadata,
    status tracking, and organizational features.
    """
    
    # Core fields
    id: Optional[str] = Field(default=None, alias="_id")
    name: str = Field(..., min_length=1, max_length=200)
    case_number: Optional[str] = None  # Auto-generated unique identifier
    
    # Classification
    case_type: CaseType = CaseType.INVESTIGATION
    status: CaseStatus = CaseStatus.ACTIVE
    priority: CasePriority = CasePriority.MEDIUM
    
    # Description & Notes
    description: str = ""
    objectives: List[str] = []
    tags: List[str] = []
    
    # People
    investigator: str = "Unknown"  # User who owns the case
    team_members: List[str] = []
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    due_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Metadata
    metadata: CaseMetadata = Field(default_factory=CaseMetadata)
    
    # Settings & Config
    settings: Dict[str, Any] = {}
    
    # Flags
    is_pinned: bool = False
    is_archived: bool = False
    is_template: bool = False
    
    # References
    parent_case_id: Optional[str] = None  # For sub-investigations
    related_case_ids: List[str] = []
    
    class Config:
        use_enum_values = True
        populate_by_name = True
    
    def to_mongo(self) -> Dict[str, Any]:
        """Convert to MongoDB document."""
        data = self.model_dump(by_alias=True, exclude_none=True)
        
        # Convert ObjectId if present
        if data.get('_id'):
            data['_id'] = ObjectId(data['_id'])
        
        return data
    
    @classmethod
    def from_mongo(cls, data: Dict[str, Any]) -> "Case":
        """Create from MongoDB document."""
        if '_id' in data:
            data['_id'] = str(data['_id'])
        
        return cls(**data)
    
    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.utcnow()
    
    def increment_entity_count(self, amount: int = 1):
        """Increment entity count in metadata."""
        self.metadata.entity_count += amount
        self.update_timestamp()
    
    def set_status(self, status: CaseStatus):
        """Update case status and set completion timestamp if completed."""
        self.status = status
        
        if status == CaseStatus.COMPLETED and not self.completed_at:
            self.completed_at = datetime.utcnow()
        
        self.update_timestamp()
    
    def get_age_days(self) -> int:
        """Get age of case in days."""
        return (datetime.utcnow() - self.created_at).days
    
    def is_overdue(self) -> bool:
        """Check if case is past due date."""
        if not self.due_date:
            return False
        
        return datetime.utcnow() > self.due_date and self.status not in [CaseStatus.COMPLETED, CaseStatus.ARCHIVED]


class CaseFilter(BaseModel):
    """Filter criteria for case queries."""
    
    status: Optional[List[CaseStatus]] = None
    case_type: Optional[List[CaseType]] = None
    priority: Optional[List[CasePriority]] = None
    investigator: Optional[str] = None
    tags: Optional[List[str]] = None
    is_pinned: Optional[bool] = None
    is_archived: bool = False  # Default: don't show archived
    search_term: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


class CaseSortField(str, Enum):
    """Sort fields for case queries."""
    NAME = "name"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    PRIORITY = "priority"
    STATUS = "status"
    DUE_DATE = "due_date"


class CaseSort(BaseModel):
    """Sort configuration for case queries."""
    field: CaseSortField = CaseSortField.UPDATED_AT
    ascending: bool = False  # Default: newest first
