"""
3D Twin Viewer - Three.js-based 3D model viewer integrated with Qt.

Displays reconstructed 3D facial models with real-time refinement capabilities.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel, QComboBox
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtCore import Qt, Signal, Slot, QObject, QUrl
from pathlib import Path
import json
import logging

logger = logging.getLogger(__name__)


class TwinViewerBridge(QObject):
    """Qt-JavaScript bridge for communicating with Three.js viewer."""
    
    # Signals to JavaScript
    load_model_signal = Signal(str, str)  # model_url, texture_url
    set_rotation_signal = Signal(float, float, float)  # x, y, z
    set_lighting_signal = Signal(str)  # preset name
    apply_age_texture_signal = Signal(str)  # texture_url
    
    # Signals from JavaScript
    model_loaded = Signal()
    model_load_error = Signal(str)
    screenshot_ready = Signal(str)  # base64 image data
    
    @Slot(str)
    def on_model_loaded(self):
        """Called from JavaScript when model loads successfully."""
        self.model_loaded.emit()
        logger.info("3D model loaded successfully")
    
    @Slot(str)
    def on_model_error(self, error: str):
        """Called from JavaScript on model load error."""
        self.model_load_error.emit(error)
        logger.error(f"3D model load error: {error}")
    
    @Slot(str)
    def on_screenshot(self, data: str):
        """Called from JavaScript with screenshot data."""
        self.screenshot_ready.emit(data)
        logger.info("Screenshot captured")


class TwinViewer(QWidget):
    """
    3D Digital Twin Viewer widget.
    
    Features:
    - Three.js-based 3D rendering
    - Interactive camera controls (orbit, zoom, pan)
    - PBR material rendering
    - Real-time texture swapping (age progression)
    - Screenshot export
    - Lighting presets
    """
    
    model_loaded = Signal(str)  # snapshot_id
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_snapshot_id = None
        self.age_mode = 0  # 0 = current, 5 = +5 years, 10 = +10 years
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI layout."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Control Panel
        controls = self._create_control_panel()
        layout.addWidget(controls)
        
        # 3D Viewer (WebEngine with Three.js)
        self.web_view = QWebEngineView()
        self.web_view.setMinimumHeight(500)
        
        # Set up Qt-JavaScript bridge
        self.bridge = TwinViewerBridge()
        self.channel = QWebChannel()
        self.channel.registerObject("qtBridge", self.bridge)
        self.web_view.page().setWebChannel(self.channel)
        
        # Connect bridge signals
        self.bridge.model_loaded.connect(self._on_model_loaded)
        self.bridge.model_load_error.connect(self._on_model_error)
        
        # Load the Three.js viewer HTML
        self._load_viewer_html()
        
        layout.addWidget(self.web_view)
    
    def _create_control_panel(self) -> QWidget:
        """Create the viewer control panel."""
        panel = QWidget()
        panel.setStyleSheet("""
            QWidget {
                background-color: #1e293b;
                border-radius: 8px;
                padding: 10px;
            }
            QPushButton {
                background-color: #334155;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
            }
            QComboBox {
                background-color: #334155;
                color: white;
                border: 1px solid #475569;
                padding: 4px 8px;
                border-radius: 4px;
            }
        """)
        
        layout = QHBoxLayout(panel)
        
        # Lighting preset
        layout.addWidget(QLabel("Lighting:"))
        self.lighting_combo = QComboBox()
        self.lighting_combo.addItems(["Studio", "Outdoor", "Dramatic", "Forensic"])
        self.lighting_combo.currentTextChanged.connect(self._on_lighting_changed)
        layout.addWidget(self.lighting_combo)
        
        layout.addSpacing(20)
        
        # Age progression toggle
        layout.addWidget(QLabel("Age:"))
        self.age_combo = QComboBox()
        self.age_combo.addItems(["Current", "+5 Years", "+10 Years"])
        self.age_combo.currentIndexChanged.connect(self._on_age_changed)
        layout.addWidget(self.age_combo)
        
        layout.addSpacing(20)
        
        # Action buttons
        self.btn_reset_view = QPushButton("Reset View")
        self.btn_reset_view.clicked.connect(self._reset_camera)
        layout.addWidget(self.btn_reset_view)
        
        self.btn_screenshot = QPushButton("📸 Screenshot")
        self.btn_screenshot.clicked.connect(self._capture_screenshot)
        layout.addWidget(self.btn_screenshot)
        
        self.btn_export = QPushButton("💾 Export OBJ")
        self.btn_export.clicked.connect(self._export_model)
        layout.addWidget(self.btn_export)
        
        layout.addStretch()
        
        return panel
    
    def _load_viewer_html(self):
        """Load the Three.js viewer HTML."""
        # Get the path to the HTML file
        html_path = Path(__file__).parent.parent.parent / "assets" / "twin_viewer.html"
        
        if html_path.exists():
            self.web_view.setUrl(QUrl.fromLocalFile(str(html_path)))
        else:
            # Create inline HTML if file doesn't exist
            html = self._generate_viewer_html()
            self.web_view.setHtml(html, QUrl.fromLocalFile(str(Path(__file__).parent)))
    
    def _generate_viewer_html(self) -> str:
        """Generate the Three.js viewer HTML."""
        return """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Digital Twin Viewer</title>
    <style>
        body {
            margin: 0;
            overflow: hidden;
            background: #0f172a;
        }
        #viewer {
            width: 100%;
            height: 100vh;
        }
        #loading {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            color: #38bdf8;
            font-family: 'Segoe UI', sans-serif;
            font-size: 18px;
            text-align: center;
        }
        .spinner {
            border: 4px solid #1e293b;
            border-top: 4px solid #38bdf8;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 1s linear infinite;
            margin: 20px auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
    </style>
</head>
<body>
    <div id="viewer"></div>
    <div id="loading">
        <div class="spinner"></div>
        <div>Loading 3D Model...</div>
    </div>
    
    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/OBJLoader.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js"></script>
    <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
    
    <script>
        // Global variables
        let scene, camera, renderer, controls, model, qtBridge;
        const container = document.getElementById('viewer');
        const loading = document.getElementById('loading');
        
        // Initialize Qt Web Channel
        new QWebChannel(qt.webChannelTransport, function(channel) {
            qtBridge = channel.objects.qtBridge;
            console.log('Qt Bridge connected');
            init();
        });
        
        function init() {
            // Scene
            scene = new THREE.Scene();
            scene.background = new THREE.Color(0x0f172a);
            
            // Camera
            camera = new THREE.PerspectiveCamera(45, container.clientWidth / container.clientHeight, 0.1, 1000);
            camera.position.set(0, 0, 3);
            
            // Renderer
            renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
            renderer.setSize(container.clientWidth, container.clientHeight);
            renderer.setPixelRatio(window.devicePixelRatio);
            renderer.shadowMap.enabled = true;
            container.appendChild(renderer.domElement);
            
            // Controls
            controls = new THREE.OrbitControls(camera, renderer.domElement);
            controls.enableDamping = true;
            controls.dampingFactor = 0.05;
            controls.minDistance = 1;
            controls.maxDistance = 10;
            
            // Lighting setup (Studio preset)
            setupLighting('Studio');
            
            // Grid helper (optional)
            const gridHelper = new THREE.GridHelper(10, 10, 0x334155, 0x1e293b);
            gridHelper.position.y = -1;
            scene.add(gridHelper);
            
            // Handle window resize
            window.addEventListener('resize', onWindowResize);
            
            // Animation loop
            animate();
            
            loading.style.display = 'none';
        }
        
        function setupLighting(preset) {
            // Remove existing lights
            scene.children = scene.children.filter(child => !(child instanceof THREE.Light));
            
            switch(preset) {
                case 'Studio':
                    const keyLight = new THREE.DirectionalLight(0xffffff, 1.0);
                    keyLight.position.set(5, 5, 5);
                    scene.add(keyLight);
                    
                    const fillLight = new THREE.DirectionalLight(0xffffff, 0.4);
                    fillLight.position.set(-5, 0, -5);
                    scene.add(fillLight);
                    
                    const ambientLight = new THREE.AmbientLight(0x404040, 0.5);
                    scene.add(ambientLight);
                    break;
                    
                case 'Outdoor':
                    const sunLight = new THREE.DirectionalLight(0xffffed, 1.2);
                    sunLight.position.set(10, 10, 5);
                    scene.add(sunLight);
                    
                    const skyLight = new THREE.AmbientLight(0x87ceeb, 0.6);
                    scene.add(skyLight);
                    break;
                    
                case 'Dramatic':
                    const spot = new THREE.SpotLight(0xffffff, 1.5);
                    spot.position.set(0, 5, 0);
                    spot.angle = Math.PI / 4;
                    spot.penumbra = 0.3;
                    scene.add(spot);
                    
                    const rim = new THREE.DirectionalLight(0x4488ff, 0.8);
                    rim.position.set(-5, 2, -5);
                    scene.add(rim);
                    break;
                    
                case 'Forensic':
                    const front = new THREE.DirectionalLight(0xffffff, 1.0);
                    front.position.set(0, 0, 5);
                    scene.add(front);
                    
                    const top = new THREE.DirectionalLight(0xffffff, 0.5);
                    top.position.set(0, 5, 0);
                    scene.add(top);
                    
                    const flatAmbient = new THREE.AmbientLight(0xffffff, 0.8);
                    scene.add(flatAmbient);
                    break;
            }
        }
        
        function loadModel(modelUrl, textureUrl) {
            loading.style.display = 'block';
            
            // Remove existing model
            if (model) {
                scene.remove(model);
            }
            
            const loader = new THREE.OBJLoader();
            
            loader.load(
                modelUrl,
                function(obj) {
                    model = obj;
                    
                    // Apply texture if provided
                    if (textureUrl) {
                        const textureLoader = new THREE.TextureLoader();
                        textureLoader.load(textureUrl, function(texture) {
                            model.traverse(function(child) {
                                if (child instanceof THREE.Mesh) {
                                    child.material.map = texture;
                                    child.material.needsUpdate = true;
                                }
                            });
                        });
                    }
                    
                    // Center the model
                    const box = new THREE.Box3().setFromObject(model);
                    const center = box.getCenter(new THREE.Vector3());
                    model.position.sub(center);
                    
                    // Scale to unit size
                    const size = box.getSize(new THREE.Vector3());
                    const maxDim = Math.max(size.x, size.y, size.z);
                    model.scale.multiplyScalar(2 / maxDim);
                    
                    scene.add(model);
                    loading.style.display = 'none';
                    
                    if (qtBridge) {
                        qtBridge.on_model_loaded();
                    }
                },
                function(xhr) {
                    console.log((xhr.loaded / xhr.total * 100) + '% loaded');
                },
                function(error) {
                    console.error('Model load error:', error);
                    loading.style.display = 'none';
                    if (qtBridge) {
                        qtBridge.on_model_error(error.toString());
                    }
                }
            );
        }
        
        function captureScreenshot() {
            renderer.render(scene, camera);
            const dataURL = renderer.domElement.toDataURL('image/png');
            if (qtBridge) {
                qtBridge.on_screenshot(dataURL);
            }
        }
        
        function resetCamera() {
            camera.position.set(0, 0, 3);
            controls.reset();
        }
        
        function onWindowResize() {
            camera.aspect = container.clientWidth / container.clientHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(container.clientWidth, container.clientHeight);
        }
        
        function animate() {
            requestAnimationFrame(animate);
            controls.update();
            renderer.render(scene, camera);
        }
        
        // Expose functions to Qt
        window.loadModel = loadModel;
        window.setupLighting = setupLighting;
        window.captureScreenshot = captureScreenshot;
        window.resetCamera = resetCamera;
    </script>
</body>
</html>"""
    
    def load_snapshot(self, snapshot_id: str, model_url: str, texture_url: str = ""):
        """
        Load a 3D snapshot into the viewer.
        
        Args:
            snapshot_id: Snapshot identifier
            model_url: URL/path to .OBJ or .GLB file
            texture_url: URL/path to texture image
        """
        self.current_snapshot_id = snapshot_id
        self.age_mode = 0
        self.age_combo.setCurrentIndex(0)
        
        # Call JavaScript function
        self.web_view.page().runJavaScript(f"loadModel('{model_url}', '{texture_url}')")
        
        logger.info(f"Loading snapshot: {snapshot_id}")
    
    def _on_lighting_changed(self, preset: str):
        """Handle lighting preset change."""
        self.web_view.page().runJavaScript(f"setupLighting('{preset}')")
    
    def _on_age_changed(self, index: int):
        """Handle age progression mode change."""
        self.age_mode = [0, 5, 10][index]
        
        if self.age_mode > 0:
            # TODO: Load aged texture from MongoDB
            logger.info(f"Age mode: +{self.age_mode} years")
            # self.web_view.page().runJavaScript(f"applyTexture('{aged_texture_url}')")
    
    def _reset_camera(self):
        """Reset camera to default position."""
        self.web_view.page().runJavaScript("resetCamera()")
    
    def _capture_screenshot(self):
        """Capture screenshot of current 3D view."""
        self.web_view.page().runJavaScript("captureScreenshot()")
    
    def _export_model(self):
        """Export 3D model as OBJ file."""
        # TODO: Implement GridFS download
        logger.info("Export model requested")
    
    def _on_model_loaded(self):
        """Handle successful model load."""
        if self.current_snapshot_id:
            self.model_loaded.emit(self.current_snapshot_id)
    
    def _on_model_error(self, error: str):
        """Handle model load error."""
        logger.error(f"Model load failed: {error}")
        # TODO: Show error toast
