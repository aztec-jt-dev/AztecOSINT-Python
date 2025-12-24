"""
Gemini Vision Triage Service - AI-powered image similarity comparison.

Uses Gemini 1.5 Pro Vision to compare source images with search results
and calculate confidence scores for match validation.
"""

import os
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
import json

import google.generativeai as genai
from PIL import Image
from nexus_osint.services.config import ConfigService

logger = logging.getLogger(__name__)


class GeminiVisionTriage:
    """
    Gemini-powered image comparison and filtering service.
    
    Features:
    - Image-to-image similarity scoring
    - Batch comparison for efficiency
    - Structured confidence results
    - Match reasoning extraction
    """
    
    def __init__(self, gemini_api_key: Optional[str] = None):
        """
        Initialize Gemini Vision Triage.
        
        Args:
            gemini_api_key: Gemini API key (optional override)
        """
        self.config_service = ConfigService()
        self.ai_config = self.config_service.get("ai_config") or {}
        
        # Determine API Key
        self.gemini_api_key = (
            gemini_api_key 
            or self.ai_config.get("api_key")
            or os.environ.get("GEMINI_API_KEY")
            or self.config_service.get("api_keys").get("gemini")
        )
        
        if not self.gemini_api_key:
            raise ValueError("Gemini API key required")
        
        # Configure GenAI
        genai.configure(api_key=self.gemini_api_key)
        
        # Determine Model
        model_name = self.ai_config.get("vision_model", "gemini-1.5-pro-latest")
        self.model = genai.GenerativeModel(model_name)
        
        logger.info(f"GeminiVisionTriage initialized with model: {model_name}")
    
    def compare_images(
        self,
        source_image_path: str,
        candidate_image_path: str
    ) -> Dict[str, Any]:
        """
        Compare two images and return similarity score.
        
        Args:
            source_image_path: Path to source/reference image
            candidate_image_path: Path to candidate match image
        
        Returns:
            Dict with confidence score and reasoning
        """
        # Load images
        source_img = Image.open(source_image_path)
        candidate_img = Image.open(candidate_image_path)
        
        # Resize if too large
        for img in [source_img, candidate_img]:
            if max(img.size) > 2048:
                img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        
        # Build comparison prompt
        prompt = self._build_comparison_prompt()
        
        # Analyze with Gemini
        try:
            response = self.model.generate_content(
                [prompt, source_img, candidate_img],
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=1024,
                )
            )
            
            # Parse response
            result = self._parse_comparison_response(response.text)
            
            logger.info(f"Image comparison: confidence={result['confidence']:.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Image comparison failed: {e}")
            return {
                "is_match": False,
                "confidence": 0.0,
                "reasoning": f"Comparison failed: {str(e)}"
            }
    
    def compare_batch(
        self,
        source_image_path: str,
        candidate_paths: List[str],
        threshold: float = 0.85
    ) -> List[Dict[str, Any]]:
        """
        Compare source against multiple candidates.
        
        Args:
            source_image_path: Source image
            candidate_paths: List of candidate image paths
            threshold: Minimum confidence for match
        
        Returns:
            List of matches above threshold
        """
        matches = []
        
        for candidate_path in candidate_paths:
            result = self.compare_images(source_image_path, candidate_path)
            
            if result["confidence"] >= threshold:
                result["candidate_path"] = candidate_path
                matches.append(result)
        
        logger.info(f"Batch comparison: {len(matches)}/{len(candidate_paths)} matches above {threshold}")
        
        return matches
    
    def _build_comparison_prompt(self) -> str:
        """Build Gemini prompt for image comparison."""
        return """# Image Similarity Analysis

You are analyzing two images to determine if they depict the same person.

**Your task**: Compare these two images and output a JSON object:

```json
{
  "is_match": true|false,
  "confidence": 0.0-1.0,
  "reasoning": "Detailed explanation of your assessment",
  "facial_features": {
    "eyes": "similar|different",
    "nose": "similar|different",
    "mouth": "similar|different",
    "face_shape": "similar|different",
    "skin_tone": "similar|different"
  },
  "distinguishing_marks": ["mark1", "mark2"],
  "discrepancies": ["discrepancy1", "discrepancy2"]
}
```

**Analysis Guidelines**:

1. **Facial Features**: Compare key biometric features
2. **Distinguishing Marks**: Note scars, tattoos, birthmarks
3. **Lighting/Angle**: Account for differences in photo conditions
4. **Age Difference**: Consider if photos might be from different times
5. **Confidence Scoring**:
   - 0.90-1.00: High certainty same person
   - 0.75-0.89: Likely same person
   - 0.60-0.74: Possible match
   - 0.00-0.59: Different person

**Critical**: Return ONLY the JSON object, no additional text.
"""
    
    def _parse_comparison_response(self, response_text: str) -> Dict[str, Any]:
        """Parse Gemini's comparison response."""
        # Clean JSON
        cleaned = response_text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
        
        try:
            result = json.loads(cleaned)
            return result
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response: {e}")
            logger.debug(f"Response: {response_text}")
            
            # Return default
            return {
                "is_match": False,
                "confidence": 0.0,
                "reasoning": "Failed to parse response"
            }
