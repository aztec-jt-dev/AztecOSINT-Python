"""
Pydantic models for the Nexus MongoDB collections.

Collections:
- sessions: Tool execution session metadata and state snapshots
- telemetry_stream: Real-time callback data from running tools (capped collection)
- intel_objects: Deduplicated OSINT findings (Evidence Board)
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
from pydantic import BaseModel, Field
from bson import ObjectId


class PyObjectId(ObjectId):
    """Custom Pydantic type for MongoDB ObjectId."""
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __modify_schema__(cls, field_schema):
        field_schema.update(type="string")


class SessionStatus(str, Enum):
    """Session execution status."""
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ZOMBIE = "zombie"
    TERMINATED = "terminated"


class TelemetryType(str, Enum):
    """Types of telemetry messages from tools."""
    PROGRESS = "progress"
    FINDING = "finding"
    ERROR = "error"
    LOG = "log"
    HEARTBEAT = "heartbeat"


class IntelType(str, Enum):
    """Types of intelligence objects."""
    EMAIL = "email"
    IP = "ip"
    DOMAIN = "domain"
    USERNAME = "username"
    PHONE = "phone"
    URL = "url"
    HASH = "hash"
    CVE = "cve"
    OTHER = "other"


# ============================================================================
# SESSION COLLECTION
# ============================================================================

class SessionEnvironment(BaseModel):
    """Environment variables and configuration for a session."""
    proxy: Optional[str] = None
    user_agent: Optional[str] = None
    api_keys: Dict[str, str] = Field(default_factory=dict)  # Encrypted at rest
    custom_vars: Dict[str, str] = Field(default_factory=dict)


class SessionSnapshot(BaseModel):
    """Terminal scrollback snapshot (Investigation Ghost)."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    scrollback_buffer: str = ""  # Full terminal output via `kitten @ get-text`
    cursor_position: Optional[Dict[str, int]] = None
    exit_code: Optional[int] = None


class SessionDocument(BaseModel):
    """MongoDB document schema for the 'sessions' collection."""
    
    # Primary identifiers
    session_id: str = Field(..., description="Unique session identifier")
    case_id: str = Field(..., description="Associated case ID")
    
    # Tool metadata
    plugin_name: str
    plugin_version: str = "unknown"
    target: str = Field(..., description="Investigation target (username, domain, etc)")
    
    # Execution tracking
    status: SessionStatus = SessionStatus.RUNNING
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    
    # Environment & configuration
    environment: SessionEnvironment = Field(default_factory=SessionEnvironment)
    working_dir: str
    output_dir: str
    
    # State snapshots
    last_snapshot: Optional[SessionSnapshot] = None
    snapshots: List[SessionSnapshot] = Field(default_factory=list)
    
    # Telemetry tracking
    telemetry_count: int = 0
    last_telemetry_at: Optional[datetime] = None
    
    # Results
    findings_count: int = 0
    output_files: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    
    # Metadata
    created_by: str = "system"
    tags: List[str] = Field(default_factory=list)
    notes: str = ""
    
    class Config:
        json_encoders = {ObjectId: str}
        schema_extra = {
            "example": {
                "session_id": "sherlock_1703400000",
                "case_id": "case_suspect_001",
                "plugin_name": "sherlock",
                "target": "johndoe",
                "status": "running",
                "working_dir": "/tools/sherlock",
                "output_dir": "/results/case_suspect_001/sherlock_1703400000"
            }
        }


# ============================================================================
# TELEMETRY_STREAM COLLECTION (Capped/Time-Series)
# ============================================================================

class TelemetryDocument(BaseModel):
    """MongoDB document schema for the 'telemetry_stream' collection (capped)."""
    
    # Identifiers
    session_id: str = Field(..., description="Source session ID")
    sequence: int = Field(..., description="Message sequence number per session")
    
    # Message metadata
    type: TelemetryType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # Payload
    data: Dict[str, Any] = Field(..., description="Structured payload from tool")
    raw_log: str = Field(..., description="Raw socket message for OpSec audit")
    
    # Processing flags
    processed: bool = False
    ai_analyzed: bool = False
    high_value: bool = False  # Flags for AI-Observer to prioritize
    
    class Config:
        json_encoders = {ObjectId: str}
        schema_extra = {
            "example": {
                "session_id": "sherlock_1703400000",
                "sequence": 42,
                "type": "finding",
                "data": {
                    "platform": "Twitter",
                    "url": "https://twitter.com/johndoe",
                    "confidence": 0.95
                },
                "raw_log": "{\"type\":\"finding\",\"platform\":\"Twitter\"...}",
                "high_value": True
            }
        }


# ============================================================================
# INTEL_OBJECTS COLLECTION (Deduplicated Evidence Board)
# ============================================================================

class IntelSource(BaseModel):
    """Source attribution for an intelligence object."""
    session_id: str
    plugin_name: str
    tags: List[str] = []
    notes: Optional[str] = None
    
    # Visual Evidence (from reverse image search)
    visual_evidence: List[Dict[str, Any]] = []  # List of GridFS refs with metadata
    visual_evidence_hashes: List[str] = []  # Image hashes for duplicate detection
    
    found_at: datetime = Field(default_factory=datetime.utcnow)
    confidence: float = 0.0


class IntelDocument(BaseModel):
    """MongoDB document schema for the 'intel_objects' collection."""
    
    # Unique identifier (deduplication key)
    value: str = Field(..., description="The actual intelligence value (email, IP, etc)")
    type: IntelType
    
    # Enrichment
    labels: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Attribution (multi-source tracking)
    sources: List[IntelSource] = Field(default_factory=list)
    first_seen: datetime = Field(default_factory=datetime.utcnow)
    last_seen: datetime = Field(default_factory=datetime.utcnow)
    
    # Analysis
    analyzed: bool = False
    risk_score: Optional[float] = None
    notes: str = ""
    
    # Case tracking
    case_ids: List[str] = Field(default_factory=list)
    
    class Config:
        json_encoders = {ObjectId: str}
        schema_extra = {
            "example": {
                "value": "suspect@example.com",
                "type": "email",
                "labels": ["target", "primary"],
                "sources": [
                    {
                        "session_id": "sherlock_1703400000",
                        "plugin_name": "sherlock",
                        "confidence": 0.9
                    }
                ],
                "case_ids": ["case_suspect_001"]
            }
        }


# ============================================================================
# CHANGE STREAM EVENT SCHEMAS
# ============================================================================

class ChangeStreamEvent(BaseModel):
    """Wrapper for MongoDB Change Stream events."""
    operation_type: str  # "insert", "update", "delete"
    document_key: Dict[str, Any]
    full_document: Optional[Dict[str, Any]] = None
    update_description: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
