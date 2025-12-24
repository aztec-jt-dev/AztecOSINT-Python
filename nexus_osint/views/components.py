from PySide6.QtWidgets import (
    QWidget, QLabel, QHBoxLayout, QVBoxLayout, QGraphicsOpacityEffect,
    QFrame, QPushButton, QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QPoint, QEasingCurve, 
    QRect, QParallelAnimationGroup, QSize
)
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QBrush


class LoadingSpinner(QWidget):
    """Animated loading spinner with modern design."""
    
    def __init__(self, parent=None, size=20, color="#3b82f6"):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._color = color
        self.angle = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.rotate)
        self.is_spinning = False

    def rotate(self):
        self.angle = (self.angle + 15) % 360
        self.update()

    def start(self):
        self.is_spinning = True
        self.timer.start(30)
        self.show()

    def stop(self):
        self.is_spinning = False
        self.timer.stop()
        self.hide()

    def paintEvent(self, event):
        if not self.is_spinning:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self.angle)
        
        pen = QPen(QColor(self._color))
        pen.setWidth(2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        
        radius = min(self.width(), self.height()) // 2 - 2
        painter.drawArc(-radius, -radius, radius * 2, radius * 2, 0 * 16, 270 * 16)


class ToastNotification(QWidget):
    """Modern toast notification with smooth animations."""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.SubWindow)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.container = QFrame()
        self.container_layout = QHBoxLayout(self.container)
        self.container_layout.setContentsMargins(16, 12, 16, 12)
        
        self.icon_label = QLabel("✓")
        self.icon_label.setStyleSheet("font-size: 16px; background: transparent;")
        self.container_layout.addWidget(self.icon_label)
        
        self.label = QLabel()
        self.label.setStyleSheet("background: transparent; font-weight: 500;")
        self.container_layout.addWidget(self.label)
        
        self.layout.addWidget(self.container)
        
        # Animation
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.anim = QPropertyAnimation(self.opacity_effect, b"opacity")
        
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.fade_out)
        
        self.hide()

    def show_message(self, message, duration=3000, is_error=False):
        if is_error:
            self.icon_label.setText("✕")
            self.container.setStyleSheet("""
                QFrame {
                    background-color: #7f1d1d; 
                    color: #fecaca; 
                    border-radius: 8px;
                    border: 1px solid #991b1b;
                }
            """)
            self.label.setStyleSheet("color: #fecaca; background: transparent; font-weight: 500;")
        else:
            self.icon_label.setText("✓")
            self.container.setStyleSheet("""
                QFrame {
                    background-color: #14532d; 
                    color: #bbf7d0; 
                    border-radius: 8px;
                    border: 1px solid #166534;
                }
            """)
            self.label.setStyleSheet("color: #bbf7d0; background: transparent; font-weight: 500;")

        self.label.setText(message)
        self.adjustSize()
        
        # Center horizontally, near bottom
        if self.parent():
            p_rect = self.parent().rect()
            self.move(p_rect.center().x() - self.width() // 2, p_rect.bottom() - 80)
            
        self.opacity_effect.setOpacity(0)
        self.show()
        self.raise_()
        
        # Fade In
        self.anim.stop()
        self.anim.setDuration(200)
        self.anim.setStartValue(0)
        self.anim.setEndValue(1)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.start()
        
        self.timer.start(duration)

    def fade_out(self):
        self.anim.stop()
        self.anim.setDuration(400)
        self.anim.setStartValue(1)
        self.anim.setEndValue(0)
        self.anim.setEasingCurve(QEasingCurve.InCubic)
        self.anim.finished.connect(self.hide)
        self.anim.start()


class GlassCard(QFrame):
    """Glassmorphism-inspired card component."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame {
                background-color: rgba(30, 41, 59, 0.7);
                border: 1px solid rgba(71, 85, 105, 0.5);
                border-radius: 12px;
            }
        """)
        
        # Add subtle shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setXOffset(0)
        shadow.setYOffset(4)
        shadow.setColor(QColor(0, 0, 0, 40))
        self.setGraphicsEffect(shadow)


class StatusBadge(QLabel):
    """Color-coded status badge."""
    
    COLORS = {
        "success": ("#14532d", "#22c55e", "#dcfce7"),
        "warning": ("#713f12", "#eab308", "#fef9c3"),
        "error": ("#7f1d1d", "#ef4444", "#fee2e2"),
        "info": ("#1e3a5f", "#3b82f6", "#dbeafe"),
        "neutral": ("#1e293b", "#64748b", "#f1f5f9"),
    }
    
    def __init__(self, text="", variant="neutral", parent=None):
        super().__init__(text, parent)
        self.set_variant(variant)
        
    def set_variant(self, variant):
        bg, border, text = self.COLORS.get(variant, self.COLORS["neutral"])
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
                font-weight: 600;
            }}
        """)


class SectionHeader(QWidget):
    """Styled section header with title and optional action."""
    
    def __init__(self, title, action_text=None, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 18px;
            font-weight: 700;
            color: #f8fafc;
            letter-spacing: -0.5px;
        """)
        layout.addWidget(title_label)
        layout.addStretch()
        
        if action_text:
            action_btn = QPushButton(action_text)
            action_btn.setCursor(Qt.PointingHandCursor)
            action_btn.setStyleSheet("""
                QPushButton {
                    background-color: #3b82f6;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-weight: 600;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background-color: #2563eb;
                }
                QPushButton:pressed {
                    background-color: #1d4ed8;
                }
            """)
            self.action_button = action_btn
            layout.addWidget(action_btn)


class EmptyState(QWidget):
    """Visual placeholder for empty views."""
    
    def __init__(self, icon="📭", title="No Data", message="", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(8)
        
        icon_label = QLabel(icon)
        icon_label.setStyleSheet("font-size: 48px; background: transparent;")
        icon_label.setAlignment(Qt.AlignCenter)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            font-size: 16px;
            font-weight: 600;
            color: #94a3b8;
            background: transparent;
        """)
        title_label.setAlignment(Qt.AlignCenter)
        
        msg_label = QLabel(message)
        msg_label.setStyleSheet("""
            font-size: 13px;
            color: #64748b;
            background: transparent;
        """)
        msg_label.setAlignment(Qt.AlignCenter)
        msg_label.setWordWrap(True)
        
        layout.addWidget(icon_label)
        layout.addWidget(title_label)
        if message:
            layout.addWidget(msg_label)
