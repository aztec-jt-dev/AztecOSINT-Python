"""
Image Pipeline - Scrapy pipeline with Gemini filtering and GridFS storage.

Features:
- Image hashing for duplicate detection
- Gemini Vision filtering (confidence > 0.85)
- GridFS storage for high-confidence matches
- MongoDB metadata linkage
- EXIF extraction
"""

import hashlib
import logging
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
import asyncio

from scrapy.pipelines.images import ImagesPipeline
from scrapy import signals
from scrapy.http import Request
import motor.motor_asyncio
from PIL import Image
from PIL.ExifTags import TAGS

from nexus_osint.ai.gemini_vision_triage import GeminiVisionTriage

logger = logging.getLogger(__name__)


class ImagePipeline:
    """
    Dual-stream pipeline for image scraping and Intelligence.
    
    Stream 1: Gemini Vision filtering
    Stream 2: GridFS storage + MongoDB metadata
    """
    
    def __init__(self, mongo_uri: str, gemini_api_key: str):
        self.mongo_uri = mongo_uri
        self.gemini_api_key = gemini_api_key
        
        # Initialize services
        self.gemini_triage = GeminiVisionTriage(gemini_api_key)
        
        # MongoDB client (will be initialized in open_spider)
        self.mongo_client = None
        self.db = None
        self.fs_bucket = None
        
        # Image hashes to prevent duplicates
        self.seen_hashes = set()
    
    @classmethod
    def from_crawler(cls, crawler):
        """Create pipeline from crawler."""
        # Get settings from crawler
        mongo_uri = crawler.settings.get('MONGO_URI')
        gemini_key = crawler.settings.get('GEMINI_API_KEY')
        
        pipeline = cls(mongo_uri, gemini_key)
        
        # Connect signals
        crawler.signals.connect(pipeline.spider_opened, signal=signals.spider_opened)
        crawler.signals.connect(pipeline.spider_closed, signal=signals.spider_closed)
        
        return pipeline
    
    def spider_opened(self, spider):
        """Initialize MongoDB connection."""
        self.mongo_client = motor.motor_asyncio.AsyncIOMotorClient(self.mongo_uri)
        self.db = self.mongo_client["Nexus"]
        
        # GridFS bucket
        self.fs_bucket = motor.motor_asyncio.AsyncIOMotorGridFSBucket(
            self.db,
            bucket_name="visual_evidence"
        )
        
        logger.info(f"ImagePipeline opened for spider: {spider.name}")
    
    def spider_closed(self, spider):
        """Close MongoDB connection."""
        if self.mongo_client:
            self.mongo_client.close()
        
        logger.info(f"ImagePipeline closed. Processed {len(self.seen_hashes)} unique images")
    
    async def process_item(self, item, spider):
        """Process scraped image item."""
        try:
            # Step 1: Download image
            image_data = await self._download_image(item['image_url'])
            
            if not image_data:
                logger.warning(f"Failed to download: {item['image_url']}")
                return item
            
            # Step 2: Hash image to check for duplicates
            image_hash = hashlib.sha256(image_data).hexdigest()
            item['image_hash'] = image_hash
            
            if image_hash in self.seen_hashes:
                logger.debug(f"Duplicate image: {image_hash}")
                return item
            
            self.seen_hashes.add(image_hash)
            
            # Step 3: Save to temporary file for Gemini
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp:
                tmp.write(image_data)
                tmp_path = tmp.name
            
            # Step 4: Gemini Vision filtering
            source_image_path = getattr(spider, 'source_image_path', None)
            
            if source_image_path:
                comparison = self.gemini_triage.compare_images(
                    source_image_path,
                    tmp_path
                )
                
                item['gemini_confidence'] = comparison.get('confidence', 0.0)
                item['gemini_reasoning'] = comparison.get('reasoning', '')
                
                # Filter by confidence threshold
                if comparison.get('confidence', 0.0) < 0.85:
                    logger.info(f"Low confidence ({comparison.get('confidence'):.2f}), skipping")
                    Path(tmp_path).unlink()  # Clean up
                    return item
                
                logger.info(f"✅ High confidence match ({comparison.get('confidence'):.2f})")
            
            # Step 5: Extract EXIF data
            exif_data = self._extract_exif(tmp_path)
            
            # Step 6: Store in GridFS
            file_id = await self._store_in_gridfs(
                image_data,
                item,
                exif_data
            )
            
            item['gridfs_id'] = str(file_id)
            
            # Step 7: Update intel_objects with visual evidence
            await self._link_to_intel_objects(item, file_id)
            
            # Clean up temp file
            Path(tmp_path).unlink()
            
            # Step 8: Notify Kitty terminal
            await self._notify_kitty(item)
            
            logger.info(f"Processed high-confidence match: {item['image_url']}")
            
        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
        
        return item
    
    async def _download_image(self, url: str) -> bytes:
        """Download image from URL."""
        import aiohttp
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status == 200:
                        return await response.read()
        except Exception as e:
            logger.error(f"Download failed for {url}: {e}")
        
        return None
    
    def _extract_exif(self, image_path: str) -> Dict[str, Any]:
        """Extract EXIF data from image."""
        try:
            img = Image.open(image_path)
            exif_data = {}
            
            if hasattr(img, '_getexif') and img._getexif():
                exif = img._getexif()
                
                for tag_id, value in exif.items():
                    tag = TAGS.get(tag_id, tag_id)
                    exif_data[tag] = str(value)
            
            return exif_data
            
        except Exception as e:
            logger.warning(f"EXIF extraction failed: {e}")
            return {}
    
    async def _store_in_gridfs(
        self,
        image_data: bytes,
        item: Dict[str, Any],
        exif_data: Dict[str, Any]
    ) -> Any:
        """Store image in GridFS."""
        metadata = {
            "source_url": item.get('source_url'),
            "image_url": item['image_url'],
            "page_url": item.get('page_url'),
            "search_engine": item.get('engine'),
            "image_hash": item.get('image_hash'),
            "gemini_confidence": item.get('gemini_confidence', 0.0),
            "gemini_reasoning": item.get('gemini_reasoning', ''),
            "exif": exif_data,
            "uploaded_at": datetime.utcnow(),
            "content_type": "image/jpeg"
        }
        
        # Upload to GridFS
        file_id = await self.fs_bucket.upload_from_stream(
            f"visual_match_{item.get('image_hash', 'unknown')}.jpg",
            image_data,
            metadata=metadata
        )
        
        logger.info(f"Stored in GridFS: {file_id}")
        
        return file_id
    
    async def _link_to_intel_objects(self, item: Dict[str, Any], file_id: Any):
        """Link visual evidence to intel_objects."""
        # Find or create intel_object for this investigation
        # This would be linked to the current case/target
        
        # For now, just log
        logger.info(f"Would link {file_id} to intel_objects")
        
        # In production:
        # await self.db.intel_objects.update_one(
        #     {"_id": target_id},
        #     {"$push": {"visual_evidence": {
        #         "gridfs_id": file_id,
        #         "confidence": item.get('gemini_confidence'),
        #         "source": item.get('engine'),
        #         "discovered_at": datetime.utcnow()
        #     }}}
        # )
    
    async def _notify_kitty(self, item: Dict[str, Any]):
        """Send notification to Kitty terminal."""
        import subprocess
        
        confidence = item.get('gemini_confidence', 0.0)
        engine = item.get('engine', 'unknown')
        
        # ANSI colors
        GREEN = "\033[92m"
        CYAN = "\033[96m"
        BOLD = "\033[1m"
        RESET = "\033[0m"
        
        message = f"{BOLD}{GREEN}[MATCH FOUND]{RESET} Source: {CYAN}{engine.title()}{RESET} | Confidence: {BOLD}{confidence*100:.0f}%{RESET} | Refining 3D Model...\n"
        
        try:
            subprocess.run(
                ["kitten", "@", "send-text", message],
                capture_output=True,
                timeout=2
            )
        except Exception as e:
            logger.warning(f"Failed to notify Kitty: {e}")


class DuplicateFilter:
    """Pipeline stage to filter duplicate images."""
    
    def __init__(self):
        self.seen_hashes = set()
    
    def process_item(self, item, spider):
        """Filter duplicates."""
        image_hash = item.get('image_hash')
        
        if image_hash in self.seen_hashes:
            raise DropItem(f"Duplicate image: {image_hash}")
        
        self.seen_hashes.add(image_hash)
        return item
