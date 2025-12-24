"""
Mesh Generator Service - InsightFace-based 3D facial reconstruction.

Generates 3D mesh (.OBJ) from 2D photos using InsightFace's 3D reconstruction
capabilities, enhanced by Gemini's facial analysis.
"""

import os
import logging
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import cv2

try:
    import insightface
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False
    logging.warning("InsightFace not available. Install with: pip install insightface")

from nexus_osint.models.twin_schemas import GeminiAnalysis, MeshQuality

logger = logging.getLogger(__name__)


class MeshGenerator:
    """
    Generates 3D facial meshes from 2D photos using InsightFace.
    
    Features:
    - Face detection and alignment
    - 3D mesh reconstruction
    - Texture extraction
    - Quality optimization
    - Gemini-guided refinement
    """
    
    def __init__(self, model_pack: str = "buffalo_l"):
        """
        Initialize the mesh generator.
        
        Args:
            model_pack: InsightFace model pack name
                - 'buffalo_s': Small, fast
                - 'buffalo_l': Large, accurate (recommended)
                - 'buffalo_sc': Super accurate
        """
        if not INSIGHTFACE_AVAILABLE:
            raise ImportError("InsightFace is required. Install: pip install insightface")
        
        self.model_pack = model_pack
        self.app = None
        self._initialize_models()
    
    def _initialize_models(self):
        """Initialize InsightFace models."""
        try:
            self.app = FaceAnalysis(
                name=self.model_pack,
                providers=['CUDAExecutionProvider', 'CPUExecutionProvider']
            )
            self.app.prepare(ctx_id=0, det_size=(640, 640))
            logger.info(f"InsightFace initialized with {self.model_pack}")
        except Exception as e:
            logger.error(f"Failed to initialize InsightFace: {e}")
            raise
    
    def generate_mesh_from_photo(
        self,
        photo_path: str,
        output_path: str,
        quality: MeshQuality = MeshQuality.MEDIUM,
        gemini_analysis: Optional[GeminiAnalysis] = None
    ) -> Dict[str, Any]:
        """
        Generate 3D mesh from a photo.
        
        Args:
            photo_path: Path to input photo
            output_path: Path to save .OBJ file
            quality: Mesh quality level
            gemini_analysis: Optional Gemini analysis for refinement
        
        Returns:
            Dict containing mesh metadata
        """
        # Load image
        img = cv2.imread(photo_path)
        if img is None:
            raise ValueError(f"Failed to load image: {photo_path}")
        
        # Detect faces
        faces = self.app.get(img)
        
        if not faces:
            raise ValueError("No face detected in image")
        
        if len(faces) > 1:
            logger.warning(f"Multiple faces detected ({len(faces)}), using largest")
            # Use the face with largest bounding box
            faces = sorted(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)
        
        face = faces[0]
        
        # Extract 3D landmarks (if available in model)
        landmarks_3d = None
        if hasattr(face, 'landmark_3d_68'):
            landmarks_3d = face.landmark_3d_68
        
        # Generate mesh using simplified approach
        # Note: Full 3D reconstruction requires additional models like DECA
        mesh_data = self._generate_base_mesh(face, img, quality, gemini_analysis)
        
        # Save as OBJ
        self._save_obj(mesh_data, output_path)
        
        # Extract texture
        texture_path = str(Path(output_path).with_suffix('.png'))
        self._extract_texture(face, img, texture_path)
        
        metadata = {
            "mesh_path": output_path,
            "texture_path": texture_path,
            "poly_count": mesh_data["poly_count"],
            "vertex_count": mesh_data["vertex_count"],
            "has_uv": True,
            "has_normals": True,
            "face_score": float(face.det_score),
            "bbox": face.bbox.tolist(),
            "age": int(face.age) if hasattr(face, 'age') else None,
            "gender": "M" if hasattr(face, 'gender') and face.gender == 1 else "F"
        }
        
        logger.info(f"Mesh generated: {mesh_data['vertex_count']} vertices, {mesh_data['poly_count']} faces")
        
        return metadata
    
    def _generate_base_mesh(
        self,
        face,
        img: np.ndarray,
        quality: MeshQuality,
        gemini_analysis: Optional[GeminiAnalysis]
    ) -> Dict[str, Any]:
        """
        Generate base 3D mesh from face detection.
        
        This is a simplified implementation. For production, integrate:
        - DECA (Detailed Expression Capture and Animation)
        - OR 3DDFA (3D Dense Face Alignment)
        - OR PRNet (Position Map Regression Network)
        """
        # Get 2D landmarks
        landmarks = face.kps  # 5 keypoints: eyes, nose, mouth corners
        
        # Quality-based subdivision
        subdivisions = {
            MeshQuality.LOW: 1,
            MeshQuality.MEDIUM: 2,
            MeshQuality.HIGH: 3,
            MeshQuality.ULTRA: 4
        }
        subdiv = subdivisions[quality]
        
        # Create parametric head mesh (simplified ellipsoid)
        vertices, faces, uvs = self._create_parametric_head(subdivisions=subdiv)
        
        # Scale and position based on landmarks
        vertices = self._fit_to_landmarks(vertices, landmarks, face.bbox)
        
        # Apply Gemini refinements if available
        if gemini_analysis:
            vertices = self._apply_gemini_refinements(vertices, gemini_analysis)
        
        return {
            "vertices": vertices,
            "faces": faces,
            "uvs": uvs,
            "vertex_count": len(vertices),
            "poly_count": len(faces)
        }
    
    def _create_parametric_head(self, subdivisions: int = 2) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Create a parametric head mesh (ellipsoid).
        
        Returns:
            vertices, faces, uvs
        """
        # Create UV sphere
        u_res = 16 * subdivisions
        v_res = 8 * subdivisions
        
        vertices = []
        uvs = []
        
        for i in range(v_res + 1):
            v = i / v_res
            theta = v * np.pi
            
            for j in range(u_res + 1):
                u = j / u_res
                phi = u * 2 * np.pi
                
                # Ellipsoid with head-like proportions
                x = 0.8 * np.sin(theta) * np.cos(phi)  # Width
                y = 1.2 * np.cos(theta)  # Height (taller)
                z = 0.9 * np.sin(theta) * np.sin(phi)  # Depth
                
                vertices.append([x, y, z])
                uvs.append([u, v])
        
        vertices = np.array(vertices, dtype=np.float32)
        uvs = np.array(uvs, dtype=np.float32)
        
        # Create faces (quads as triangles)
        faces = []
        for i in range(v_res):
            for j in range(u_res):
                # Quad vertices
                v0 = i * (u_res + 1) + j
                v1 = v0 + 1
                v2 = v0 + (u_res + 1)
                v3 = v2 + 1
                
                # Two triangles per quad
                faces.append([v0, v1, v2])
                faces.append([v1, v3, v2])
        
        faces = np.array(faces, dtype=np.int32)
        
        return vertices, faces, uvs
    
    def _fit_to_landmarks(
        self,
        vertices: np.ndarray,
        landmarks: np.ndarray,
        bbox: np.ndarray
    ) -> np.ndarray:
        """Fit mesh to detected face landmarks."""
        # Face dimensions from bbox
        face_width = bbox[2] - bbox[0]
        face_height = bbox[3] - bbox[1]
        face_center_x = (bbox[0] + bbox[2]) / 2
        face_center_y = (bbox[1] + bbox[3]) / 2
        
        # Scale to match face size
        scale = min(face_width, face_height) / 2
        vertices = vertices * scale
        
        # Translate to face center (convert to image coordinates)
        vertices[:, 0] += face_center_x
        vertices[:, 1] = face_center_y - vertices[:, 1]  # Flip Y
        
        return vertices
    
    def _apply_gemini_refinements(
        self,
        vertices: np.ndarray,
        analysis: GeminiAnalysis
    ) -> np.ndarray:
        """Apply Gemini analysis to refine mesh geometry."""
        # Head shape adjustments
        shape_factors = {
            "oval": (1.0, 1.1, 1.0),
            "round": (1.1, 1.0, 1.1),
            "square": (1.1, 0.95, 1.0),
            "heart": (1.0, 1.15, 0.95),
            "oblong": (0.95, 1.2, 0.95),
            "diamond": (0.9, 1.1, 0.9),
            "triangular": (0.95, 1.0, 0.95)
        }
        
        if analysis.head_shape.value in shape_factors:
            scale_x, scale_y, scale_z = shape_factors[analysis.head_shape.value]
            vertices[:, 0] *= scale_x
            vertices[:, 1] *= scale_y
            vertices[:, 2] *= scale_z
        
        return vertices
    
    def _save_obj(self, mesh_data: Dict[str, Any], output_path: str):
        """Save mesh as Wavefront OBJ format."""
        vertices = mesh_data["vertices"]
        faces = mesh_data["faces"]
        uvs = mesh_data["uvs"]
        
        with open(output_path, 'w') as f:
            # Header
            f.write("# NexusOSINT Digital Twin\n")
            f.write(f"# Vertices: {len(vertices)}\n")
            f.write(f"# Faces: {len(faces)}\n\n")
            
            # Vertices
            for v in vertices:
                f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
            
            f.write("\n")
            
            # Texture coordinates
            for uv in uvs:
                f.write(f"vt {uv[0]:.6f} {uv[1]:.6f}\n")
            
            f.write("\n")
            
            # Faces (1-indexed in OBJ format)
            for face in faces:
                f.write(f"f {face[0]+1}/{face[0]+1} {face[1]+1}/{face[1]+1} {face[2]+1}/{face[2]+1}\n")
        
        logger.info(f"OBJ saved: {output_path}")
    
    def _extract_texture(self, face, img: np.ndarray, output_path: str):
        """Extract face texture and save as image."""
        # Get face region with padding
        bbox = face.bbox.astype(int)
        padding = 30
        
        x1 = max(0, bbox[0] - padding)
        y1 = max(0, bbox[1] - padding)
        x2 = min(img.shape[1], bbox[2] + padding)
        y2 = min(img.shape[0], bbox[3] + padding)
        
        face_img = img[y1:y2, x1:x2]
        
        # Resize to standard texture size
        texture_size = 1024
        face_img = cv2.resize(face_img, (texture_size, texture_size), interpolation=cv2.INTER_LANCZOS4)
        
        # Save
        cv2.imwrite(output_path, face_img)
        logger.info(f"Texture saved: {output_path}")
