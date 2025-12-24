"""
Video Analysis Service - Gemini 1.5 Pro powered video intelligence extraction.

Analyzes entire videos for:
- Detailed visual description across frames
- Demographics (gender, age estimates)
- Behavioral patterns
- Environmental context
- Quality assessment
"""

import os
import logging
from typing import Optional, Dict, Any
from pathlib import Path
import json

import google.generativeai as genai
from PIL import Image

logger = logging.getLogger(__name__)


class VideoAnalysisResult:
    """Structured result from video analysis."""
    
    def __init__(self, data: Dict[str, Any]):
        self.description = data.get("description", "")
        self.gender = data.get("gender", "unknown")
        self.gender_confidence = data.get("gender_confidence", 0.0)
        self.age_estimate = data.get("age_estimate", 0)
        self.age_range = data.get("age_range", [0, 0])
        self.quality_score = data.get("quality_score", 0.0)
        self.duration_seconds = data.get("duration_seconds", 0)
        self.frame_count = data.get("frame_count", 0)
        self.behavioral_notes = data.get("behavioral_notes", [])
        self.environment = data.get("environment", "")
        self.lighting_conditions = data.get("lighting_conditions", "")
        self.suitable_for_3d = data.get("suitable_for_3d", False)
        self.best_frame_timestamp = data.get("best_frame_timestamp", 0.0)


class VideoAnalysisService:
    """
    Comprehensive video analysis using Gemini 1.5 Pro.
    
    Leverages Gemini's native video understanding capabilities to analyze
    entire videos (up to 500MB) for identity intelligence.
    """
    
    def __init__(self, gemini_api_key: Optional[str] = None):
        """
        Initialize video analysis service.
        
        Args:
            gemini_api_key: Gemini API key
        """
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY")
        
        if not self.gemini_api_key:
            raise ValueError("Gemini API key required")
        
        genai.configure(api_key=self.gemini_api_key)
        
        # Use Gemini 1.5 Pro for video analysis
        self.model = genai.GenerativeModel('gemini-1.5-pro-latest')
        
        logger.info("VideoAnalysisService initialized with Gemini 1.5 Pro")
    
    def analyze_video(
        self,
        video_path: str,
        target_name: str = "Unknown"
    ) -> VideoAnalysisResult:
        """
        Perform comprehensive video analysis.
        
        Args:
            video_path: Path to video file
            target_name: Name of target for context
        
        Returns:
            VideoAnalysisResult with extracted intelligence
        """
        video_path = Path(video_path)
        
        if not video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")
        
        # Check file size
        size_mb = video_path.stat().st_size / (1024 * 1024)
        if size_mb > 500:
            raise ValueError(f"Video exceeds 500MB limit (current: {size_mb:.1f}MB)")
        
        logger.info(f"Analyzing video: {video_path.name} ({size_mb:.1f}MB)")
        
        # Get video metadata
        metadata = self._extract_video_metadata(video_path)
        
        # Upload video to Gemini
        logger.info("Uploading video to Gemini...")
        video_file = genai.upload_file(str(video_path))
        
        # Wait for processing
        import time
        while video_file.state.name == "PROCESSING":
            time.sleep(2)
            video_file = genai.get_file(video_file.name)
        
        if video_file.state.name == "FAILED":
            raise RuntimeError("Video processing failed")
        
        # Generate analysis prompt
        prompt = self._build_video_analysis_prompt(target_name, metadata)
        
        # Analyze with Gemini
        logger.info("Analyzing video with Gemini 1.5 Pro...")
        response = self.model.generate_content(
            [prompt, video_file],
            generation_config=genai.types.GenerationConfig(
                temperature=0.2,
                max_output_tokens=4096,
            )
        )
        
        # Parse response
        result_data = self._parse_video_response(response.text, metadata)
        
        # Cleanup uploaded file
        genai.delete_file(video_file.name)
        
        logger.info(f"Video analysis complete: {result_data.get('gender')} aged {result_data.get('age_estimate')}")
        
        return VideoAnalysisResult(result_data)
    
    def _extract_video_metadata(self, video_path: Path) -> Dict[str, Any]:
        """Extract basic video metadata."""
        try:
            import cv2
            
            cap = cv2.VideoCapture(str(video_path))
            
            metadata = {
                "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                "fps": cap.get(cv2.CAP_PROP_FPS),
                "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                "duration_seconds": 0
            }
            
            if metadata["fps"] > 0:
                metadata["duration_seconds"] = metadata["frame_count"] / metadata["fps"]
            
            cap.release()
            
            return metadata
            
        except Exception as e:
            logger.warning(f"Failed to extract video metadata: {e}")
            return {
                "frame_count": 0,
                "fps": 0,
                "width": 0,
                "height": 0,
                "duration_seconds": 0
            }
    
    def _build_video_analysis_prompt(self, target_name: str, metadata: Dict[str, Any]) -> str:
        """Build comprehensive video analysis prompt."""
        
        duration = metadata.get("duration_seconds", 0)
        frames = metadata.get("frame_count", 0)
        
        prompt = f"""# Comprehensive Video Intelligence Analysis

Analyze this video of "{target_name}" (Duration: {duration:.1f}s, Frames: {frames}).

**Your task**: Extract detailed identity intelligence from the entire video and output a **valid JSON object**:

```json
{{
  "description": "Detailed description of the person across the video (appearance, movements, behaviors)",
  "gender": "male|female|non-binary|unknown",
  "gender_confidence": 0.0-1.0,
  "age_estimate": 25,
  "age_range": [20, 30],
  "quality_score": 0.0-1.0,
  "behavioral_notes": [
    "Confident body language",
    "Right-handed",
    "Wears glasses"
  ],
  "environment": "Indoor office setting, professional backdrop",
  "lighting_conditions": "good|fair|poor",
  "suitable_for_3d": true|false,
  "best_frame_timestamp": 5.2,
  "additional_observations": {{
    "ethnicity": "apparent ethnicity",
    "hair_color": "description",
    "clothing_style": "description",
    "speech_patterns": "if audio available",
    "emotional_state": "calm, nervous, confident, etc.",
    "distinctive_features": ["feature 1", "feature 2"]
  }}
}}
```

**Analysis Guidelines**:

1. **description**: Synthesize observations across ALL frames, not just a single moment
2. **gender/age**: Make best estimate based on visual cues across video
3. **behavioral_notes**: List observable behaviors, mannerisms, physical traits
4. **environment**: Describe the setting, background, context
5. **suitable_for_3d**: True if video has clear frontal face views with good lighting
6. **best_frame_timestamp**: Timestamp (in seconds) of the best frame for facial reconstruction
7. **quality_score**: Overall video quality considering lighting, resolution, stability

**Critical**: Return ONLY the JSON object, no additional text.
"""
        return prompt
    
    def _parse_video_response(self, response_text: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Gemini's video analysis response."""
        
        # Clean JSON from response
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
            
            # Add metadata
            result["duration_seconds"] = metadata.get("duration_seconds", 0)
            result["frame_count"] = metadata.get("frame_count", 0)
            
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse video analysis response: {e}")
            logger.debug(f"Response text: {response_text}")
            
            # Return default
            return {
                "description": "Analysis failed",
                "gender": "unknown",
                "gender_confidence": 0.0,
                "age_estimate": 0,
                "age_range": [0, 0],
                "quality_score": 0.0,
                "behavioral_notes": [],
                "environment": "",
                "lighting_conditions": "unknown",
                "suitable_for_3d": False,
                "best_frame_timestamp": 0.0,
                "duration_seconds": metadata.get("duration_seconds", 0),
                "frame_count": metadata.get("frame_count", 0)
            }
    
    def extract_best_frame(self, video_path: str, timestamp: float) -> Optional[str]:
        """
        Extract a specific frame from video for 3D reconstruction.
        
        Args:
            video_path: Path to video file
            timestamp: Timestamp in seconds
        
        Returns:
            Path to extracted frame image
        """
        try:
            import cv2
            import tempfile
            
            cap = cv2.VideoCapture(str(video_path))
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_number = int(timestamp * fps)
            
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ret, frame = cap.read()
            cap.release()
            
            if not ret:
                return None
            
            # Save frame
            temp_dir = Path(tempfile.mkdtemp(prefix="nexus_frame_"))
            frame_path = temp_dir / f"frame_{timestamp:.1f}s.jpg"
            
            cv2.imwrite(str(frame_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            
            logger.info(f"Extracted frame at {timestamp}s: {frame_path}")
            
            return str(frame_path)
            
        except Exception as e:
            logger.error(f"Failed to extract frame: {e}")
            return None
