import os
import pytesseract
import exifread
from PIL import Image
from typing import Dict, Any

class AnalysisService:
    @staticmethod
    def extract_text_from_image(image_path: str) -> str:
        """Uses Tesseract OCR to extract text from an image."""
        try:
            return pytesseract.image_to_string(Image.open(image_path))
        except Exception as e:
            return f"Error during OCR: {e}"

    @staticmethod
    def extract_exif(image_path: str) -> Dict[str, Any]:
        """Extracts EXIF metadata from an image."""
        try:
            with open(image_path, 'rb') as f:
                tags = exifread.process_file(f)
            
            # Simplify tags for display
            clean_tags = {}
            for tag in tags.keys():
                if tag not in ('JPEGThumbnail', 'TIFFThumbnail', 'Filename', 'EXIF MakerNote'):
                    clean_tags[tag] = str(tags[tag])
            
            return clean_tags
        except Exception as e:
            return {"Error": str(e)}

    @staticmethod
    def get_coordinates(tags: Dict[str, Any]) -> Dict[str, float]:
        """Parses GPS tags into decimal latitude/longitude."""
        # This implementation requires specific GPS tags (GPSLatitude, GPSLatitudeRef, etc.)
        # Simplified parsing logic for brevity. 
        # In a production app, we'd use a robust library like 'geopy' or complex parsing logic.
        # Returning dummy None for now unless tags present.
        return None 
