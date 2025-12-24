from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, 
    QLineEdit, QPushButton, QLabel, QFrame, QScrollArea
)
from PySide6.QtCore import Qt, Signal, QThread
from nexus_osint.services.cerebro_service import CerebroService
import markdown

class CerebroWorker(QThread):
    finished = Signal(str)
    
    def __init__(self, service_func, *args):
        super().__init__()
        self.func = service_func
        self.args = args
        
    def run(self):
        result = self.func(*self.args)
        self.finished.emit(result)

class CerebroPanel(QWidget):
    def __init__(self, db_instance, parent=None):
        super().__init__(parent)
        self.service = CerebroService(db_instance)
        self.init_ui()
        self.current_case_id = None

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Header
        header_layout = QHBoxLayout()
        header = QLabel("✨ CEREBRO ANALYST")
        header.setStyleSheet("color: #a855f7; font-weight: bold; font-size: 14px;")
        
        self.btn_gen_report = QPushButton("📄 Generate Report")
        self.btn_gen_report.setStyleSheet("background-color: #334155; color: white; border: none; padding: 4px 8px; border-radius: 4px; font-size: 11px;")
        self.btn_gen_report.clicked.connect(self.generate_report)
        
        header_layout.addWidget(header)
        header_layout.addStretch()
        header_layout.addWidget(self.btn_gen_report)
        
        layout.addLayout(header_layout)
        
        # Chat History
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setStyleSheet("""
            QTextEdit {
                background-color: #0f172a;
                border: 1px solid #334155;
                font-family: monospace;
                padding: 10px;
            }
        """)
        layout.addWidget(self.chat_area)
        
        # Input Area
        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Ask Cerebro about this case...")
        self.input_field.returnPressed.connect(self.send_message)
        
        self.send_btn = QPushButton("➤")
        self.send_btn.setStyleSheet("background-color: #a855f7; color: white; border: none; padding: 8px;")
        self.send_btn.clicked.connect(self.send_message)
        
        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.send_btn)
        layout.addLayout(input_layout)
        
        # Initial greeting
        self.append_message("System", "Cerebro v1.0 online. Gemini 3 Integation active.")

    def set_context(self, case_id):
        self.current_case_id = case_id
        self.append_message("System", f"Context switched to Case: {case_id}")

    def send_message(self):
        text = self.input_field.text().strip()
        if not text: return
        
        self.append_message("You", text)
        self.input_field.clear()
        self.input_field.setDisabled(True)
        
        # Run in thread
        self.worker = CerebroWorker(self.service.chat_with_data, text, self.current_case_id)
        self.worker.finished.connect(self.handle_response)
        self.worker.start()

    def handle_response(self, response):
        self.append_message("Cerebro", response)
        self.input_field.setDisabled(False)
        self.input_field.setFocus()

    def append_message(self, author, text):
        is_user = author == "You"
        is_system = author == "System"
        
        # Color & Alignment Logic
        if is_user:
            bg_color = "#3b82f6" # Bright Blue
            text_color = "#ffffff"
            align = "right"
            border_radius = "15px 15px 0px 15px"
            margin_left = "50px"
            margin_right = "0px"
        elif is_system:
            bg_color = "#334155" # Slate
            text_color = "#94a3b8"
            align = "center"
            border_radius = "8px"
            margin_left = "20px"
            margin_right = "20px"
        else: # Cerebro / AI
            bg_color = "#1e293b" # Dark Slate
            text_color = "#e2e8f0"
            align = "left"
            border_radius = "15px 15px 15px 0px"
            margin_left = "0px"
            margin_right = "50px"

        # Convert Markdown to HTML
        html_text = markdown.markdown(text, extensions=['fenced_code', 'tables'])
        
        # Prepare HTML Block
        msg_html = f"""
        <div style="width: 100%; display: flex; justify-content: {align}; margin-bottom: 10px;">
            <div style="
                background-color: {bg_color}; 
                color: {text_color}; 
                padding: 10px 15px; 
                border-radius: {border_radius}; 
                margin-left: {margin_left}; 
                margin-right: {margin_right};
                max-width: 80%;
                font-family: 'Segoe UI', sans-serif;
                font-size: 13px;
                line-height: 1.4;">
                <b style="font-size: 11px; opacity: 0.8; display: block; margin-bottom: 4px;">{author}</b>
                {html_text}
            </div>
        </div>
        """
        
        self.chat_area.append(msg_html)
        # Scroll to bottom
        sb = self.chat_area.verticalScrollBar()
        sb.setValue(sb.maximum())
        
    def set_api_key(self, key):
        self.service.set_api_key(key)

    def analyze_tool_output(self, tool_output):
        """Analyzes the provided tool output."""
        self.append_message("System", "Received tool output for analysis...")
        
        # Run in thread
        self.worker = CerebroWorker(self.service.analyze_tool_output, tool_output)
        self.worker.finished.connect(self.handle_response)
        self.worker.start()

    def generate_report(self):
        """Triggers narrative generation."""
        if not self.current_case_id:
             self.append_message("System", "Error: No active case context selected.")
             return
             
        self.append_message("System", "Generating narrative report... This may take a moment.")
        self.btn_gen_report.setDisabled(True)
        
        # Run in thread
        self.worker_report = CerebroWorker(self.service.generate_narrative, self.current_case_id)
        self.worker_report.finished.connect(self.handle_report_response)
        self.worker_report.start()

    def handle_report_response(self, response):
        self.append_message("Cerebro", f"<b>CASE NARRATIVE REPORT:</b><br><br>{response}")
        self.btn_gen_report.setDisabled(False)
