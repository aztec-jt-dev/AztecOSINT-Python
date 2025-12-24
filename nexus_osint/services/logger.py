import logging
import json
import os
from datetime import datetime, timezone

import re

class JsonFormatter(logging.Formatter):
    def format(self, record):
        # Sanitize message: Mask potential emails/sensitive info in logs
        message = record.getMessage()
        # Basic mask for emails in logs
        message = re.sub(r'[\w\.-]+@[\w\.-]+', '[REDACTED_EMAIL]', message)
        
        log_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": message,
            "module": record.module
        }
        if record.exc_info:
            # Strip internal paths from exception traceback
            exc_text = self.formatException(record.exc_info)
            # Replace absolute paths with generic placeholders
            exc_text = re.sub(r'File "/.*?/nexus_osint/', 'File "nexus_osint/', exc_text)
            log_record["exception"] = exc_text
        return json.dumps(log_record)

def setup_logger(log_file="aztec_osint.json.log"):
    logger = logging.getLogger("AztecOSINT")
    logger.setLevel(logging.DEBUG)
    
    # Clear existing handlers to prevent duplicates
    if logger.hasHandlers():
        logger.handlers.clear()
    
    # File Handler (JSON)
    fh = logging.FileHandler(log_file)
    fh.setFormatter(JsonFormatter())
    logger.addHandler(fh)
    
    # Console Handler (Human Readable)
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter('[%(levelname)s] %(message)s'))
    logger.addHandler(ch)
    
    return logger

# Global instance
app_logger = setup_logger()
