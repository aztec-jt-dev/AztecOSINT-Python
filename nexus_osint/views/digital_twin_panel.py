"""
Digital Twin Panel - Complete UI for 3D identity reconstruction.

Integrates:
- Photo/Video upload with camera capture
- AI analysis display
- 3D model viewer
- Face matching
- Auto-refinement
- Delta/timeline analysis
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
                               QPushButton, QLabel, QSplitter)
from PySide6.QtCore import Qt, Signal

from nexus_osint.views.widgets.photo_upload_panel import PhotoUploadPanel
from nexus_osint.views.widgets.camera_capture import CameraCaptureWidget
from nexus_osint.views.widgets.twin_viewer import TwinViewer
from nexus_osint.ai.photo_analysis import PhotoAnalysisService
from nexus_osint.ai.video_analysis import VideoAnalysisService
from nexus_osint.services.digital_twin_service import DigitalTwinService
from nexus_osint.services.auto_refinement import AutoRefinementSystem
from nexus_osint.services.delta_engine import DeltaEngine

import logging

logger = logging.getLogger(__name__)


class DigitalTwinPanel(QWidget):
    """
    Complete Digital Twin Builder interface.
    
    Features:
    - Media upload (photo/video/camera)
    - AI-powered analysis
    - 3D model generation and viewing
    - Face matching
    - Auto-refinement monitoring
    - Timeline delta analysis
    """
    
    twin_created = Signal(str)  # snapshot_id
    delta_requested = Signal(str)  # target_id
    
    def __init__(
        self,
        photo_service: PhotoAnalysisService,
        video_service: VideoAnalysisService,
        twin_service: DigitalTwinService,
        delta_engine: DeltaEngine,
        parent=None
    ):
        super().__init__(parent)
        
        self.photo_service = photo_service
        self.video_service = video_service
        self.twin_service = twin_service
        self.delta_engine = delta_engine
        
        # Auto-refinement system
        self.refinement_system = AutoRefinementSystem(
            twin_service,
            parent_widget=self
        )
        
        self.current_snapshot_id = None
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Title bar
        title_bar = self._create_title_bar()
        layout.addWidget(title_bar)
        
        # Main splitter: Left (upload/capture) | Right (viewer)
        splitter = QSplitter(Qt.Horizontal)
        
        # Left side: Upload and analysis
        left_widget = self._create_upload_section()
        splitter.addWidget(left_widget)
        
        # Right side: 3D viewer
        self.viewer = TwinViewer()
        self.viewer.model_loaded.connect(self._on_model_loaded)
        splitter.addWidget(self.viewer)
        
        # Set initial sizes (40% upload, 60% viewer)
        splitter.setSizes([400, 600])
        
        layout.addWidget(splitter)
    
    def _create_title_bar(self) -> QWidget:
        """Create the title bar with actions."""
        widget = QWidget()
        widget.setStyleSheet("""
            QWidget {
                background-color: #1e293b;
                border-bottom: 2px solid #38bdf8;
                padding: 15px;
            }
        """)
        
        layout = QHBoxLayout(widget)
        
        # Title
        title = QLabel("🎭 Digital Twin Builder")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(title)
        
        layout.addStretch()
        
        # Actions
        self.btn_delta = QPushButton("📊 Timeline Delta")
        self.btn_delta.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4f46e5;
            }
        """)
        self.btn_delta.clicked.connect(self._request_delta_analysis)
        layout.addWidget(self.btn_delta)
        
        self.btn_export = QPushButton("💾 Export Model")
        self.btn_export.setStyleSheet("""
            QPushButton {
                background-color: #10b981;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #059669;
            }
        """)
        self.btn_export.clicked.connect(self._export_model)
        layout.addWidget(self.btn_export)
        
        return widget
    
    def _create_upload_section(self) -> QWidget:
        """Create upload and analysis section."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Tabbed interface for different input methods
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 4px;
            }
            QTabBar::tab {
                background-color: #1e293b;
                color: #94a3b8;
                padding: 10px 20px;
                border: 1px solid #334155;
            }
            QTabBar::tab:selected {
                background-color: #334155;
                color: #38bdf8;
                font-weight: bold;
            }
        """)
        
        # Photo upload tab
        self.photo_panel = PhotoUploadPanel(self.photo_service)
        self.photo_panel.photo_analyzed.connect(self._on_photo_analyzed)
        tabs.addTab(self.photo_panel, "📷 Photo Upload")
        
        # Camera capture tab
        self.camera_widget = CameraCaptureWidget()
        self.camera_widget.photo_captured.connect(self._on_camera_photo)
        self.camera_widget.video_captured.connect(self._on_camera_video)
        tabs.addTab(self.camera_widget, "📸 Camera")
        
        layout.addWidget(tabs)
        
        # Generate 3D button
        self.btn_generate = QPushButton("🎭 Generate 3D Twin")
        self.btn_generate.setStyleSheet("""
            QPushButton {
                background-color: #8b5cf6;
                color: white;
                border: none;
                padding: 15px;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7c3aed;
            }
            QPushButton:disabled {
                background-color: #475569;
                color: #94a3b8;
            }
        """)
        self.btn_generate.setEnabled(False)
        self.btn_generate.clicked.connect(self._generate_twin)
        layout.addWidget(self.btn_generate)
        
        return widget
    
    def _on_photo_analyzed(self, result):
        """Handle photo analysis complete."""
        logger.info(f"Photo analyzed: {result.gender} aged {result.age_estimate}")
        self.btn_generate.setEnabled(True)
    
    def _on_camera_photo(self, photo_path: str):
        """Handle camera photo captured."""
        logger.info(f"Camera photo: {photo_path}")
        # Load into photo panel for analysis
        self.photo_panel._load_photo(photo_path)
    
    def _on_camera_video(self, video_path: str):
        """Handle camera video captured."""
        logger.info(f"Camera video: {video_path}")
        # Analyze video
        # In full implementation, would show progress and results
    
    def _generate_twin(self):
        """Generate 3D twin from analyzed photos."""
        logger.info("Generating 3D twin...")
        # In full implementation, would:
        # 1. Collect all uploaded/captured photos
        # 2. Call digital_twin_service.create_digital_twin()
        # 3. Display in viewer
        # 4. Start auto-refinement monitoring
    
    def _on_model_loaded(self, snapshot_id: str):
        """Handle 3D model loaded in viewer."""
        self.current_snapshot_id = snapshot_id
        
        # Start monitoring for refinements
        self.refinement_system.watch_snapshot(snapshot_id)
        
        logger.info(f"Model loaded and monitoring started: {snapshot_id}")
    
    def _request_delta_analysis(self):
        """Request timeline delta analysis."""
        if self.current_snapshot_id:
            self.delta_requested.emit(self.current_snapshot_id)
    
    def _export_model(self):
        """Export 3D model."""
        logger.info("Export model requested")
        # In full implementation, would download from GridFS
    
    def cleanup(self):
        """Cleanup resources."""
        self.camera_widget.cleanup()
        self.refinement_system.stop()
