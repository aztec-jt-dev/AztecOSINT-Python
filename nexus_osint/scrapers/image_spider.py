"""
Image Spider - Multi-engine reverse image search crawler.

Implements Scrapy spiders for:
- Yandex Images
- Google Lens
- PimEyes

Features Gemini Vision filtering for high-confidence matches.
"""

import scrapy
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from urllib.parse import urlencode
import tempfile

from scrapy.http import Request, Response
from scrapy_playwright.page import PageMethod

logger = logging.getLogger(__name__)


class ImageMatch(scrapy.Item):
    """Scraped image match item."""
    
    source_url = scrapy.Field()
    image_url = scrapy.Field()
    thumbnail_url = scrapy.Field()
    page_url = scrapy.Field()
    engine = scrapy.Field()
    image_hash = scrapy.Field()
    gemini_confidence = scrapy.Field()
    gemini_reasoning = scrapy.Field()
    timestamp = scrapy.Field()


class BaseImageSpider(scrapy.Spider):
    """Base spider for reverse image search."""
    
    name = "base_image_spider"
    
    custom_settings = {
        'ROBOTSTXT_OBEY': False,
        'CONCURRENT_REQUESTS': 2,
        'DOWNLOAD_DELAY': 2,
        'COOKIES_ENABLED': False,
        'DOWNLOADER_MIDDLEWARES': {
            'scrapy.downloadermiddlewares.useragent.UserAgentMiddleware': None,
            'scrapy_user_agents.middlewares.RandomUserAgentMiddleware': 400,
        },
        'ITEM_PIPELINES': {
            'nexus_osint.scrapers.image_pipeline.ImagePipeline': 300,
        }
    }
    
    def __init__(self, source_image_url: str, source_image_path: Optional[str] = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source_image_url = source_image_url
        self.source_image_path = source_image_path
        self.temp_dir = Path(tempfile.mkdtemp(prefix="nexus_scrape_"))
    
    def compute_image_hash(self, image_data: bytes) -> str:
        """Compute SHA-256 hash of image."""
        return hashlib.sha256(image_data).hexdigest()


class YandexImageSpider(BaseImageSpider):
    """Spider for Yandex Images reverse search."""
    
    name = "yandex_images"
    allowed_domains = ["yandex.com"]
    
    def start_requests(self):
        """Start Yandex reverse image search."""
        # Yandex reverse image search URL
        params = {
            'rpt': 'imageview',
            'url': self.source_image_url
        }
        
        url = f"https://yandex.com/images/search?{urlencode(params)}"
        
        logger.info(f"Starting Yandex search for: {self.source_image_url}")
        
        yield Request(url, callback=self.parse_results)
    
    def parse_results(self, response: Response):
        """Parse Yandex search results."""
        # Extract image results from response
        # Yandex uses a dynamic React-based interface
        
        # Extract similar images
        image_links = response.css('.serp-item__link::attr(href)').getall()
        image_thumbs = response.css('.serp-item__thumb::attr(src)').getall()
        
        for page_url, thumb_url in zip(image_links, image_thumbs):
            # Extract full image URL from page
            yield Request(
                page_url,
                callback=self.parse_image_page,
                meta={'thumbnail_url': thumb_url}
            )
    
    def parse_image_page(self, response: Response):
        """Extract image from source page."""
        # Find largest image on page
        images = response.css('img::attr(src)').getall()
        
        if images:
            image_url = max(images, key=len)  # Usually largest URL is highest res
            
            yield ImageMatch(
                source_url=self.source_image_url,
                image_url=image_url,
                thumbnail_url=response.meta.get('thumbnail_url'),
                page_url=response.url,
                engine='yandex',
                timestamp=datetime.utcnow()
            )


class GoogleLensSpider(BaseImageSpider):
    """Spider for Google Lens reverse search."""
    
    name = "google_lens"
    allowed_domains = ["google.com"]
    
    # Google Lens requires JavaScript rendering
    custom_settings = {
        **BaseImageSpider.custom_settings,
        'DOWNLOAD_HANDLERS': {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },
        'TWISTED_REACTOR': "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        'PLAYWRIGHT_BROWSER_TYPE': 'chromium',
        'PLAYWRIGHT_LAUNCH_OPTIONS': {
            'headless': True,
        }
    }
    
    def start_requests(self):
        """Start Google Lens search with Playwright."""
        url = f"https://lens.google.com/uploadbyurl?url={self.source_image_url}"
        
        logger.info(f"Starting Google Lens search for: {self.source_image_url}")
        
        yield Request(
            url,
            callback=self.parse_results,
            meta={
                'playwright': True,
                'playwright_page_methods': [
                    PageMethod('wait_for_selector', '.g'),
                    PageMethod('wait_for_timeout', 3000),
                ]
            }
        )
    
    def parse_results(self, response: Response):
        """Parse Google Lens results."""
        # Extract visually similar images
        similar_images = response.css('[data-lpage="vs"] img::attr(src)').getall()
        
        for img_url in similar_images:
            if img_url.startswith('data:'):
                continue  # Skip data URLs
            
            yield ImageMatch(
                source_url=self.source_image_url,
                image_url=img_url,
                thumbnail_url=img_url,
                page_url=response.url,
                engine='google_lens',
                timestamp=datetime.utcnow()
            )


class PimEyesSpider(BaseImageSpider):
    """Spider for PimEyes face search (requires API or automation)."""
    
    name = "pimeyes"
    allowed_domains = ["pimeyes.com"]
    
    # PimEyes requires Playwright for upload simulation
    custom_settings = {
        **BaseImageSpider.custom_settings,
        'DOWNLOAD_HANDLERS': {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },
        'PLAYWRIGHT_BROWSER_TYPE': 'chromium',
        'PLAYWRIGHT_LAUNCH_OPTIONS': {
            'headless': True,
        }
    }
    
    def start_requests(self):
        """Start PimEyes search (requires image upload)."""
        url = "https://pimeyes.com/en"
        
        logger.info(f"Starting PimEyes search (requires local image)")
        
        # Note: PimEyes requires actual file upload
        # This would need Playwright file upload automation
        
        yield Request(
            url,
            callback=self.parse_upload_page,
            meta={
                'playwright': True,
                'playwright_context': 'pimeyes_context',
            }
        )
    
    async def parse_upload_page(self, response: Response):
        """Handle PimEyes upload page with Playwright."""
        # This would require Playwright page interaction
        # to upload the image and wait for results
        
        # Placeholder - would need actual implementation
        logger.warning("PimEyes requires manual upload or API integration")
        
        return []


class MultiEngineSpider:
    """
    Orchestrator for running multiple search engines in parallel.
    """
    
    def __init__(self, source_image_url: str, source_image_path: Optional[str] = None):
        self.source_image_url = source_image_url
        self.source_image_path = source_image_path
    
    def run_all_spiders(self):
        """Run all search engine spiders."""
        from scrapy.crawler import CrawlerProcess
        from scrapy.utils.project import get_project_settings
        
        process = CrawlerProcess(get_project_settings())
        
        # Queue all spiders
        process.crawl(YandexImageSpider, 
                     source_image_url=self.source_image_url,
                     source_image_path=self.source_image_path)
        
        process.crawl(GoogleLensSpider,
                     source_image_url=self.source_image_url,
                     source_image_path=self.source_image_path)
        
        # PimEyes requires special handling
        # process.crawl(PimEyesSpider, ...)
        
        # Start crawling
        logger.info(f"Starting multi-engine search for: {self.source_image_url}")
        process.start()
