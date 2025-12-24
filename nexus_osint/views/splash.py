from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar, QGraphicsOpacityEffect
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer
from PySide6.QtGui import QFont


class InitializationSplash(QWidget):
    """Modern splash screen with animated branding."""
    
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setFixedSize(480, 280)
        self.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #020617, stop:0.5 #0f172a, stop:1 #1e293b);
                border: 1px solid #334155;
                border-radius: 16px;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)
        
        # Logo Icon
        self.logo = QLabel("🔮")
        self.logo.setStyleSheet("font-size: 48px; background: transparent;")
        self.logo.setAlignment(Qt.AlignCenter)
        
        # Title
        self.title = QLabel("NEXUS OSINT")
        self.title.setStyleSheet("""
            font-size: 28px;
            font-weight: 800;
            color: #f8fafc;
            letter-spacing: 4px;
            background: transparent;
        """)
        self.title.setAlignment(Qt.AlignCenter)
        
        # Tagline
        self.tagline = QLabel("Intelligence Dashboard")
        self.tagline.setStyleSheet("""
            font-size: 12px;
            color: #64748b;
            letter-spacing: 2px;
            background: transparent;
        """)
        self.tagline.setAlignment(Qt.AlignCenter)
        
        layout.addStretch()
        layout.addWidget(self.logo)
        layout.addWidget(self.title)
        layout.addWidget(self.tagline)
        layout.addStretch()
        
        # Status
        self.status = QLabel("Initializing...")
        self.status.setStyleSheet("""
            font-size: 11px;
            color: #94a3b8;
            background: transparent;
        """)
        self.status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status)
        
        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setFixedHeight(4)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("""
            QProgressBar {
                background: #1e293b;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3b82f6, stop:1 #8b5cf6);
                border-radius: 2px;
            }
        """)
        layout.addWidget(self.progress)
        
        # Fade-in animation
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0)
        
        self.fade_anim = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_anim.setDuration(500)
        self.fade_anim.setStartValue(0)
        self.fade_anim.setEndValue(1)
        self.fade_anim.setEasingCurve(QEasingCurve.OutCubic)

    def showEvent(self, event):
        super().showEvent(event)
        # Center on screen
        screen = self.screen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)
        # Start fade-in
        self.fade_anim.start()

    def update_status(self, text):
        self.status.setText(text)

    def update_progress(self, val):
        self.progress.setValue(val)
        
    def fade_out(self, callback=None):
        """Fade out and optionally call callback when done."""
        self.fade_anim.stop()
        self.fade_anim.setStartValue(1)
        self.fade_anim.setEndValue(0)
        if callback:
            self.fade_anim.finished.connect(callback)
        self.fade_anim.start()
