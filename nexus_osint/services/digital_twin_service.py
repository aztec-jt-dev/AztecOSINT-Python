"""
Digital Twin Service - End-to-end 3D identity reconstruction orchestration.

Coordinates between Gemini analysis, mesh generation, GridFS storage,
and MongoDB persistence to create complete 3D identity models.
"""

import logging
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

from nexus_osint.ai.identity_engine import IdentityEngine
from nexus_osint.ai.mesh_generator import MeshGenerator
from nexus_osint.services.gridfs_manager import GridFSManager
from nexus_osint.models.twin_schemas import (
    ThreeDSnapshot,
    MeshAsset,
    TextureMap,
    MeshQuality,
    ReconstructionMethod,
    AgePrediction
)

logger = logging.getLogger(__name__)


class DigitalTwinService:
    """
    Orchestrates the complete 3D identity reconstruction pipeline.
    
    Workflow:
    1. Analyze photos with Gemini
    2. Generate 3D mesh with InsightFace
    3. Upload assets to GridFS
    4. Create snapshot document in MongoDB
    5. (Optional) Generate age progressions
    """
    
    def __init__(
        self,
        mongo_uri: str,
        gemini_api_key: str,
        database_name: str = "Nexus"
    ):
        """
        Initialize the Digital Twin service.
        
        Args:
            mongo_uri: MongoDB connection string
            gemini_api_key: Gemini API key
            database_name: MongoDB database name
        """
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        
        # Initialize components
        self.identity_engine = IdentityEngine(api_key=gemini_api_key)
        self.mesh_generator = MeshGenerator()
        self.gridfs_manager = GridFSManager(mongo_uri, database_name)
        
        # MongoDB client for snapshot documents
        self.client = None
        self.db = None
        
        logger.info("DigitalTwinService initialized")
    
    async def connect(self):
        """Connect to MongoDB."""
        from motor.motor_asyncio import AsyncIOMotorClient
        
        if not self.client:
            self.client = AsyncIOMotorClient(self.mongo_uri)
            self.db = self.client[self.database_name]
            await self.gridfs_manager.connect()
            logger.info("DigitalTwinService connected to MongoDB")
    
    async def create_digital_twin(
        self,
        photo_paths: List[str],
        case_id: str,
        target_name: str,
        intel_object_id: str,
        quality: MeshQuality = MeshQuality.MEDIUM,
        generate_age_variants: bool = False
    ) -> str:
        """
        Create a complete digital twin from photos.
        
        Args:
            photo_paths: List of photo file paths
            case_id: Case ID
            target_name: Target's name
            intel_object_id: Associated intel object ID
            quality: Mesh quality level
            generate_age_variants: Whether to generate age progressions
        
        Returns:
            Snapshot ID
        """
        await self.connect()
        
        logger.info(f"Creating digital twin for '{target_name}' from {len(photo_paths)} photos")
        
        # Step 1: Upload photos to GridFS
        photo_ids = []
        for photo_path in photo_paths:
            try:
                photo_id = await self.gridfs_manager.upload_photo(
                    photo_path,
                    case_id=case_id,
                    intel_object_id=intel_object_id
                )
                photo_ids.append(photo_id)
                logger.info(f"Uploaded photo: {Path(photo_path).name} -> {photo_id}")
            except Exception as e:
                logger.error(f"Failed to upload {photo_path}: {e}")
        
        if not photo_ids:
            raise ValueError("No photos could be uploaded")
        
        # Step 2: Analyze with Gemini
        logger.info("Analyzing facial structure with Gemini...")
        gemini_analysis = self.identity_engine.analyze_facial_structure(
            photo_paths=photo_paths,
            target_name=target_name
        )
        
        # Step 3: Generate 3D mesh
        logger.info(f"Generating {quality.value} quality 3D mesh...")
        primary_photo = photo_paths[0]
        
        # Generate to temp directory
        import tempfile
        temp_dir = Path(tempfile.mkdtemp(prefix="nexus_twin_"))
        mesh_path = temp_dir / "model.obj"
        
        mesh_metadata = self.mesh_generator.generate_mesh_from_photo(
            photo_path=primary_photo,
            output_path=str(mesh_path),
            quality=quality,
            gemini_analysis=gemini_analysis
        )
        
        texture_path = temp_dir / "texture.png"
        
        # Step 4: Upload mesh and texture to GridFS
        snapshot_id = f"twin_{target_name.lower().replace(' ', '_')}_{int(datetime.utcnow().timestamp())}"
        
        mesh_gridfs_id = await self.gridfs_manager.upload_mesh(
            file_path=str(mesh_path),
            snapshot_id=snapshot_id,
            mesh_format="obj",
            poly_count=mesh_metadata["poly_count"],
            vertex_count=mesh_metadata["vertex_count"]
        )
        
        texture_gridfs_id = await self.gridfs_manager.upload_texture(
            file_path=str(texture_path),
            snapshot_id=snapshot_id,
            texture_type="diffuse",
            resolution="1024x1024"
        )
        
        # Step 5: Create snapshot document
        mesh_asset = MeshAsset(
            format="obj",
            gridfs_id=mesh_gridfs_id,
            poly_count=mesh_metadata["poly_count"],
            vertex_count=mesh_metadata["vertex_count"],
            has_uv=True,
            has_normals=True
        )
        
        texture_maps = [
            TextureMap(
                type="diffuse",
                gridfs_id=texture_gridfs_id,
                resolution="1024x1024",
                format="png"
            )
        ]
        
        age_predictions = []
        
        # Step 6: Generate age progressions (optional)
        if generate_age_variants:
            logger.info("Generating age progressions...")
            for years in [5, 10]:
                try:
                    age_data = self.identity_engine.generate_age_progression(
                        base_photo_path=primary_photo,
                        years_forward=years,
                        current_age=gemini_analysis_data.get("predicted_age")
                    )
                    
                    # For now, reference the base texture (would need image generation for real aged texture)
                    prediction = AgePrediction(
                        years_delta=years,
                        predicted_age=age_data["predicted_age"],
                        texture_gridfs_id=texture_gridfs_id,  # Placeholder
                        confidence=age_data["confidence"],
                        forensic_notes=age_data.get("notes", "")
                    )
                    age_predictions.append(prediction)
                    
                except Exception as e:
                    logger.warning(f"Age progression failed for +{years} years: {e}")
        
        # Create snapshot document
        snapshot = ThreeDSnapshot(
            snapshot_id=snapshot_id,
            intel_object_id=intel_object_id,
            case_id=case_id,
            target_name=target_name,
            source_photo_ids=photo_ids,
            primary_photo_id=photo_ids[0],
            gemini_analysis=gemini_analysis,
            base_mesh=mesh_asset,
            texture_maps=texture_maps,
            quality=quality,
            reconstruction_method=ReconstructionMethod.GEMINI_GUIDED,
            age_predictions=age_predictions
        )
        
        # Save to MongoDB
        await self.db["3d_snapshots"].insert_one(snapshot.dict())
        
        # Cleanup temp files
        import shutil
        shutil.rmtree(temp_dir)
        
        logger.info(f"Digital twin created successfully: {snapshot_id}")
        logger.info(f"  - Vertices: {mesh_metadata['vertex_count']}")
        logger.info(f"  - Polygons: {mesh_metadata['poly_count']}")
        logger.info(f"  - Gemini confidence: {gemini_analysis.confidence_score:.2f}")
        logger.info(f"  - Age variants: {len(age_predictions)}")
        
        return snapshot_id
    
    async def get_snapshot(self, snapshot_id: str) -> Optional[ThreeDSnapshot]:
        """
        Retrieve a 3D snapshot from MongoDB.
        
        Args:
            snapshot_id: Snapshot identifier
        
        Returns:
            ThreeDSnapshot or None
        """
        await self.connect()
        
        doc = await self.db["3d_snapshots"].find_one({"snapshot_id": snapshot_id})
        
        if doc:
            doc.pop("_id", None)
            return ThreeDSnapshot(**doc)
        
        return None
    
    async def list_snapshots(self, case_id: Optional[str] = None, limit: int = 50) -> List[ThreeDSnapshot]:
        """
        List 3D snapshots with optional case filter.
        
        Args:
            case_id: Filter by case ID
            limit: Maximum results
        
        Returns:
            List of snapshots
        """
        await self.connect()
        
        query = {}
        if case_id:
            query["case_id"] = case_id
        
        cursor = self.db["3d_snapshots"].find(query).sort("created_at", -1).limit(limit)
        
        snapshots = []
        async for doc in cursor:
            doc.pop("_id", None)
            snapshots.append(ThreeDSnapshot(**doc))
        
        return snapshots
    
    async def download_snapshot_assets(self, snapshot_id: str, output_dir: str) -> Dict[str, str]:
        """
        Download all assets for a snapshot.
        
        Args:
            snapshot_id: Snapshot ID
            output_dir: Directory to save files
        
        Returns:
            Dict mapping asset type to file path
        """
        await self.connect()
        
        snapshot = await self.get_snapshot(snapshot_id)
        if not snapshot:
            raise ValueError(f"Snapshot not found: {snapshot_id}")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        assets = {}
        
        # Download mesh
        mesh_path = output_path / f"{snapshot_id}.obj"
        await self.gridfs_manager.download_file(snapshot.base_mesh.gridfs_id, str(mesh_path))
        assets["mesh"] = str(mesh_path)
        
        # Download textures
        for i, texture in enumerate(snapshot.texture_maps):
            texture_path = output_path / f"{snapshot_id}_{texture.type}.{texture.format}"
            await self.gridfs_manager.download_file(texture.gridfs_id, str(texture_path))
            assets[f"texture_{texture.type}"] = str(texture_path)
        
        logger.info(f"Downloaded {len(assets)} assets to {output_dir}")
        
        return assets
    
    def close(self):
        """Close all connections."""
        if self.client:
            self.client.close()
        self.gridfs_manager.close()
        logger.info("DigitalTwinService closed")
