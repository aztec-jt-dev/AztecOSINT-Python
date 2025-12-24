"""
3D Identity Reconstruction schemas for MongoDB.

Collections:
- 3d_snapshots: Stores metadata and references to 3D model assets
- GridFS: Stores actual .OBJ, .GLB, and texture files
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field
from bson import ObjectId


class HeadShapeType(str, Enum):
    """Categorical head shape classifications."""
    OVAL = "oval"
    ROUND = "round"
    SQUARE = "square"
    HEART = "heart"
    OBLONG = "oblong"
    DIAMOND = "diamond"
    TRIANGULAR = "triangular"


class MeshQuality(str, Enum):
    """Quality levels for 3D mesh generation."""
    LOW = "low"          # Quick preview, low poly count
    MEDIUM = "medium"    # Balanced quality/performance
    HIGH = "high"        # High fidelity for presentation
    ULTRA = "ultra"      # Maximum detail for analysis


class ReconstructionMethod(str, Enum):
    """Methods used for 3D reconstruction."""
    DECA = "deca"                    # DECA model
    INSIGHTFACE = "insightface"      # InsightFace
    GEMINI_GUIDED = "gemini_guided"  # Gemini 3 AI-guided
    PHOTOGRAMMETRY = "photogrammetry"  # Multi-view reconstruction
    HYBRID = "hybrid"                # Combination of methods


class FacialLandmark(BaseModel):
    """3D coordinate for a facial landmark."""
    name: str  # e.g., "left_eye", "nose_tip", "mouth_corner_left"
    x: float
    y: float
    z: float
    confidence: float = 1.0


class IdentifyingMark(BaseModel):
    """Identifying marks like scars, tattoos, birthmarks."""
    type: str  # "scar", "tattoo", "birthmark", "piercing"
    description: str
    x: float  # Normalized texture coordinate (0-1)
    y: float
    z: Optional[float] = None  # 3D position if available
    confidence: float = 0.0


class TextureMap(BaseModel):
    """PBR texture map reference."""
    type: str  # "diffuse", "normal", "roughness", "metallic", "ao"
    gridfs_id: str  # GridFS file ID
    resolution: str  # e.g., "2048x2048"
    format: str = "png"  # File format


class MeshAsset(BaseModel):
    """3D mesh file reference."""
    format: str  # "obj", "glb", "fbx"
    gridfs_id: str  # GridFS file ID
    poly_count: int
    vertex_count: int
    has_uv: bool = True
    has_normals: bool = True


class GeminiAnalysis(BaseModel):
    """Gemini 3 visual reasoning output."""
    head_shape: HeadShapeType
    skin_tone_hex: str  # Hex color code
    facial_landmarks: List[FacialLandmark]
    identifying_marks: List[IdentifyingMark]
    confidence_score: float  # Overall confidence (0-1)
    analysis_timestamp: datetime = Field(default_factory=datetime.utcnow)
    model_version: str = "gemini-3-pro-vision"
    input_photo_ids: List[str] = Field(default_factory=list)


class AgePrediction(BaseModel):
    """Age progression prediction."""
    years_delta: int  # +5, +10, etc.
    predicted_age: int
    texture_gridfs_id: str  # GridFS ID for aged texture
    confidence: float
    forensic_notes: str = ""
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class ModelRefinement(BaseModel):
    """History of model refinements."""
    refinement_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    trigger: str  # "new_photo", "manual", "ai_suggestion"
    changes: List[str]  # List of what changed
    quality_score: float  # 0-1
    mesh_gridfs_id: Optional[str] = None


class ThreeDSnapshot(BaseModel):
    """MongoDB document schema for the '3d_snapshots' collection."""
    
    # Identification
    snapshot_id: str = Field(..., description="Unique snapshot identifier")
    intel_object_id: str = Field(..., description="Link to intel_objects collection")
    case_id: str
    target_name: str
    
    # Source data
    source_photo_ids: List[str] = Field(default_factory=list, description="GridFS IDs of source photos")
    primary_photo_id: str = Field(..., description="Main photo used for reconstruction")
    
    # Gemini analysis
    gemini_analysis: Optional[GeminiAnalysis] = None
    
    # 3D Assets
    base_mesh: MeshAsset
    texture_maps: List[TextureMap] = Field(default_factory=list)
    quality: MeshQuality = MeshQuality.MEDIUM
    reconstruction_method: ReconstructionMethod
    
    # Refinement history
    refinements: List[ModelRefinement] = Field(default_factory=list)
    current_version: int = 1
    
    # Age predictions (SaaS feature)
    age_predictions: List[AgePrediction] = Field(default_factory=list)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str = "system"
    
    # Statistics
    view_count: int = 0
    export_count: int = 0
    
    # Tags and notes
    tags: List[str] = Field(default_factory=list)
    notes: str = ""
    
    class Config:
        json_encoders = {ObjectId: str}
        schema_extra = {
            "example": {
                "snapshot_id": "twin_johndoe_1703400000",
                "intel_object_id": "507f1f77bcf86cd799439011",
                "case_id": "case_suspect_001",
                "target_name": "John Doe",
                "primary_photo_id": "gridfs_photo_001",
                "quality": "high",
                "reconstruction_method": "gemini_guided",
                "current_version": 3
            }
        }


class PhotoUploadMetadata(BaseModel):
    """Metadata for photo uploads to GridFS."""
    upload_id: str
    filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    case_id: str
    intel_object_id: Optional[str] = None
    exif_data: Dict[str, Any] = Field(default_factory=dict)
    detected_faces: int = 0
    suitable_for_3d: bool = False  # Quality check result
