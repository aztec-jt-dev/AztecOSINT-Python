import os
import subprocess
import shutil
from PySide6.QtCore import QObject, Signal

class DependencyManager(QObject):
    status_update = Signal(str)
    progress_update = Signal(int)
    finished = Signal(bool)

    def __init__(self):
        super().__init__()
        self.root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.tools_dir = os.path.join(self.root, "tools")
        os.makedirs(self.tools_dir, exist_ok=True)

    def run_checks(self):
        """Runs all dependency and system checks."""
        tasks = [
            ("System: PHP", lambda: shutil.which("php")),
            ("System: SSH", lambda: shutil.which("ssh")),
            ("System: Tesseract", lambda: shutil.which("tesseract")),
            ("Tool: Sherlock", lambda: self.check_pip("sherlock")),
            ("Tool: CamPhish", lambda: self.check_git("CamPhish", "https://github.com/techchipnet/CamPhish.git")),
            ("Tool: DaProfiler", lambda: self.check_git("DaProfiler", "https://github.com/daprofiler/DaProfiler.git")),
            ("Tool: WhatsMyName", lambda: self.check_git("whatsmyname", "https://github.com/WebBreacher/WhatsMyName.git")),
            ("Tool: Toutatis", lambda: self.check_git("toutatis", "https://github.com/megadose/toutatis.git"))
        ]

        total = len(tasks)
        for i, (name, check_func) in enumerate(tasks):
            self.status_update.emit(f"Checking {name}...")
            if not check_func():
                self.status_update.emit(f"Installing missing dependency: {name}...")
                # Note: System dependencies can't be auto-installed without sudo. 
                # We mainly handle git/pip tools.
            self.progress_update.emit(int(((i + 1) / total) * 100))

        self.finished.emit(True)

    def check_pip(self, pkg):
        return shutil.which(pkg) is not None

    def check_git(self, name, url):
        path = os.path.join(self.tools_dir, name)
        if not os.path.exists(path):
            try:
                subprocess.run(["git", "clone", url, path], check=True, capture_output=True)
                return True
            except:
                return False
        return True
