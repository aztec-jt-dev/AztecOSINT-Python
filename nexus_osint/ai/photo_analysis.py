"""
Enhanced Photo Analysis Service - Comprehensive Gemini-powered photo intelligence.

Features:
- Detailed photo description
- Gender prediction
- Age estimation
- Birth year calculation
- Face matching/comparison
- Quality assessment
"""

import os
import logging
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
from datetime import datetime
import json

import google.generativeai as genai
from PIL import Image
import numpy as np

try:
    import insightface
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False

logger = logging.getLogger(__name__)


class PhotoAnalysisResult:
    """Structured result from photo analysis."""
    
    def __init__(self, data: Dict[str, Any]):
        self.description = data.get("description", "")
        self.gender = data.get("gender", "unknown")
        self.gender_confidence = data.get("gender_confidence", 0.0)
        self.age_estimate = data.get("age_estimate", 0)
        self.age_range = data.get("age_range", [0, 0])
        self.birth_year_estimate = data.get("birth_year_estimate", 0)
        self.photo_year = data.get("photo_year", datetime.now().year)
        self.quality_score = data.get("quality_score", 0.0)
        self.suitable_for_3d = data.get("suitable_for_3d", False)
        self.detected_faces = data.get("detected_faces", 0)
        self.face_embedding = data.get("face_embedding")
        self.additional_details = data.get("additional_details", {})


class PhotoAnalysisService:
    """
    Comprehensive photo analysis using Gemini and InsightFace.
    
    Provides:
    - Visual description
    - Demographics (gender, age)
    - Birth year estimation
    - Face embeddings for matching
    - Quality assessment
    """
    
    def __init__(self, gemini_api_key: Optional[str] = None):
        """
        Initialize the photo analysis service.
        
        Args:
            gemini_api_key: Gemini API key (defaults to env var)
        """
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY")
        
        if not self.gemini_api_key:
            raise ValueError("Gemini API key required")
        
        genai.configure(api_key=self.gemini_api_key)
        self.model = genai.GenerativeModel('gemini-1.5-pro-latest')
        
        # Initialize InsightFace for face detection and embeddings
        self.face_app = None
        if INSIGHTFACE_AVAILABLE:
            try:
                self.face_app = FaceAnalysis(
                    name='buffalo_l',
                    providers=['CUDAExecutionProvider', 'CPUExecutionProvider']
                )
                self.face_app.prepare(ctx_id=0, det_size=(640, 640))
                logger.info("InsightFace initialized for face detection")
            except Exception as e:
                logger.warning(f"InsightFace initialization failed: {e}")
        
        logger.info("PhotoAnalysisService initialized")
    
    def analyze_photo(
        self,
        photo_path: str,
        photo_date: Optional[datetime] = None
    ) -> PhotoAnalysisResult:
        """
        Perform comprehensive analysis of a photo.
        
        Args:
            photo_path: Path to photo file
            photo_date: Optional date when photo was taken (from EXIF)
        
        Returns:
            PhotoAnalysisResult with all analysis data
        """
        photo_path = Path(photo_path)
        
        if not photo_path.exists():
            raise FileNotFoundError(f"Photo not found: {photo_path}")
        
        logger.info(f"Analyzing photo: {photo_path.name}")
        
        # Load image
        img = Image.open(photo_path)
        
        # Resize if too large
        if max(img.size) > 2048:
            img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        
        # Get photo year from EXIF or parameter
        photo_year = self._extract_photo_year(photo_path, photo_date)
        
        # Run Gemini analysis
        gemini_result = self._analyze_with_gemini(img, photo_year)
        
        # Run face detection
        face_data = self._detect_faces(photo_path)
        
        # Combine results
        result_data = {
            **gemini_result,
            **face_data,
            "photo_year": photo_year
        }
        
        # Calculate birth year
        if gemini_result.get("age_estimate", 0) > 0:
            result_data["birth_year_estimate"] = photo_year - gemini_result["age_estimate"]
        
        return PhotoAnalysisResult(result_data)
    
    def _extract_photo_year(
        self,
        photo_path: Path,
        photo_date: Optional[datetime]
    ) -> int:
        """Extract year from photo EXIF or date parameter."""
        if photo_date:
            return photo_date.year
        
        # Try EXIF
        try:
            from PIL.ExifTags import TAGS
            img = Image.open(photo_path)
            exif = img._getexif()
            
            if exif:
                for tag, value in exif.items():
                    tag_name = TAGS.get(tag, tag)
                    if tag_name == "DateTime":
                        # Format: "YYYY:MM:DD HH:MM:SS"
                        year = int(str(value).split(':')[0])
                        return year
        except Exception as e:
            logger.debug(f"EXIF extraction failed: {e}")
        
        # Default to current year
        return datetime.now().year
    
    def _analyze_with_gemini(self, img: Image.Image, photo_year: int) -> Dict[str, Any]:
        """Perform Gemini-based visual analysis."""
        
        prompt = f"""# Comprehensive Photo Analysis

Analyze this photograph and provide a detailed assessment in JSON format.

**Photo context**: Taken in approximately {photo_year}

Output a valid JSON object with the following structure:

```json
{{
  "description": "Detailed visual description of the person (appearance, clothing, setting, etc.)",
  "gender": "male|female|non-binary|unknown",
  "gender_confidence": 0.0-1.0,
  "age_estimate": 25,
  "age_range": [20, 30],
  "quality_score": 0.0-1.0,
  "suitable_for_3d": true|false,
  "additional_details": {{
    "ethnicity": "apparent ethnicity (if visible)",
    "hair_color": "hair color description",
    "eye_color": "eye color (if visible)",
    "facial_hair": "description if present",
    "distinctive_features": ["feature 1", "feature 2"],
    "clothing_style": "description of clothing",
    "background": "description of setting/background",
    "lighting_quality": "good|fair|poor",
    "photo_quality": "high|medium|low"
  }}
}}
```

**Instructions**:

1. **description**: Provide a detailed forensic-style description (2-3 sentences)
2. **gender**: Best estimate based on visual cues
3. **gender_confidence**: How confident (0.0 = not at all, 1.0 = very confident)
4. **age_estimate**: Single best estimate in years
5. **age_range**: Plausible age range [min, max]
6. **quality_score**: Overall photo quality (0.0 = poor, 1.0 = excellent)
7. **suitable_for_3d**: Whether photo is good enough for 3D reconstruction (frontal, well-lit, high-res)
8. **additional_details**: All other relevant observations

**Critical**: Return ONLY the JSON object, no additional text.
"""
        
        try:
            response = self.model.generate_content(
                [prompt, img],
                generation_config=genai.types.GenerationConfig(
                    temperature=0.2,
                    max_output_tokens=2048,
                )
            )
            
            # Parse JSON
            cleaned = response.text.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            
            result = json.loads(cleaned)
            
            logger.info(f"Gemini analysis: {result.get('gender')} aged {result.get('age_estimate')}")
            
            return result
            
        except Exception as e:
            logger.error(f"Gemini analysis failed: {e}")
            # Return default values
            return {
                "description": "Analysis failed",
                "gender": "unknown",
                "gender_confidence": 0.0,
                "age_estimate": 0,
                "age_range": [0, 0],
                "quality_score": 0.0,
                "suitable_for_3d": False,
                "additional_details": {}
            }
    
    def _detect_faces(self, photo_path: str) -> Dict[str, Any]:
        """Detect faces and extract embeddings using InsightFace."""
        
        if not self.face_app:
            return {
                "detected_faces": 0,
                "face_embedding": None
            }
        
        import cv2
        
        img = cv2.imread(str(photo_path))
        if img is None:
            return {"detected_faces": 0, "face_embedding": None}
        
        faces = self.face_app.get(img)
        
        if not faces:
            return {"detected_faces": 0, "face_embedding": None}
        
        # Use the largest face
        face = sorted(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
        
        # Extract embedding (512-dimensional vector)
        embedding = face.embedding.tolist() if hasattr(face, 'embedding') else None
        
        return {
            "detected_faces": len(faces),
            "face_embedding": embedding
        }
    
    def compare_faces(
        self,
        photo1_path: str,
        photo2_path: str,
        threshold: float = 0.6
    ) -> Dict[str, Any]:
        """
        Compare two photos for face matching.
        
        Args:
            photo1_path: First photo
            photo2_path: Second photo
            threshold: Similarity threshold (0.0-1.0, higher = more similar)
        
        Returns:
            Dict with match result and similarity score
        """
        if not self.face_app:
            raise RuntimeError("InsightFace not available for face matching")
        
        import cv2
        
        # Load images
        img1 = cv2.imread(str(photo1_path))
        img2 = cv2.imread(str(photo2_path))
        
        if img1 is None or img2 is None:
            raise ValueError("Failed to load one or both images")
        
        # Detect faces
        faces1 = self.face_app.get(img1)
        faces2 = self.face_app.get(img2)
        
        if not faces1 or not faces2:
            return {
                "match": False,
                "similarity": 0.0,
                "message": "No face detected in one or both images"
            }
        
        # Get largest face from each
        face1 = sorted(faces1, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
        face2 = sorted(faces2, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
        
        # Calculate similarity (cosine similarity)
        emb1 = face1.embedding
        emb2 = face2.embedding
        
        similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
        
        # Convert to 0-1 range (cosine similarity is -1 to 1)
        similarity = (similarity + 1) / 2
        
        match = similarity >= threshold
        
        logger.info(f"Face comparison: similarity={similarity:.3f}, match={match}")
        
        return {
            "match": match,
            "similarity": float(similarity),
            "threshold": threshold,
            "confidence": "high" if similarity > 0.8 else "medium" if similarity > 0.6 else "low",
            "message": f"{'Match' if match else 'No match'} (similarity: {similarity:.2%})"
        }
    
    def compare_with_embedding(
        self,
        photo_path: str,
        target_embedding: list,
        threshold: float = 0.6
    ) -> Dict[str, Any]:
        """
        Compare a photo against a stored face embedding.
        
        Args:
            photo_path: Photo to analyze
            target_embedding: 512-dim embedding vector to compare against
            threshold: Match threshold
        
        Returns:
            Match result dict
        """
        if not self.face_app:
            raise RuntimeError("InsightFace not available")
        
        import cv2
        
        img = cv2.imread(str(photo_path))
        if img is None:
            raise ValueError("Failed to load image")
        
        faces = self.face_app.get(img)
        if not faces:
            return {
                "match": False,
                "similarity": 0.0,
                "message": "No face detected in photo"
            }
        
        face = sorted(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
        
        emb1 = face.embedding
        emb2 = np.array(target_embedding)
        
        similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
        similarity = (similarity + 1) / 2
        
        match = similarity >= threshold
        
        return {
            "match": match,
            "similarity": float(similarity),
            "threshold": threshold,
            "confidence": "high" if similarity > 0.8 else "medium" if similarity > 0.6 else "low"
        }
