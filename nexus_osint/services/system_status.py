"""
System status manager for tracking application state.
"""

from enum import Enum
from typing import Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class SystemStatus(str, Enum):
    """System status enumeration."""
    READY = "ready"
    BUSY = "busy"
    PROCESSING = "processing"
    ERROR = "error"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class SystemStatusManager:
    """
    Manages system-wide status tracking.
    
    Features:
    - Current status tracking
    - Status history
    - Activity monitoring
    - Performance metrics
    """
    
    def __init__(self):
        self.current_status = SystemStatus.READY
        self.status_message = ""
        self.last_activity = datetime.utcnow()
        self.status_history = []
        
        # Metrics
        self.tasks_running = 0
        self.errors_count = 0
    
    def set_status(self, status: SystemStatus, message: str = ""):
        """Set system status."""
        self.current_status = status
        self.status_message = message
        self.last_activity = datetime.utcnow()
        
        # Add to history
        self.status_history.append({
            "status": status,
            "message": message,
            "timestamp": self.last_activity
        })
        
        # Keep only last 100 entries
        if len(self.status_history) > 100:
            self.status_history = self.status_history[-100:]
        
        logger.info(f"System status: {status.value.upper()} - {message}")
    
    def get_status_display(self) -> tuple[str, str, str]:
        """
        Get status for display.
        
        Returns:
            (text, color, tooltip)
        """
        status_config = {
            SystemStatus.READY: ("● READY", "#22c55e", "System ready"),
            SystemStatus.BUSY: ("● BUSY", "#f59e0b", "System busy"),
            SystemStatus.PROCESSING: ("● PROCESSING", "#3b82f6", "Processing task"),
            SystemStatus.ERROR: ("● ERROR", "#ef4444", "System error"),
            SystemStatus.OFFLINE: ("● OFFLINE", "#64748b", "System offline"),
            SystemStatus.MAINTENANCE: ("● MAINTENANCE", "#eab308", "Maintenance mode")
        }
        
        text, color, tooltip = status_config.get(
            self.current_status,
            ("● UNKNOWN", "#64748b", "Unknown status")
        )
        
        # Add message to tooltip if present
        if self.status_message:
            tooltip = f"{tooltip}: {self.status_message}"
        
        # Add metrics
        if self.tasks_running > 0:
            tooltip += f"\nActive tasks: {self.tasks_running}"
        
        return text, color, tooltip
    
    def start_task(self):
        """Mark task as started."""
        self.tasks_running += 1
        
        if self.tasks_running > 0:
            self.set_status(SystemStatus.PROCESSING, f"{self.tasks_running} task(s) running")
    
    def end_task(self, success: bool = True):
        """Mark task as ended."""
        self.tasks_running = max(0, self.tasks_running - 1)
        
        if not success:
            self.errors_count += 1
        
        if self.tasks_running == 0:
            self.set_status(SystemStatus.READY)
    
    def record_error(self, error_message: str):
        """Record system error."""
        self.errors_count += 1
        self.set_status(SystemStatus.ERROR, error_message)
    
    def get_metrics(self) -> dict:
        """Get system metrics."""
        uptime = datetime.utcnow() - self.status_history[0]["timestamp"] if self.status_history else None
        
        return {
            "current_status": self.current_status.value,
            "tasks_running": self.tasks_running,
            "errors_count": self.errors_count,
            "uptime_seconds": uptime.total_seconds() if uptime else 0,
            "last_activity": self.last_activity.isoformat()
        }
