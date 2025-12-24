"""
GridFS File Manager - MongoDB GridFS integration for 3D assets.

Handles upload, download, and management of large binary files:
- Photos (.jpg, .png)
- 3D meshes (.obj, .glb)
- Texture maps (.png)
- Age progression textures
"""

import os
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from io import BytesIO
from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorGridFSBucket
from bson import ObjectId
import mimetypes

from nexus_osint.models.twin_schemas import PhotoUploadMetadata

logger = logging.getLogger(__name__)


class GridFSManager:
    """
    Async GridFS file manager for large binary assets.
    
    Features:
    - Photo upload with EXIF extraction
    - 3D mesh storage
    - Texture map management
    - Streaming downloads
    - Metadata tracking
    """
    
    def __init__(self, mongo_uri: str, database_name: str = "Nexus"):
        """
        Initialize GridFS manager.
        
        Args:
            mongo_uri: MongoDB connection string
            database_name: Database name
        """
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.client: Optional[AsyncIOMotorClient] = None
        self.db = None
        self.fs: Optional[AsyncIOMotorGridFSBucket] = None
    
    async def connect(self):
        """Connect to MongoDB and initialize GridFS."""
        if not self.client:
            self.client = AsyncIOMotorClient(self.mongo_uri)
            self.db = self.client[self.database_name]
            self.fs = AsyncIOMotorGridFSBucket(self.db)
            logger.info(f"GridFSManager connected to {self.database_name}")
    
    async def upload_photo(
        self,
        file_path: str,
        case_id: str,
        intel_object_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Upload a photo to GridFS.
        
        Args:
            file_path: Path to photo file
            case_id: Associated case ID
            intel_object_id: Optional intel object ID
            metadata: Additional metadata
        
        Returns:
            GridFS file ID (string)
        """
        await self.connect()
        
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Read file
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        # Extract EXIF if image
        exif_data = {}
        detected_faces = 0
        suitable_for_3d = False
        
        try:
            from PIL import Image
            from PIL.ExifTags import TAGS
            
            img = Image.open(file_path)
            
            # Extract EXIF
            exif = img._getexif()
            if exif:
                exif_data = {
                    TAGS.get(tag, tag): value
                    for tag, value in exif.items()
                    if isinstance(value, (str, int, float))
                }
            
            # Basic quality check
            width, height = img.size
            suitable_for_3d = width >= 640 and height >= 640
            
        except Exception as e:
            logger.warning(f"Failed to extract EXIF: {e}")
        
        # Prepare metadata
        upload_metadata = {
            "filename": file_path.name,
            "case_id": case_id,
            "intel_object_id": intel_object_id,
            "uploaded_at": datetime.utcnow(),
            "content_type": mimetypes.guess_type(str(file_path))[0] or "application/octet-stream",
            "size_bytes": len(file_data),
            "exif_data": exif_data,
            "detected_faces": detected_faces,
            "suitable_for_3d": suitable_for_3d
        }
        
        if metadata:
            upload_metadata.update(metadata)
        
        # Upload to GridFS
        grid_out = await self.fs.upload_from_stream(
            file_path.name,
            file_data,
            metadata=upload_metadata
        )
        
        file_id = str(grid_out)
        logger.info(f"Photo uploaded: {file_path.name} -> {file_id}")
        
        return file_id
    
    async def upload_mesh(
        self,
        file_path: str,
        snapshot_id: str,
        mesh_format: str = "obj",
        poly_count: int = 0,
        vertex_count: int = 0
    ) -> str:
        """
        Upload 3D mesh file to GridFS.
        
        Args:
            file_path: Path to mesh file (.obj, .glb, .fbx)
            snapshot_id: Associated snapshot ID
            mesh_format: File format (obj, glb, fbx)
            poly_count: Number of polygons
            vertex_count: Number of vertices
        
        Returns:
            GridFS file ID
        """
        await self.connect()
        
        file_path = Path(file_path)
        
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        metadata = {
            "filename": file_path.name,
            "snapshot_id": snapshot_id,
            "mesh_format": mesh_format,
            "poly_count": poly_count,
            "vertex_count": vertex_count,
            "uploaded_at": datetime.utcnow(),
            "content_type": f"model/{mesh_format}",
            "size_bytes": len(file_data)
        }
        
        grid_out = await self.fs.upload_from_stream(
            file_path.name,
            file_data,
            metadata=metadata
        )
        
        file_id = str(grid_out)
        logger.info(f"Mesh uploaded: {file_path.name} -> {file_id} ({vertex_count} vertices)")
        
        return file_id
    
    async def upload_texture(
        self,
        file_path: str,
        snapshot_id: str,
        texture_type: str = "diffuse",
        resolution: str = "1024x1024"
    ) -> str:
        """
        Upload texture map to GridFS.
        
        Args:
            file_path: Path to texture file
            snapshot_id: Associated snapshot ID
            texture_type: Type (diffuse, normal, roughness, etc.)
            resolution: Texture resolution
        
        Returns:
            GridFS file ID
        """
        await self.connect()
        
        file_path = Path(file_path)
        
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        metadata = {
            "filename": file_path.name,
            "snapshot_id": snapshot_id,
            "texture_type": texture_type,
            "resolution": resolution,
            "uploaded_at": datetime.utcnow(),
            "content_type": mimetypes.guess_type(str(file_path))[0] or "image/png",
            "size_bytes": len(file_data)
        }
        
        grid_out = await self.fs.upload_from_stream(
            file_path.name,
            file_data,
            metadata=metadata
        )
        
        file_id = str(grid_out)
        logger.info(f"Texture uploaded: {texture_type} -> {file_id}")
        
        return file_id
    
    async def download_file(self, file_id: str, output_path: str) -> bool:
        """
        Download file from GridFS.
        
        Args:
            file_id: GridFS file ID
            output_path: Path to save file
        
        Returns:
            True if successful
        """
        await self.connect()
        
        try:
            grid_out = await self.fs.open_download_stream(ObjectId(file_id))
            file_data = await grid_out.read()
            
            with open(output_path, 'wb') as f:
                f.write(file_data)
            
            logger.info(f"File downloaded: {file_id} -> {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Download failed for {file_id}: {e}")
            return False
    
    async def get_file_metadata(self, file_id: str) -> Optional[Dict[str, Any]]:
        """
        Get file metadata from GridFS.
        
        Args:
            file_id: GridFS file ID
        
        Returns:
            Metadata dict or None
        """
        await self.connect()
        
        try:
            grid_out = await self.fs.open_download_stream(ObjectId(file_id))
            
            metadata = {
                "file_id": str(grid_out._id),
                "filename": grid_out.filename,
                "length": grid_out.length,
                "upload_date": grid_out.upload_date,
                "metadata": grid_out.metadata or {}
            }
            
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to get metadata for {file_id}: {e}")
            return None
    
    async def delete_file(self, file_id: str) -> bool:
        """
        Delete file from GridFS.
        
        Args:
            file_id: GridFS file ID
        
        Returns:
            True if successful
        """
        await self.connect()
        
        try:
            await self.fs.delete(ObjectId(file_id))
            logger.info(f"File deleted: {file_id}")
            return True
            
        except Exception as e:
            logger.error(f"Delete failed for {file_id}: {e}")
            return False
    
    async def list_files_by_snapshot(self, snapshot_id: str) -> List[Dict[str, Any]]:
        """
        List all files associated with a snapshot.
        
        Args:
            snapshot_id: Snapshot ID
        
        Returns:
            List of file metadata dicts
        """
        await self.connect()
        
        files = []
        
        async for grid_data in self.fs.find({"metadata.snapshot_id": snapshot_id}):
            files.append({
                "file_id": str(grid_data._id),
                "filename": grid_data.filename,
                "length": grid_data.length,
                "upload_date": grid_data.upload_date,
                "metadata": grid_data.metadata
            })
        
        return files
    
    async def get_file_url(self, file_id: str, base_url: str = "http://localhost:8000") -> str:
        """
        Generate URL for file access (requires HTTP server).
        
        Args:
            file_id: GridFS file ID
            base_url: Base URL of file server
        
        Returns:
            File URL
        """
        return f"{base_url}/gridfs/{file_id}"
    
    def close(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("GridFSManager connection closed")
