# toolbox_panel.py
"""Toolbox panel for NexusOSINT.

This widget replaces the large inline implementation that lived in
`MainWindow.init_toolbox_ui`.  It provides:

* A left pane with target input, category filter, tool list and an SSH
  launch section.
* A right pane with the HelperPanel and CerebroPanel.
* Signal `request_tool_execution` compatible with the existing MainWindow
  signature.

All UI construction is encapsulated here, making `MainWindow` much
smaller and easier to test.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import List

from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QScrollArea,
    QGroupBox,
    QPushButton,
    QTabWidget,
)
from PySide6.QtCore import Signal, Qt

from nexus_osint.views.helper_panel import HelperPanel
from nexus_osint.views.cerebro_panel import CerebroPanel
from nexus_osint.core.plugin import get_registry
from nexus_osint.services.config import ConfigService
from nexus_osint.models.database import OSINTDatabase


def _default_terminal() -> List[str] | None:
    """Return a command list for the system's default terminal.

    The function checks a handful of common terminal binaries and returns the
    first one that exists.  If none are found, ``None`` is returned and the
    caller should fall back to a simple ``ssh`` subprocess.
    """
    candidates = [
        "x-terminal-emulator",
        "gnome-terminal",
        "konsole",
        "xfce4-terminal",
        "lxterminal",
        "mate-terminal",
    ]
    for cmd in candidates:
        path = shutil.which(cmd)
        if path:
            return [path, "-e"]
    return None


class ToolboxPanel(QWidget):
    """Composite widget used by :class:`MainWindow`.

    It emits ``request_tool_execution`` with the same signature as the
    original ``MainWindow`` signal (tool name, target, JSON config string).
    """

    request_tool_execution = Signal(str, str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._setup_ui()

    # ---------------------------------------------------------------------
    # UI construction helpers
    # ---------------------------------------------------------------------
    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        # LEFT panel – tool list, target input, category filter, SSH launch
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Target input
        self.tool_target_input = QLineEdit()
        self.tool_target_input.setPlaceholderText("Target...")
        left_layout.addWidget(QLabel("TARGET CONTEXT:"))
        left_layout.addWidget(self.tool_target_input)

        # Category filter
        self.cat_filter = QComboBox()
        self.cat_filter.addItems([
            "All Tools",
            "Individual",
            "Social Media",
            "Infrastructure",
            "Email",
            "Phone",
        ])
        self.cat_filter.currentTextChanged.connect(self.filter_tools)
        left_layout.addWidget(QLabel("CATEGORY:"))
        left_layout.addWidget(self.cat_filter)

        # Tool scroll area
        self.tool_scroll = QScrollArea()
        self.tool_scroll.setWidgetResizable(True)
        self.tool_container = QWidget()
        self.tool_list_layout = QVBoxLayout(self.tool_container)
        self.tool_list_layout.addStretch()
        self.tool_scroll.setWidget(self.tool_container)
        left_layout.addWidget(self.tool_scroll)

        # SSH launch section
        self._add_ssh_section(left_layout)

        layout.addWidget(left_panel)

        # RIGHT panel – Helper & Cerebro tabs
        right_panel = QTabWidget()
        self.helper_panel = HelperPanel()
        self.helper_panel.run_tool_requested.connect(self.on_helper_run_tool)
        self.cerebro_panel = self._create_cerebro_panel()
        right_panel.addTab(self.helper_panel, "Tool Helper")
        right_panel.addTab(self.cerebro_panel, "Cerebro AI")
        layout.addWidget(right_panel)

        # Populate tools from the registry
        self.registry = get_registry()
        self.filter_tools("All Tools")

    # ---------------------------------------------------------------------
    # SSH helpers
    # ---------------------------------------------------------------------
    def _add_ssh_section(self, parent_layout: QVBoxLayout) -> None:
        """Add the SSH launch UI to *parent_layout*.

        The list of SSH targets is loaded from ``~/.ssh/config`` if present;
        otherwise a small placeholder list is used.
        """
        ssh_group = QGroupBox("SSH Launch")
        ssh_layout = QVBoxLayout(ssh_group)

        self.ssh_combo = QComboBox()
        self.ssh_combo.addItems(self._load_ssh_targets())
        ssh_layout.addWidget(QLabel("Select SSH Target:"))
        ssh_layout.addWidget(self.ssh_combo)

        self.ssh_launch_btn = QPushButton("Launch SSH (Kitty)")
        self.ssh_launch_btn.clicked.connect(self.launch_ssh)
        ssh_layout.addWidget(self.ssh_launch_btn)

        parent_layout.addWidget(ssh_group)

    def _load_ssh_targets(self) -> List[str]:
        """Parse ``~/.ssh/config`` for ``Host`` entries.

        Returns a list of host identifiers.  If the file cannot be read or no
        hosts are found, a fallback list is returned.
        """
        config_path = Path.home() / ".ssh" / "config"
        if not config_path.is_file():
            return ["localhost", "user@remote1", "user@remote2"]
        hosts: List[str] = []
        try:
            with config_path.open() as f:
                for line in f:
                    line = line.strip()
                    if line.lower().startswith("host "):
                        parts = line.split()
                        if len(parts) > 1:
                            hosts.append(parts[1])
        except Exception:
            # On any parsing error fall back to placeholders
            return ["localhost", "user@remote1", "user@remote2"]
        return hosts if hosts else ["localhost"]

    def launch_ssh(self) -> None:
        """Launch an SSH session using Kitty if available.

        The method first tries to locate the ``kitty`` binary.  If found, a new
        Kitty tab is opened with the command ``ssh <target>``.  If Kitty is not
        present, the system's default terminal is used as a fallback.
        """
        target = self.ssh_combo.currentText().strip()
        if not target:
            self._show_toast("No SSH target selected", error=True)
            return
        kitty_path = shutil.which("kitty")
        title = f"SSH: {target}"
        cwd = os.getcwd()
        if kitty_path:
            cmd = [
                kitty_path,
                "@",
                "launch",
                "--type=tab",
                f"--tab-title={title}",
                "--hold",
                f"--cwd={cwd}",
                "ssh",
                target,
            ]
            try:
                subprocess.Popen(cmd)
                self._show_toast(f"Launched SSH to {target} in Kitty")
            except Exception as e:
                self._show_toast(f"Failed to launch Kitty SSH: {e}", error=True)
        else:
            term_cmd = _default_terminal()
            if term_cmd:
                # e.g. ["gnome-terminal", "-e"] + ["ssh", target]
                try:
                    subprocess.Popen(term_cmd + ["ssh", target])
                    self._show_toast(f"Launched SSH to {target}")
                except Exception as e:
                    self._show_toast(f"Failed to launch SSH: {e}", error=True)
            else:
                # Last resort: plain ssh (will inherit the current terminal)
                try:
                    subprocess.Popen(["ssh", target])
                    self._show_toast(f"Launched SSH to {target}")
                except Exception as e:
                    self._show_toast(f"Failed to launch SSH: {e}", error=True)

    def _show_toast(self, message: str, error: bool = False) -> None:
        """Utility to display a toast via the parent ``MainWindow``.

        ``parent()`` is expected to be a ``MainWindow`` instance that provides
        ``show_toast``.
        """
        parent = self.parent()
        if hasattr(parent, "show_toast"):
            parent.show_toast(message, is_error=error)

    # ---------------------------------------------------------------------
    # Tool handling
    # ---------------------------------------------------------------------
    def filter_tools(self, cat: str) -> None:
        """Refresh the tool list based on the selected *cat*.

        ``cat`` can be one of the entries added to ``self.cat_filter`` or
        ``"All Tools"``.
        """
        # Clear existing entries (keep the stretch at the end)
        while self.tool_list_layout.count() > 1:
            item = self.tool_list_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

        cat_map = {
            "Individual": "identity",
            "Social Media": "social",
            "Infrastructure": "infrastructure",
            "Email": "email",
            "Phone": "phone",
            "All Tools": None,
        }
        registry_cat = cat_map.get(cat)
        plugins = (
            self.registry.get_by_category(registry_cat)
            if registry_cat
            else self.registry.list_all()
        )
        for plugin in plugins:
            btn = QPushButton(f"{plugin.name} ({plugin.category})")
            btn.setStyleSheet("text-align: left; padding: 10px;")
            btn.clicked.connect(lambda _, p=plugin: self.select_tool(p))
            self.tool_list_layout.insertWidget(self.tool_list_layout.count() - 1, btn)

    def select_tool(self, plugin) -> None:
        """Pass the selected *plugin* to the helper panel.

        The helper panel will display the plugin's UI and allow the user to run
        it.
        """
        self.helper_panel.set_plugin(plugin)
        if hasattr(self.parent(), "current_context_data"):
            self.helper_panel.set_context(self.parent().current_context_data)

    def on_helper_run_tool(self, tool_name: str, target: str, mode: str, args) -> None:
        """Forward a tool‑run request to the main window.

        The payload is encoded as a JSON string to keep compatibility with the
        existing ``request_tool_execution`` signal.
        """
        payload = json.dumps({"mode": mode, "args": args})
        # ``parent()`` is the MainWindow which defines the signal.
        if hasattr(self.parent(), "request_tool_execution"):
            self.parent().request_tool_execution.emit(tool_name, target, payload)

    # ---------------------------------------------------------------------
    # Cerebro panel creation
    # ---------------------------------------------------------------------
    def _create_cerebro_panel(self) -> CerebroPanel:
        """Instantiate ``CerebroPanel`` with a database connection.

        The panel needs a ``OSINTDatabase`` instance and the Gemini API key.
        """
        config = ConfigService()
        db = OSINTDatabase(
            host=config.get("db_host", "aztecosint.lnvc8ed.mongodb.net"),
            user=config.get("db_user", "aztecjt_db_user"),
            pw=config.get("db_pass", ""),
            db_name="AztecOSINT",
        )
        panel = CerebroPanel(db)
        key = os.environ.get("GEMINI_API_KEY")
        if key:
            panel.set_api_key(key)
        return panel

# End of toolbox_panel.py
