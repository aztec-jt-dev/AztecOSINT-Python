"""
Photo Upload Panel - Enhanced UI for photo upload with AI analysis and face matching.

Features:
- Drag-and-drop photo upload
- Automatic Gemini analysis
- Demographics display (gender, age, birth year)
- Face matching against existing photos
- Quality assessment
- 3D reconstruction suitability check
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QFileDialog, QTextEdit, QGroupBox,
                               QProgressBar, QComboBox, QLineEdit, QScrollArea, QFrame)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QPixmap, QDragEnterEvent, QDropEvent
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class PhotoAnalysisWorker(QThread):
    """Background worker for photo analysis."""
    
    analysis_complete = Signal(object)  # PhotoAnalysisResult
    analysis_failed = Signal(str)  # error message
    progress_update = Signal(str)  # status message
    
    def __init__(self1, photo_service, photo_path: str):
        super().__init__()
        self.photo_service = photo_service
        self.photo_path = photo_path
    
    def run(self):
        """Run analysis in background."""
        try:
            self.progress_update.emit("Analyzing photo with Gemini AI...")
            result = self.photo_service.analyze_photo(self.photo_path)
            self.analysis_complete.emit(result)
        except Exception as e:
            logger.error(f"Photo analysis failed: {e}", exc_info=True)
            self.analysis_failed.emit(str(e))


class FaceMatchWorker(QThread):
    """Background worker for face matching."""
    
    match_complete = Signal(dict)  # match result
    match_failed = Signal(str)
    
    def __init__(self, photo_service, photo1: str, photo2: str):
        super().__init__()
        self.photo_service = photo_service
        self.photo1 = photo1
        self.photo2 = photo2
    
    def run(self):
        """Run face matching."""
        try:
            result = self.photo_service.compare_faces(self.photo1, self.photo2)
            self.match_complete.emit(result)
        except Exception as e:
            logger.error(f"Face matching failed: {e}", exc_info=True)
            self.match_failed.emit(str(e))


class PhotoUploadPanel(QWidget):
    """
    Enhanced photo upload panel with AI analysis.
    
    Signals:
        photo_analyzed: Emitted with PhotoAnalysisResult
        face_match_found: Emitted with match result dict
    """
    
    photo_analyzed = Signal(object)  # PhotoAnalysisResult
    face_match_found = Signal(dict)  # match result
    
    def __init__(self, photo_service, parent=None):
        super().__init__(parent)
        self.photo_service = photo_service
        self.current_photo_path = None
        self.current_analysis = None
        self.analysis_worker = None
        self.match_worker = None
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Title
        title = QLabel("📸 Photo Upload & Analysis")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(title)
        
        # Upload area (drag-and-drop enabled)
        upload_frame = self._create_upload_area()
        layout.addWidget(upload_frame)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)
        
        # Status label
        self.status_label = QLabel("Ready to upload")
        self.status_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(self.status_label)
        
        # Split view: Preview + Analysis
        content_layout = QHBoxLayout()
        
        # Left: Photo preview
        preview_group = self._create_preview_panel()
        content_layout.addWidget(preview_group, 1)
        
        # Right: Analysis results
        analysis_group = self._create_analysis_panel()
        content_layout.addWidget(analysis_group, 2)
        
        layout.addLayout(content_layout, 1)
        
        # Face matching section
        match_group = self._create_face_match_panel()
        layout.addWidget(match_group)
    
    def _create_upload_area(self) -> QFrame:
        """Create drag-and-drop upload area."""
        frame = QFrame()
        frame.setFrameStyle(QFrame.StyledPanel)
        frame.setStyleSheet("""
            QFrame {
                background-color: #1e293b;
                border: 2px dashed #475569;
                border-radius: 8px;
                padding: 30px;
            }
            QFrame:hover {
                border-color: #38bdf8;
                background-color: #0f172a;
            }
        """)
        frame.setAcceptDrops(True)
        frame.setMinimumHeight(150)
        
        # Override drag/drop events
        frame.dragEnterEvent = self.dragEnterEvent
        frame.dropEvent = self.dropEvent
        
        layout = QVBoxLayout(frame)
        layout.setAlignment(Qt.AlignCenter)
        
        icon_label = QLabel("📁")
        icon_label.setStyleSheet("font-size: 48px;")
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)
        
        text_label = QLabel("Drag & Drop Photo Here")
        text_label.setStyleSheet("font-size: 16px; color: #e2e8f0; font-weight: bold;")
        text_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(text_label)
        
        hint_label = QLabel("or click Browse to select")
        hint_label.setStyleSheet("font-size: 12px; color: #94a3b8;")
        hint_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint_label)
        
        self.btn_browse = QPushButton("Browse Files")
        self.btn_browse.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                padding: 10px 24px;
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2563eb;
            }
        """)
        self.btn_browse.clicked.connect(self._browse_files)
        layout.addWidget(self.btn_browse, alignment=Qt.AlignCenter)
        
        return frame
    
    def _create_preview_panel(self) -> QGroupBox:
        """Create photo preview panel."""
        group = QGroupBox("Photo Preview")
        group.setStyleSheet("""
            QGroupBox {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 15px;
                font-size: 14px;
                font-weight: bold;
                color: #e2e8f0;
            }
        """)
        
        layout = QVBoxLayout(group)
        
        self.photo_label = QLabel()
        self.photo_label.setAlignment(Qt.AlignCenter)
        self.photo_label.setMinimumSize(300, 300)
        self.photo_label.setStyleSheet("""
            QLabel {
                background-color: #0f172a;
                border: 1px solid #475569;
                border-radius: 4px;
            }
        """)
        self.photo_label.setText("No photo loaded")
        layout.addWidget(self.photo_label)
        
        # Photo info
        self.photo_info_label = QLabel()
        self.photo_info_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        self.photo_info_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.photo_info_label)
        
        return group
    
    def _create_analysis_panel(self) -> QGroupBox:
        """Create AI analysis results panel."""
        group = QGroupBox("AI Analysis Results")
        group.setStyleSheet("""
            QGroupBox {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 15px;
                font-size: 14px;
                font-weight: bold;
                color: #e2e8f0;
            }
        """)
        
        layout = QVBoxLayout(group)
        
        # Scroll area for results
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background-color: #0f172a; border: none;")
        
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        
        # Description
        self.description_label = QLabel("Description:")
        self.description_label.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: bold;")
        scroll_layout.addWidget(self.description_label)
        
        self.description_text = QTextEdit()
        self.description_text.setReadOnly(True)
        self.description_text.setMaximumHeight(80)
        self.description_text.setStyleSheet("""
            QTextEdit {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 8px;
                font-size: 12px;
            }
        """)
        scroll_layout.addWidget(self.description_text)
        
        # Demographics grid
        demo_layout = QHBoxLayout()
        
        # Gender
        gender_widget = self._create_info_widget("Gender", "")
        self.gender_value = gender_widget.findChild(QLabel, "value")
        demo_layout.addWidget(gender_widget)
        
        # Age
        age_widget = self._create_info_widget("Age in Photo", "")
        self.age_value = age_widget.findChild(QLabel, "value")
        demo_layout.addWidget(age_widget)
        
        # Birth year
        birth_widget = self._create_info_widget("Est. Birth Year", "")
        self.birth_value = birth_widget.findChild(QLabel, "value")
        demo_layout.addWidget(birth_widget)
        
        scroll_layout.addLayout(demo_layout)
        
        # Quality metrics
        quality_layout = QHBoxLayout()
        
        quality_widget = self._create_info_widget("Quality Score", "")
        self.quality_value = quality_widget.findChild(QLabel, "value")
        quality_layout.addWidget(quality_widget)
        
        faces_widget = self._create_info_widget("Faces Detected", "")
        self.faces_value = faces_widget.findChild(QLabel, "value")
        quality_layout.addWidget(faces_widget)
        
        suitable_widget = self._create_info_widget("3D Suitable", "")
        self.suitable_value = suitable_widget.findChild(QLabel, "value")
        quality_layout.addWidget(suitable_widget)
        
        scroll_layout.addLayout(quality_layout)
        
        # Additional details
        self.details_label = QLabel("Additional Details:")
        self.details_label.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: bold; margin-top: 10px;")
        scroll_layout.addWidget(self.details_label)
        
        self.details_text = QTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setMaximumHeight(100)
        self.details_text.setStyleSheet(self.description_text.styleSheet())
        scroll_layout.addWidget(self.details_text)
        
        scroll_layout.addStretch()
        
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)
        
        return group
    
    def _create_face_match_panel(self) -> QGroupBox:
        """Create face matching panel."""
        group = QGroupBox("Face Matching")
        group.setStyleSheet("""
            QGroupBox {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 15px;
                font-size: 14px;
                font-weight: bold;
                color: #e2e8f0;
            }
        """)
        
        layout = QHBoxLayout(group)
        
        label = QLabel("Compare against:")
        label.setStyleSheet("color: #e2e8f0;")
        layout.addWidget(label)
        
        self.compare_combo = QComboBox()
        self.compare_combo.setStyleSheet("""
            QComboBox {
                background-color: #334155;
                color: white;
                border: 1px solid #475569;
                padding: 6px 12px;
                border-radius: 4px;
            }
        """)
        self.compare_combo.addItem("-- Select photo to compare --")
        layout.addWidget(self.compare_combo, 1)
        
        self.btn_match = QPushButton("🔍 Match Faces")
        self.btn_match.setStyleSheet("""
            QPushButton {
                background-color: #8b5cf6;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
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
        self.btn_match.setEnabled(False)
        self.btn_match.clicked.connect(self._perform_face_match)
        layout.addWidget(self.btn_match)
        
        self.match_result_label = QLabel()
        self.match_result_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(self.match_result_label)
        
        return group
    
    def _create_info_widget(self, label: str, value: str) -> QWidget:
        """Create a labeled info widget."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(lbl)
        
        val = QLabel(value or "—")
        val.setObjectName("value")
        val.setStyleSheet("color: #e2e8f0; font-size: 16px; font-weight: bold;")
        layout.addWidget(val)
        
        return widget
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """Handle drag enter."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        """Handle file drop."""
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if files:
            self._load_photo(files[0])
    
    def _browse_files(self):
        """Open file browser."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Photo",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif)"
        )
        
        if file_path:
            self._load_photo(file_path)
    
    def _load_photo(self, file_path: str):
        """Load and analyze photo."""
        self.current_photo_path = file_path
        file_path = Path(file_path)
        
        # Display photo
        pixmap = QPixmap(str(file_path))
        if not pixmap.isNull():
            scaled = pixmap.scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.photo_label.setPixmap(scaled)
            
            # Show file info
            size_kb = file_path.stat().st_size / 1024
            self.photo_info_label.setText(f"{file_path.name} ({size_kb:.1f} KB)")
        
        # Start analysis
        self._start_analysis(str(file_path))
    
    def _start_analysis(self, photo_path: str):
        """Start background analysis."""
        self.status_label.setText("Analyzing with Gemini AI...")
        self.progress_bar.show()
        self.btn_browse.setEnabled(False)
        
        self.analysis_worker = PhotoAnalysisWorker(self.photo_service, photo_path)
        self.analysis_worker.analysis_complete.connect(self._on_analysis_complete)
        self.analysis_worker.analysis_failed.connect(self._on_analysis_failed)
        self.analysis_worker.progress_update.connect(lambda msg: self.status_label.setText(msg))
        self.analysis_worker.start()
    
    def _on_analysis_complete(self, result):
        """Handle analysis completion."""
        self.current_analysis = result
        self.progress_bar.hide()
        self.btn_browse.setEnabled(True)
        self.status_label.setText("✅ Analysis complete")
        
        # Update UI
        self.description_text.setText(result.description)
        
        gender_text = f"{result.gender.title()} ({result.gender_confidence:.0%})"
        self.gender_value.setText(gender_text)
        
        age_text = f"{result.age_estimate} years (range: {result.age_range[0]}-{result.age_range[1]})"
        self.age_value.setText(age_text)
        
        self.birth_value.setText(str(result.birth_year_estimate))
        
        self.quality_value.setText(f"{result.quality_score:.0%}")
        self.faces_value.setText(str(result.detected_faces))
        self.suitable_value.setText("✓ Yes" if result.suitable_for_3d else "✗ No")
        
        # Format additional details
        details_text = []
        for key, value in result.additional_details.items():
            key_formatted = key.replace('_', ' ').title()
            if isinstance(value, list):
                value = ", ".join(value)
            details_text.append(f"• {key_formatted}: {value}")
        
        self.details_text.setText("\n".join(details_text))
        
        # Enable face matching
        self.btn_match.setEnabled(True)
        
        # Emit signal
        self.photo_analyzed.emit(result)
        
        logger.info(f"Photo analysis complete: {result.gender} aged {result.age_estimate}")
    
    def _on_analysis_failed(self, error: str):
        """Handle analysis failure."""
        self.progress_bar.hide()
        self.btn_browse.setEnabled(True)
        self.status_label.setText(f"❌ Analysis failed: {error}")
        logger.error(f"Photo analysis failed: {error}")
    
    def _perform_face_match(self):
        """Perform face matching."""
        selected = self.compare_combo.currentText()
        if selected.startswith("--"):
            return
        
        # TODO: Get actual photo path from selection
        # For now, show message
        self.match_result_label.setText("⏳ Matching faces...")
        
        # In real implementation, would start FaceMatchWorker here
        logger.info(f"Face matching requested against: {selected}")
    
    def add_comparison_photo(self, photo_id: str, display_name: str):
        """Add a photo to the comparison dropdown."""
        self.compare_combo.addItem(display_name, photo_id)
