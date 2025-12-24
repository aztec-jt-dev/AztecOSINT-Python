"""
Web Triage Panel - OSINT-focused web browser with image extraction and analysis.

Features:
- Custom context menu for images
- "Send to Digital Twin Builder" action
- "Reverse Search All" (Yandex, Google Lens, PimEyes)
- Image URL extraction
- Direct pipeline integration
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                               QPushButton, QMenu, QToolBar, QLabel, QProgressBar)
from PySide6.QtCore import Qt, Signal, QUrl, QPoint
from PySide6.QtGui import QAction, QContextMenuEvent
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class WebTriagePage(QWebEnginePage):
    """Custom page to intercept context menu requests."""
    
    image_context_requested = Signal(str, QPoint)  # image_url, position
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.last_context_url = None
    
    def contextMenuEvent(self, event: QContextMenuEvent):
        """Override context menu to capture image URL."""
        # Get element at cursor position
        hit_test = self.view().page().runJavaScript(
            f"""
            (function() {{
                var elem = document.elementFromPoint({event.pos().x()}, {event.pos().y()});
                if (elem && elem.tagName === 'IMG') {{
                    return {{
                        'url': elem.src,
                        'alt': elem.alt,
                        'width': elem.naturalWidth,
                        'height': elem.naturalHeight
                    }};
                }}
                return null;
            }})();
            """
        )
        
        # Don't show default context menu
        event.accept()


class WebTriagePanel(QWidget):
    """
    OSINT-focused web browser with image triage capabilities.
    
    Features:
    - Right-click on images for reverse search
    - Send to Digital Twin Builder
    - Extract and analyze images
    
    Signals:
        image_to_twin: Emitted with image URL for 3D pipeline
        reverse_search_requested: Emitted with image URL for multi-engine search
    """
    
    image_to_twin = Signal(str)  # image_url
    reverse_search_requested = Signal(str)  # image_url
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_image_url = None
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Toolbar
        toolbar = self._create_toolbar()
        layout.addWidget(toolbar)
        
        # Web view
        self.web_view = QWebEngineView()
        self.web_page = WebTriagePage(self.web_view)
        self.web_view.setPage(self.web_page)
        
        # Enable context menu on images
        self.web_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.web_view.customContextMenuRequested.connect(self._show_image_context_menu)
        
        layout.addWidget(self.web_view)
        
        # Status bar
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(10, 5, 10, 5)
        
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(150)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #1e293b;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 3px;
            }
        """)
        self.progress_bar.setVisible(False)
        status_layout.addWidget(self.progress_bar)
        
        layout.addLayout(status_layout)
        
        # Load default page
        self.web_view.setUrl(QUrl("about:blank"))
    
    def _create_toolbar(self) -> QToolBar:
        """Create navigation toolbar."""
        toolbar = QToolBar()
        toolbar.setStyleSheet("""
            QToolBar {
                background-color: #1e293b;
                border-bottom: 1px solid #334155;
                padding: 5px;
                spacing: 5px;
            }
            QPushButton {
                background-color: #334155;
                color: white;
                border: none;
                padding: 6px 12px;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
            QLineEdit {
                background-color: #0f172a;
                color: white;
                border: 1px solid #334155;
                padding: 6px 12px;
                border-radius: 4px;
            }
        """)
        
        # Back button
        self.btn_back = QPushButton("←")
        self.btn_back.setFixedSize(32, 32)
        self.btn_back.clicked.connect(self.web_view.back)
        toolbar.addWidget(self.btn_back)
        
        # Forward button
        self.btn_forward = QPushButton("→")
        self.btn_forward.setFixedSize(32, 32)
        self.btn_forward.clicked.connect(self.web_view.forward)
        toolbar.addWidget(self.btn_forward)
        
        # Reload button
        self.btn_reload = QPushButton("⟳")
        self.btn_reload.setFixedSize(32, 32)
        self.btn_reload.clicked.connect(self.web_view.reload)
        toolbar.addWidget(self.btn_reload)
        
        # URL bar
        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("Enter URL or search term...")
        self.url_bar.returnPressed.connect(self._navigate_to_url)
        toolbar.addWidget(self.url_bar)
        
        # Connect signals
        self.web_view.urlChanged.connect(lambda url: self.url_bar.setText(url.toString()))
        self.web_view.loadStarted.connect(self._on_load_started)
        self.web_view.loadProgress.connect(self._on_load_progress)
        self.web_view.loadFinished.connect(self._on_load_finished)
        
        return toolbar
    
    def _navigate_to_url(self):
        """Navigate to URL or search."""
        text = self.url_bar.text().strip()
        
        if not text:
            return
        
        # Check if it's a URL or search term
        if text.startswith('http://') or text.startswith('https://'):
            url = QUrl(text)
        elif '.' in text and ' ' not in text:
            url = QUrl('https://' + text)
        else:
            # Search with DuckDuckGo
            url = QUrl(f'https://duckduckgo.com/?q={text}')
        
        self.web_view.setUrl(url)
    
    def _show_image_context_menu(self, position: QPoint):
        """Show custom context menu for images."""
        # Get element at position using JavaScript
        js_code = f"""
        (function() {{
            var elem = document.elementFromPoint({position.x()}, {position.y()});
            if (elem && elem.tagName === 'IMG') {{
                return {{
                    'url': elem.src,
                    'alt': elem.alt || '',
                    'width': elem.naturalWidth,
                    'height': elem.naturalHeight
                }};
            }}
            return null;
        }})();
        """
        
        def handle_result(result):
            if result and isinstance(result, dict):
                self.current_image_url = result.get('url')
                
                # Create context menu
                menu = QMenu(self)
                menu.setStyleSheet("""
                    QMenu {
                        background-color: #1e293b;
                        color: white;
                        border: 1px solid #334155;
                        padding: 5px;
                    }
                    QMenu::item {
                        padding: 8px 20px;
                        border-radius: 4px;
                    }
                    QMenu::item:selected {
                        background-color: #3b82f6;
                    }
                """)
                
                # Add actions
                action_twin = QAction("🎭 Send to Digital Twin Builder", self)
                action_twin.triggered.connect(self._send_to_twin)
                menu.addAction(action_twin)
                
                menu.addSeparator()
                
                action_reverse = QAction("🔍 Reverse Search All Engines", self)
                action_reverse.triggered.connect(self._reverse_search_all)
                menu.addAction(action_reverse)
                
                action_yandex = QAction("🔍 Yandex Images", self)
                action_yandex.triggered.connect(lambda: self._reverse_search_single('yandex'))
                menu.addAction(action_yandex)
                
                action_google = QAction("🔍 Google Lens", self)
                action_google.triggered.connect(lambda: self._reverse_search_single('google'))
                menu.addAction(action_google)
                
                action_pimeyes = QAction("🔍 PimEyes", self)
                action_pimeyes.triggered.connect(lambda: self._reverse_search_single('pimeyes'))
                menu.addAction(action_pimeyes)
                
                menu.addSeparator()
                
                action_download = QAction("💾 Download Image", self)
                action_download.triggered.connect(self._download_image)
                menu.addAction(action_download)
                
                action_copy = QAction("📋 Copy Image URL", self)
                action_copy.triggered.connect(self._copy_image_url)
                menu.addAction(action_copy)
                
                # Show menu at cursor position
                menu.exec(self.web_view.mapToGlobal(position))
        
        self.web_view.page().runJavaScript(js_code, handle_result)
    
    def _send_to_twin(self):
        """Send image to Digital Twin Builder."""
        if self.current_image_url:
            self.status_label.setText(f"📸 Sending to Digital Twin Builder...")
            self.image_to_twin.emit(self.current_image_url)
            logger.info(f"Image sent to twin: {self.current_image_url}")
    
    def _reverse_search_all(self):
        """Trigger reverse search on all engines."""
        if self.current_image_url:
            self.status_label.setText("🔍 Starting reverse search on all engines...")
            self.reverse_search_requested.emit(self.current_image_url)
            logger.info(f"Reverse search requested: {self.current_image_url}")
    
    def _reverse_search_single(self, engine: str):
        """Open reverse image search in specific engine."""
        if not self.current_image_url:
            return
        
        url = None
        
        if engine == 'yandex':
            url = f"https://yandex.com/images/search?rpt=imageview&url={self.current_image_url}"
        elif engine == 'google':
            url = f"https://lens.google.com/uploadbyurl?url={self.current_image_url}"
        elif engine == 'pimeyes':
            url = "https://pimeyes.com/en"
            # PimEyes requires manual upload
        
        if url:
            self.web_view.setUrl(QUrl(url))
            self.status_label.setText(f"🔍 Opening {engine.title()} reverse search...")
    
    def _download_image(self):
        """Download current image."""
        if self.current_image_url:
            # Trigger download
            self.web_view.page().download(QUrl(self.current_image_url))
            self.status_label.setText(f"💾 Downloading image...")
    
    def _copy_image_url(self):
        """Copy image URL to clipboard."""
        if self.current_image_url:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(self.current_image_url)
            self.status_label.setText("📋 Image URL copied to clipboard")
    
    def _on_load_started(self):
        """Handle page load started."""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Loading...")
    
    def _on_load_progress(self, progress: int):
        """Handle load progress."""
        self.progress_bar.setValue(progress)
    
    def _on_load_finished(self, success: bool):
        """Handle page load finished."""
        self.progress_bar.setVisible(False)
        
        if success:
            self.status_label.setText("Ready")
        else:
            self.status_label.setText("❌ Failed to load page")
    
    def navigate_to(self, url: str):
        """Navigate to a specific URL."""
        self.web_view.setUrl(QUrl(url))
