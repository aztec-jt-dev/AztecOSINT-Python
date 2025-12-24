"""TmuxBridge - Tmux terminal integration fallback.

Provides session management for OSINT tools when Kitty is unavailable,
using tmux's pipe-pane feature for output capture.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional, Dict

from nexus_osint.core.plugin import PluginManifest
from nexus_osint.models.session import TmuxSession, SessionStatus
from nexus_osint.services.paths import PathService


class TmuxBridge:
    """Manages tmux sessions for OSINT tool execution.
    
    Features:
    - Pipe-pane output capture to log files
    - Session creation and cleanup
    - Headless operation (no GUI required)
    - Robust fallback when Kitty unavailable
    """
    
    def __init__(self, tmux_bin: Optional[str] = None):
        """Initialize the tmux bridge.
        
        Args:
            tmux_bin: Path to tmux executable (auto-detected if None)
        """
        self.tmux_bin = tmux_bin or shutil.which("tmux")
        self.sessions: Dict[str, TmuxSession] = {}
    
    def is_available(self) -> bool:
        """Check if tmux is available."""
        if not self.tmux_bin:
            return False
        try:
            result = subprocess.run(
                [self.tmux_bin, "-V"],
                capture_output=True,
                timeout=2,
                check=False
            )
            return result.returncode == 0
        except Exception:
            return False
    
    def launch(
        self,
        plugin: PluginManifest,
        target: str,
        case_id: str,
        env: Optional[Dict[str, str]] = None
    ) -> TmuxSession:
        """Launch a tool in a new tmux session.
        
        Args:
            plugin: Plugin manifest defining the tool
            target: Target input (username, domain, etc.)
            case_id: Active case ID for organizing output
            env: Additional environment variables
        
        Returns:
            TmuxSession handle for tracking
        """
        # Generate session ID
        session_id = f"{plugin.name}_{int(time.time())}"
        tmux_session_name = f"osint_{session_id}"
        
        # Prepare output directory
        output_dir = Path(PathService.get_results_dir()) / case_id / session_id
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Log file for output
        log_path = output_dir / "output.log"
        
        # Interpolate command arguments
        args = []
        for arg in plugin.args:
            interpolated = (
                arg.replace("{target}", target)
                   .replace("{output_dir}", str(output_dir))
                   .replace("{tools_dir}", PathService.get_tools_dir())
            )
            args.append(interpolated)
        
        # Build command
        working_dir = plugin.working_dir or os.getcwd()
        full_cmd = f"{plugin.command} {shlex.join(args)}"
        
        # Prepare environment
        launch_env = os.environ.copy()
        if env:
            launch_env.update(env)
        
        # Create tmux session (detached)
        create_cmd = [
            self.tmux_bin,
            "new-session",
            "-d",  # Detached
            "-s", tmux_session_name,
            "-c", working_dir,
            full_cmd
        ]
        
        subprocess.run(create_cmd, env=launch_env, check=True)
        
        # Enable pipe-pane to capture output
        pipe_cmd = [
            self.tmux_bin,
            "pipe-pane",
            "-t", tmux_session_name,
            "-o",  # Append mode
            f"cat > {log_path}"
        ]
        
        subprocess.run(pipe_cmd, check=True)
        
        # Create session object
        session = TmuxSession(
            id=session_id,
            plugin_name=plugin.name,
            target=target,
            output_dir=output_dir,
            tmux_session_name=tmux_session_name,
            log_path=log_path
        )
        
        self.sessions[session_id] = session
        
        # Start monitoring thread
        monitor_thread = threading.Thread(
            target=self._monitor_session,
            args=(session,),
            daemon=True
        )
        monitor_thread.start()
        
        return session
    
    def _monitor_session(self, session: TmuxSession) -> None:
        """Monitor tmux session and update state.
        
        Args:
            session: Session to monitor
        """
        try:
            # Poll tmux to check if session still exists
            poll_interval = 2.0  # seconds
            last_size = 0
            silence_timeout = 300  # 5 minutes of no new output
            last_activity = time.time()
            
            while session.is_active():
                # Check if session exists
                check_cmd = [
                    self.tmux_bin,
                    "has-session",
                    "-t", session.tmux_session_name
                ]
                result = subprocess.run(check_cmd, capture_output=True, check=False)
                
                if result.returncode != 0:
                    # Session no longer exists - completed
                    session.mark_completed(0)
                    break
                
                # Read new output from log file
                if session.log_path.exists():
                    current_size = session.log_path.stat().st_size
                    if current_size > last_size:
                        with open(session.log_path, 'r', errors='replace') as f:
                            f.seek(last_size)
                            new_content = f.read()
                            for line in new_content.splitlines(keepends=True):
                                session.append_output(line)
                        last_size = current_size
                        last_activity = time.time()
                
                # Check for zombie condition (no new output for silence_timeout)
                if time.time() - last_activity > silence_timeout:
                    # Kill the session
                    kill_cmd = [self.tmux_bin, "kill-session", "-t", session.tmux_session_name]
                    subprocess.run(kill_cmd, check=False)
                    session.mark_zombie()
                    break
                
                time.sleep(poll_interval)
        
        except Exception as e:
            print(f"[TmuxBridge] Monitor error for {session.id}: {e}")
            session.mark_completed(-1)
        
        finally:
            # Read final output
            if session.log_path.exists():
                try:
                    with open(session.log_path, 'r', errors='replace') as f:
                        final_output = f.read()
                        # Clear buffer and set final output
                        session.output_buffer = final_output.splitlines(keepends=True)
                except Exception:
                    pass
    
    def get_session(self, session_id: str) -> Optional[TmuxSession]:
        """Get a session by ID."""
        return self.sessions.get(session_id)
    
    def list_sessions(self) -> list[TmuxSession]:
        """List all sessions."""
        return list(self.sessions.values())
    
    def active_sessions(self) -> list[TmuxSession]:
        """List all active (running) sessions."""
        return [s for s in self.sessions.values() if s.is_active()]
    
    def kill_session(self, session_id: str) -> bool:
        """Kill a running tmux session.
        
        Args:
            session_id: Session ID to kill
        
        Returns:
            True if killed successfully, False otherwise
        """
        session = self.get_session(session_id)
        if not session:
            return False
        
        try:
            kill_cmd = [self.tmux_bin, "kill-session", "-t", session.tmux_session_name]
            subprocess.run(kill_cmd, check=True)
            session.mark_completed(-1)
            return True
        except Exception:
            return False
    
    def cleanup(self) -> None:
        """Clean up completed sessions."""
        to_remove = []
        for session_id, session in self.sessions.items():
            if not session.is_active():
                to_remove.append(session_id)
        
        for session_id in to_remove:
            del self.sessions[session_id]
