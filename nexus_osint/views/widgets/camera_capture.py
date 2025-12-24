"""
Camera Capture Widget - Dual-mode camera/video capture for photo analysis.

Supports:
- Web-based capture (HTML5 MediaDevices API via QWebEngineView)
- Native Qt capture (QCamera)
- Photo and video recording
- Video thumbnails
- Direct upload to GridFS
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QComboBox, QTabWidget, QFileDialog, QMessageBox)
from PySide6.QtCore import Qt, Signal, QThread, QUrl, QTimer, QObject, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QImageCapture, QMediaRecorder
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebChannel import QWebChannel

from pathlib import Path
import tempfile
import logging
import time

logger = logging.getLogger(__name__)


class WebCameraBridge(QObject):
    """Qt-JavaScript bridge for web camera."""
    
    photo_captured = Signal(str)  # base64 image data
    video_captured = Signal(str)  # video file path
    
    @Slot(str)
    def on_photo_capture(self, image_data: str):
        """Called from JavaScript with captured photo."""
        self.photo_captured.emit(image_data)
    
    @Slot(str)
    def on_video_capture(self, video_path: str):
        """Called from JavaScript with video file."""
        self.video_captured.emit(video_path)


class CameraCaptureWidget(QWidget):
    """
    Dual-mode camera capture widget.
    
    Features:
    - Web camera (HTML5) - works cross-platform
    - Native Qt camera - better integration
    - Photo capture
    - Video recording (up to 500MB)
    - Preview and confirmation
    
    Signals:
        photo_captured: Emitted with photo file path
        video_captured: Emitted with video file path
    """
    
    photo_captured = Signal(str)  # file path
    video_captured = Signal(str)  # file path
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.temp_dir = Path(tempfile.mkdtemp(prefix="nexus_capture_"))
        self.recording = False
        
        # Qt Camera components
        self.camera = None
        self.capture_session = None
        self.image_capture = None
        self.media_recorder = None
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        
        # Title
        title = QLabel("📷 Camera & Video Capture")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #38bdf8;")
        layout.addWidget(title)
        
        # Mode selector
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Capture Mode:"))
        
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Web Camera", "Native Qt Camera"])
        self.mode_combo.currentIndexChanged.connect(self._switch_mode)
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch()
        
        layout.addLayout(mode_layout)
        
        # Tabbed interface for web vs native
        self.tab_widget = QTabWidget()
        
        # Web camera tab
        self.web_tab = self._create_web_camera_tab()
        self.tab_widget.addTab(self.web_tab, "Web Camera")
        
        # Native camera tab
        self.native_tab = self._create_native_camera_tab()
        self.tab_widget.addTab(self.native_tab, "Native Camera")
        
        layout.addWidget(self.tab_widget)
        
        # Status
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        layout.addWidget(self.status_label)
    
    def _create_web_camera_tab(self) -> QWidget:
        """Create web camera interface using HTML5."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # WebEngine view with camera HTML
        self.web_view = QWebEngineView()
        
        # Set up Qt-JS bridge
        self.web_bridge = WebCameraBridge()
        self.web_channel = QWebChannel()
        self.web_channel.registerObject("qtBridge", self.web_bridge)
        self.web_view.page().setWebChannel(self.web_channel)
        
        # Connect signals
        self.web_bridge.photo_captured.connect(self._on_web_photo_captured)
        self.web_bridge.video_captured.connect(self._on_web_video_captured)
        
        # Load camera HTML
        html = self._generate_camera_html()
        self.web_view.setHtml(html, QUrl.fromLocalFile(str(Path(__file__).parent)))
        
        layout.addWidget(self.web_view)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        self.btn_web_photo = QPushButton("📸 Take Photo")
        self.btn_web_photo.clicked.connect(self._web_capture_photo)
        controls_layout.addWidget(self.btn_web_photo)
        
        self.btn_web_video = QPushButton("🎥 Start Recording")
        self.btn_web_video.clicked.connect(self._web_toggle_recording)
        controls_layout.addWidget(self.btn_web_video)
        
        layout.addLayout(controls_layout)
        
        return widget
    
    def _create_native_camera_tab(self) -> QWidget:
        """Create native Qt camera interface."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Camera selection
        select_layout = QHBoxLayout()
        select_layout.addWidget(QLabel("Camera:"))
        
        self.camera_combo = QComboBox()
        self._populate_cameras()
        select_layout.addWidget(self.camera_combo, 1)
        
        self.btn_refresh = QPushButton("🔄")
        self.btn_refresh.clicked.connect(self._populate_cameras)
        select_layout.addWidget(self.btn_refresh)
        
        layout.addLayout(select_layout)
        
        # Video preview
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumSize(640, 480)
        layout.addWidget(self.video_widget)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        self.btn_start_camera = QPushButton("▶️ Start Camera")
        self.btn_start_camera.clicked.connect(self._start_native_camera)
        controls_layout.addWidget(self.btn_start_camera)
        
        self.btn_native_photo = QPushButton("📸 Take Photo")
        self.btn_native_photo.setEnabled(False)
        self.btn_native_photo.clicked.connect(self._native_capture_photo)
        controls_layout.addWidget(self.btn_native_photo)
        
        self.btn_native_video = QPushButton("🎥 Start Recording")
        self.btn_native_video.setEnabled(False)
        self.btn_native_video.clicked.connect(self._native_toggle_recording)
        controls_layout.addWidget(self.btn_native_video)
        
        layout.addLayout(controls_layout)
        
        return widget
    
    def _generate_camera_html(self) -> str:
        """Generate HTML for web camera interface."""
        return """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Camera Capture</title>
    <style>
        body {
            margin: 0;
            background: #0f172a;
            font-family: sans-serif;
        }
        #container {
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 20px;
        }
        video {
            width: 100%;
            max-width: 640px;
            border-radius: 8px;
            background: #1e293b;
        }
        #status {
            color: #94a3b8;
            margin-top: 10px;
            font-size: 14px;
        }
        .recording {
            color: #ef4444;
            font-weight: bold;
        }
    </style>
    <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
</head>
<body>
    <div id="container">
        <video id="video" autoplay playsinline></video>
        <div id="status">Initializing camera...</div>
    </div>
    
    <script>
        let stream = null;
        let mediaRecorder = null;
        let recordedChunks = [];
        let qtBridge = null;
        
        // Initialize Qt bridge
        new QWebChannel(qt.webChannelTransport, function(channel) {
            qtBridge = channel.objects.qtBridge;
            console.log('Qt Bridge connected');
            initCamera();
        });
        
        async function initCamera() {
            try {
                stream = await navigator.mediaDevices.getUserMedia({
                    video: { width: 1280, height: 720 },
                    audio: true
                });
                
                document.getElementById('video').srcObject = stream;
                document.getElementById('status').textContent = '✓ Camera ready';
            } catch (err) {
                console.error('Camera error:', err);
                document.getElementById('status').textContent = '✗ Camera access denied';
            }
        }
        
        function capturePhoto() {
            const video = document.getElementById('video');
            const canvas = document.createElement('canvas');
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0);
            
            const imageData = canvas.toDataURL('image/jpeg', 0.95);
            
            if (qtBridge) {
                qtBridge.on_photo_capture(imageData);
            }
            
            document.getElementById('status').textContent = '📸 Photo captured';
        }
        
        function startRecording() {
            recordedChunks = [];
            
            mediaRecorder = new MediaRecorder(stream, {
                mimeType: 'video/webm;codecs=vp9',
                videoBitsPerSecond: 2500000
            });
            
            mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    recordedChunks.push(event.data);
                }
            };
            
            mediaRecorder.onstop = () => {
                const blob = new Blob(recordedChunks, { type: 'video/webm' });
                
                // Check size (500MB limit)
                if (blob.size > 500 * 1024 * 1024) {
                    alert('Video exceeds 500MB limit');
                    return;
                }
                
                // Convert to file and notify Qt
                const reader = new FileReader();
                reader.onload = function() {
                    if (qtBridge) {
                        // Save video temporarily (Qt will move it)
                        const link = document.createElement('a');
                        link.href = URL.createObjectURL(blob);
                        link.download = 'captured_video.webm';
                        
                        // Notify Qt with blob data
                        qtBridge.on_video_capture(reader.result);
                    }
                };
                reader.readAsDataURL(blob);
            };
            
            mediaRecorder.start();
            document.getElementById('status').innerHTML = '<span class="recording">🔴 Recording...</span>';
        }
        
        function stopRecording() {
            if (mediaRecorder && mediaRecorder.state === 'recording') {
                mediaRecorder.stop();
                document.getElementById('status').textContent = '✓ Recording saved';
            }
        }
        
        // Expose to Qt
        window.capturePhoto = capturePhoto;
        window.startRecording = startRecording;
        window.stopRecording = stopRecording;
    </script>
</body>
</html>"""
    
    def _populate_cameras(self):
        """Populate available cameras."""
        self.camera_combo.clear()
        
        from PySide6.QtMultimedia import QMediaDevices
        cameras = QMediaDevices.videoInputs()
        
        for camera in cameras:
            self.camera_combo.addItem(camera.description(), camera)
        
        if not cameras:
            self.camera_combo.addItem("No cameras found")
    
    def _switch_mode(self, index: int):
        """Switch between web and native camera."""
        self.tab_widget.setCurrentIndex(index)
    
    def _web_capture_photo(self):
        """Capture photo from web camera."""
        self.web_view.page().runJavaScript("capturePhoto()")
    
    def _web_toggle_recording(self):
        """Toggle video recording in web camera."""
        if not self.recording:
            self.web_view.page().runJavaScript("startRecording()")
            self.btn_web_video.setText("⏹️ Stop Recording")
            self.recording = True
        else:
            self.web_view.page().runJavaScript("stopRecording()")
            self.btn_web_video.setText("🎥 Start Recording")
            self.recording = False
    
    def _on_web_photo_captured(self, image_data: str):
        """Handle photo captured from web camera."""
        import base64
        
        # Remove data URL prefix
        if ',' in image_data:
            image_data = image_data.split(',', 1)[1]
        
        # Decode base64
        image_bytes = base64.b64decode(image_data)
        
        # Save to temp file
        photo_path = self.temp_dir / f"photo_{int(time.time())}.jpg"
        with open(photo_path, 'wb') as f:
            f.write(image_bytes)
        
        self.status_label.setText(f"✓ Photo saved: {photo_path.name}")
        self.photo_captured.emit(str(photo_path))
        
        logger.info(f"Web photo captured: {photo_path}")
    
    def _on_web_video_captured(self, video_data: str):
        """Handle video captured from web camera."""
        import base64
        
        # Decode base64 video
        if ',' in video_data:
            video_data = video_data.split(',', 1)[1]
        
        video_bytes = base64.b64decode(video_data)
        
        # Check size
        size_mb = len(video_bytes) / (1024 * 1024)
        if size_mb > 500:
            QMessageBox.warning(self, "File Too Large", 
                              f"Video is {size_mb:.1f}MB (max 500MB)")
            return
        
        # Save to temp file
        video_path = self.temp_dir / f"video_{int(time.time())}.webm"
        with open(video_path, 'wb') as f:
            f.write(video_bytes)
        
        self.status_label.setText(f"✓ Video saved: {video_path.name} ({size_mb:.1f}MB)")
        self.video_captured.emit(str(video_path))
        
        logger.info(f"Web video captured: {video_path} ({size_mb:.1f}MB)")
    
    def _start_native_camera(self):
        """Start native Qt camera."""
        if self.camera:
            self.camera.stop()
        
        # Get selected camera
        camera_info = self.camera_combo.currentData()
        if not camera_info:
            return
        
        # Create camera
        self.camera = QCamera(camera_info)
        
        # Create capture session
        self.capture_session = QMediaCaptureSession()
        self.capture_session.setCamera(self.camera)
        self.capture_session.setVideoOutput(self.video_widget)
        
        # Set up image capture
        self.image_capture = QImageCapture(self.camera)
        self.capture_session.setImageCapture(self.image_capture)
        self.image_capture.imageCaptured.connect(self._on_native_photo_captured)
        
        # Set up media recorder
        self.media_recorder = QMediaRecorder(self.camera)
        self.capture_session.setRecorder(self.media_recorder)
        
        # Start camera
        self.camera.start()
        
        # Enable buttons
        self.btn_native_photo.setEnabled(True)
        self.btn_native_video.setEnabled(True)
        self.btn_start_camera.setText("⏹️ Stop Camera")
        
        self.status_label.setText("✓ Camera started")
    
    def _native_capture_photo(self):
        """Capture photo from native camera."""
        if self.image_capture:
            self.image_capture.capture()
    
    def _on_native_photo_captured(self, id: int, image: QImage):
        """Handle photo captured from native camera."""
        photo_path = self.temp_dir / f"photo_{int(time.time())}.jpg"
        image.save(str(photo_path), "JPEG", 95)
        
        self.status_label.setText(f"✓ Photo saved: {photo_path.name}")
        self.photo_captured.emit(str(photo_path))
        
        logger.info(f"Native photo captured: {photo_path}")
    
    def _native_toggle_recording(self):
        """Toggle native video recording."""
        if not self.media_recorder:
            return
        
        if not self.recording:
            # Start recording
            video_path = self.temp_dir / f"video_{int(time.time())}.mp4"
            self.media_recorder.setOutputLocation(QUrl.fromLocalFile(str(video_path)))
            self.media_recorder.record()
            
            self.btn_native_video.setText("⏹️ Stop Recording")
            self.recording = True
            self.status_label.setText("🔴 Recording...")
        else:
            # Stop recording
            self.media_recorder.stop()
            
            # Get file path
            video_path = self.media_recorder.actualLocation().toLocalFile()
            
            # Check size
            import os
            size_mb = os.path.getsize(video_path) / (1024 * 1024)
            
            if size_mb > 500:
                QMessageBox.warning(self, "File Too Large",
                                  f"Video is {size_mb:.1f}MB (max 500MB)")
                os.remove(video_path)
            else:
                self.status_label.setText(f"✓ Video saved: {Path(video_path).name} ({size_mb:.1f}MB)")
                self.video_captured.emit(video_path)
            
            self.btn_native_video.setText("🎥 Start Recording")
            self.recording = False
    
    def cleanup(self):
        """Cleanup resources."""
        if self.camera:
            self.camera.stop()
        
        # Clean up temp files
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
