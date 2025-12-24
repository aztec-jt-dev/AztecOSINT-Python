"""
Identity Engine - Gemini 3 Visual Reasoning for 3D Reconstruction.

This service uses Google's Gemini 3 API to analyze target photos and extract
3D facial structure information for digital twin creation.
"""

import os
import logging
import base64
from io import BytesIO
from typing import List, Optional, Dict, Any
from pathlib import Path

import google.generativeai as genai
from PIL import Image

from nexus_osint.models.twin_schemas import (
    GeminiAnalysis,
    FacialLandmark,
    IdentifyingMark,
    HeadShapeType
)

logger = logging.getLogger(__name__)


class IdentityEngine:
    """
    AI-powered 3D facial structure analysis using Gemini 3.
    
    Analyzes multiple photos of a target to extract:
    - Head shape classification
    - Skin tone (hex color)
    - 3D facial landmarks
    - Identifying marks (scars, tattoos, etc.)
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Identity Engine.
        
        Args:
            api_key: Gemini API key (defaults to GEMINI_API_KEY env var)
        """
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        
        if not self.api_key:
            raise ValueError("Gemini API key not provided")
        
        genai.configure(api_key=self.api_key)
        
        # Use Gemini 1.5 Pro with vision capabilities
        # Note: "gemini-3-pro-vision" doesn't exist yet, using latest available
        self.model = genai.GenerativeModel('gemini-1.5-pro-latest')
        
        logger.info("IdentityEngine initialized with Gemini 1.5 Pro")
    
    def analyze_facial_structure(
        self,
        photo_paths: List[str],
        target_name: str = "Unknown"
    ) -> GeminiAnalysis:
        """
        Analyze target photos to extract 3D facial structure information.
        
        Args:
            photo_paths: List of file paths to target photos
            target_name: Name of the target for context
        
        Returns:
            GeminiAnalysis object with structured 3D facial data
        """
        if not photo_paths:
            raise ValueError("At least one photo required for analysis")
        
        # Load and prepare images
        images = []
        valid_paths = []
        
        for path in photo_paths:
            try:
                img = Image.open(path)
                # Resize if too large (API limits)
                if max(img.size) > 2048:
                    img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
                images.append(img)
                valid_paths.append(path)
                logger.info(f"Loaded image: {path}")
            except Exception as e:
                logger.warning(f"Failed to load image {path}: {e}")
        
        if not images:
            raise ValueError("No valid images could be loaded")
        
        # Construct the analysis prompt
        prompt = self._build_analysis_prompt(target_name, len(images))
        
        # Prepare content for Gemini
        content = [prompt] + images
        
        try:
            logger.info(f"Sending {len(images)} images to Gemini for analysis...")
            response = self.model.generate_content(
                content,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.2,  # Low temperature for consistent output
                    top_p=0.8,
                    top_k=40,
                    max_output_tokens=4096,
                )
            )
            
            # Parse the response
            analysis = self._parse_gemini_response(response.text, valid_paths)
            
            logger.info(f"Analysis complete: {analysis.head_shape}, confidence: {analysis.confidence_score:.2f}")
            return analysis
            
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise
    
    def _build_analysis_prompt(self, target_name: str, num_images: int) -> str:
        """Build the detailed analysis prompt for Gemini."""
        
        prompt = f"""# 3D Facial Structure Analysis

You are a forensic facial reconstruction expert analyzing {num_images} photo(s) of "{target_name}".

**Your task:** Based on these images, reason about the 3D facial structure and output a **valid JSON object** with the following structure:

```json
{{
  "head_shape": "<one of: oval, round, square, heart, oblong, diamond, triangular>",
  "skin_tone_hex": "#RRGGBB",
  "facial_landmarks": [
    {{
      "name": "left_eye_center",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.95
    }},
    {{
      "name": "right_eye_center",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.95
    }},
    {{
      "name": "nose_tip",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.90
    }},
    {{
      "name": "mouth_center",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.92
    }},
    {{
      "name": "left_ear",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.80
    }},
    {{
      "name": "right_ear",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.80
    }},
    {{
      "name": "chin",
      "x": 0.0,
      "y": 0.0,
      "z": 0.0,
      "confidence": 0.88
    }}
  ],
  "identifying_marks": [
    {{
      "type": "scar",
      "description": "Small scar on left cheekbone",
      "x": 0.3,
      "y": 0.4,
      "z": 0.05,
      "confidence": 0.75
    }}
  ],
  "confidence_score": 0.85
}}
```

**Instructions:**

1. **head_shape**: Classify the overall head shape based on facial proportions
2. **skin_tone_hex**: Estimate average skin tone as a hex color code
3. **facial_landmarks**: Provide estimated 3D coordinates (x, y, z) for key facial features
   - Use normalized coordinates where (0, 0, 0) is the face center
   - X-axis: left (-) to right (+)
   - Y-axis: bottom (-) to top (+)
   - Z-axis: back (-) to front (+)
   - Include confidence score (0-1) for each landmark
4. **identifying_marks**: List any visible scars, tattoos, birthmarks, piercings
   - Use texture coordinates (x, y in 0-1 range)
   - Estimate 3D depth (z) if visible
5. **confidence_score**: Overall confidence in your analysis (0-1)

**Critical:** Return ONLY the JSON object, no additional text or markdown formatting.
"""
        return prompt
    
    def _parse_gemini_response(self, response_text: str, photo_paths: List[str]) -> GeminiAnalysis:
        """
        Parse Gemini's JSON response into a GeminiAnalysis object.
        
        Args:
            response_text: Raw text response from Gemini
            photo_paths: List of photo paths used in analysis
        
        Returns:
            Structured GeminiAnalysis object
        """
        import json
        
        # Extract JSON from response (handle markdown code blocks)
        cleaned = response_text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
        
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            logger.debug(f"Response text: {response_text}")
            raise ValueError(f"Invalid JSON response from Gemini: {e}")
        
        # Parse into Pydantic models
        landmarks = [
            FacialLandmark(**lm) for lm in data.get("facial_landmarks", [])
        ]
        
        marks = [
            IdentifyingMark(**mark) for mark in data.get("identifying_marks", [])
        ]
        
        head_shape = HeadShapeType(data.get("head_shape", "oval"))
        
        analysis = GeminiAnalysis(
            head_shape=head_shape,
            skin_tone_hex=data.get("skin_tone_hex", "#D4A574"),
            facial_landmarks=landmarks,
            identifying_marks=marks,
            confidence_score=data.get("confidence_score", 0.0),
            input_photo_ids=[Path(p).name for p in photo_paths]
        )
        
        return analysis
    
    def generate_age_progression(
        self,
        base_photo_path: str,
        years_forward: int,
        current_age: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate age-progressed texture using Gemini 3.
        
        Args:
            base_photo_path: Path to current photo
            years_forward: Years to progress (+5, +10, etc.)
            current_age: Current age of target
        
        Returns:
            Dict containing texture data and metadata
        """
        img = Image.open(base_photo_path)
        
        # Resize for API
        if max(img.size) > 2048:
            img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        
        age_str = f"age {current_age + years_forward}" if current_age else f"{years_forward} years older"
        
        prompt = f"""# Forensic Age Progression

You are a forensic age progression specialist. Analyze this photo and describe how this person would look {age_str}.

**Focus on**:
1. Skin changes (wrinkles, texture, tone)
2. Hairline changes
3. Facial structure changes (cheeks, jowls)
4. Eye area changes

Provide a detailed description in JSON format:

```json
{{
  "predicted_age": {current_age + years_forward if current_age else years_forward},
  "skin_changes": ["deeper nasolabial folds", "crow's feet around eyes"],
  "hair_changes": ["slight graying at temples", "receding hairline"],
  "structural_changes": ["fuller cheeks", "more defined jaw"],
  "confidence": 0.75,
  "notes": "Based on typical aging patterns for this demographic"
}}
```

Return ONLY the JSON object.
"""
        
        try:
            response = self.model.generate_content(
                [prompt, img],
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=2048,
                )
            )
            
            # Parse response
            cleaned = response.text.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            
            import json
            result = json.loads(cleaned.strip())
            result["years_delta"] = years_forward
            
            logger.info(f"Age progression generated: +{years_forward} years, confidence: {result.get('confidence', 0):.2f}")
            return result
            
        except Exception as e:
            logger.error(f"Age progression error: {e}")
            raise
