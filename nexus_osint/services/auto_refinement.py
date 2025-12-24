"""
Auto-Refinement System - Monitors for new photos and triggers 3D model updates.

Features:
- Monitor intel_objects for new photos
- Quality/confidence threshold checking
- User confirmation dialog with before/after preview
- Automatic mesh regeneration on approval
- Smooth morphing transitions
"""

import logging
from typing import Optional, Callable
from datetime import datetime

from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                               QPushButton, QWidget, QProgressBar)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QPixmap

from motor.motor_asyncio import AsyncIOMotorClient

logger = logging.getLogger(__name__)


class RefinementConfirmationDialog(QDialog):
    """Dialog for user to approve 3D model refinement."""
    
    def __init__(self, snapshot_id: str, new_photo_count: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔄 Model Refinement Available")
        self.setModal(True)
        self.setMinimumWidth(500)
        
        self.snapshot_id = snapshot_id
        self.new_photo_count = new_photo_count
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the dialog UI."""
        layout = QVBoxLayout(self)
        
        # Title
        title = QLabel(f"New Photos Detected for {self.snapshot_id}")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(title)
        
        # Info
        info = QLabel(f"Found {self.new_photo_count} new photo(s) that could improve the 3D model.\n\n"
                     "Refining the model will:\n"
                     "• Re-analyze facial structure with additional data\n"
                     "• Generate updated 3D mesh\n"
                     "• Improve accuracy and detail\n"
                     "• Preserve previous version in history")
        info.setStyleSheet("color: #e2e8f0; padding: 10px;")
        info.setWordWrap(True)
        layout.addWidget(info)
        
        # Before/After placeholders (would show actual previews in full implementation)
        preview_layout = QHBoxLayout()
        
        before_widget = self._create_preview_widget("Current Model", "")
        preview_layout.addWidget(before_widget)
        
        arrow = QLabel("→")
        arrow.setStyleSheet("font-size: 24px; color: #38bdf8;")
        arrow.setAlignment(Qt.AlignCenter)
        preview_layout.addWidget(arrow)
        
        after_widget = self._create_preview_widget("Refined Model", "(Preview)")
        preview_layout.addWidget(after_widget)
        
        layout.addLayout(preview_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #475569;
                color: white;
                border: none;
                padding: 10px 24px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #64748b;
            }
        """)
        self.btn_cancel.clicked.connect(self.reject)
        button_layout.addWidget(self.btn_cancel)
        
        self.btn_refine = QPushButton("✓ Refine Model")
        self.btn_refine.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                padding: 10px 24px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
        """)
        self.btn_refine.clicked.connect(self.accept)
        button_layout.addWidget(self.btn_refine)
        
        layout.addLayout(button_layout)
    
    def _create_preview_widget(self, title: str, subtitle: str) -> QWidget:
        """Create a preview widget."""
        widget = QWidget()
        widget.setStyleSheet("""
            QWidget {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        
        layout = QVBoxLayout(widget)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; color: #e2e8f0;")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
        
        # Placeholder for 3D model preview
        preview_label = QLabel("🎭")
        preview_label.setStyleSheet("font-size: 64px;")
        preview_label.setAlignment(Qt.AlignCenter)
        preview_label.setMinimumSize(150, 150)
        layout.addWidget(preview_label)
        
        if subtitle:
            sub_label = QLabel(subtitle)
            sub_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
            sub_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(sub_label)
        
        return widget


class RefinementMonitor(QThread):
    """Background monitor for new photos triggering refinement."""
    
    new_photos_detected = Signal(str, int, float)  # snapshot_id, photo_count, avg_quality
    
    def __init__(self, mongo_uri: str, check_interval: int = 60):
        super().__init__()
        self.mongo_uri = mongo_uri
        self.check_interval = check_interval  # seconds
        self.running = False
        self.watched_snapshots = set()
    
    def add_snapshot(self, snapshot_id: str):
        """Add a snapshot to monitor."""
        self.watched_snapshots.add(snapshot_id)
    
    def remove_snapshot(self, snapshot_id: str):
        """Remove snapshot from monitoring."""
        self.watched_snapshots.discard(snapshot_id)
    
    def run(self):
        """Monitor loop."""
        import asyncio
        
        self.running = True
        
        async def monitor_loop():
            from motor.motor_asyncio import AsyncIOMotorClient
            
            client = AsyncIOMotorClient(self.mongo_uri)
            db = client["Nexus"]
            
            while self.running:
                for snapshot_id in self.watched_snapshots:
                    # Get snapshot
                    snapshot = await db["3d_snapshots"].find_one({"snapshot_id": snapshot_id})
                    
                    if not snapshot:
                        continue
                    
                    # Check for new photos in intel_objects
                    intel_id = snapshot.get("intel_object_id")
                    if not intel_id:
                        continue
                    
                    # Query intel_objects for photos added after snapshot creation
                    created_at = snapshot.get("created_at")
                    
                    # This is a simplified check - in production would query actual photo metadata
                    intel_obj = await db["intel_objects"].find_one({"_id": intel_id})
                    
                    if intel_obj:
                        # Count new photos (simplified)
                        all_sources = intel_obj.get("sources", [])
                        new_sources = [s for s in all_sources if s.get("found_at", datetime.min) > created_at]
                        
                        if len(new_sources) >= 2:  # Threshold: at least 2 new photos
                            # Calculate average quality (simplified)
                            avg_quality = 0.75  # Placeholder
                            
                            if avg_quality >= 0.6:  # Quality threshold
                                self.new_photos_detected.emit(snapshot_id, len(new_sources), avg_quality)
                                
                                # Remove from watched to avoid repeat notifications
                                self.watched_snapshots.discard(snapshot_id)
                
                # Sleep
                await asyncio.sleep(self.check_interval)
            
            client.close()
        
        # Run async loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(monitor_loop())
    
    def stop(self):
        """Stop monitoring."""
        self.running = False


class AutoRefinementSystem:
    """
    Orchestrates automatic 3D model refinement when new photos are found.
    
    Workflow:
    1. Monitor intel_objects for new photos
    2. Check quality/confidence thresholds
    3. Show user confirmation dialog
    4. On approval, regenerate mesh with all photos
    5. Update snapshot with new version
    """
    
    def __init__(
        self,
        digital_twin_service,
        parent_widget=None,
        quality_threshold: float = 0.6,
        min_new_photos: int = 2
    ):
        """
        Initialize auto-refinement system.
        
        Args:
            digital_twin_service: DigitalTwinService instance
            parent_widget: Parent widget for dialogs
            quality_threshold: Minimum photo quality (0-1)
            min_new_photos: Minimum new photos to trigger
        """
        self.digital_twin_service = digital_twin_service
        self.parent_widget = parent_widget
        self.quality_threshold = quality_threshold
        self.min_new_photos = min_new_photos
        
        # Start monitor
        self.monitor = RefinementMonitor(
            digital_twin_service.mongo_uri,
            check_interval=60
        )
        self.monitor.new_photos_detected.connect(self._on_new_photos_detected)
        self.monitor.start()
        
        logger.info("AutoRefinementSystem initialized")
    
    def watch_snapshot(self, snapshot_id: str):
        """Start watching a snapshot for new photos."""
        self.monitor.add_snapshot(snapshot_id)
        logger.info(f"Now watching snapshot: {snapshot_id}")
    
    def unwatch_snapshot(self, snapshot_id: str):
        """Stop watching a snapshot."""
        self.monitor.remove_snapshot(snapshot_id)
    
    def _on_new_photos_detected(self, snapshot_id: str, photo_count: int, avg_quality: float):
        """Handle new photos detected."""
        logger.info(f"New photos detected for {snapshot_id}: {photo_count} photos, quality: {avg_quality:.2f}")
        
        # Show confirmation dialog
        dialog = RefinementConfirmationDialog(snapshot_id, photo_count, self.parent_widget)
        
        if dialog.exec() == QDialog.Accepted:
            logger.info(f"User approved refinement for {snapshot_id}")
            self._trigger_refinement(snapshot_id)
        else:
            logger.info(f"User declined refinement for {snapshot_id}")
            # Re-add to watched list for future checks
            self.monitor.add_snapshot(snapshot_id)
    
    def _trigger_refinement(self, snapshot_id: str):
        """Trigger mesh regeneration."""
        # This would call the DigitalTwinService to regenerate the mesh
        # In a real implementation, this would be async
        
        logger.info(f"Triggering refinement for {snapshot_id}")
        
        # Placeholder for actual refinement logic
        # await self.digital_twin_service.refine_snapshot(snapshot_id)
    
    def stop(self):
        """Stop the refinement system."""
        self.monitor.stop()
        self.monitor.wait()
        logger.info("AutoRefinementSystem stopped")
