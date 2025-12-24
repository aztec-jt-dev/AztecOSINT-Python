"""KittyBridge - Advanced Kitty terminal integration with MongoDB persistence.

Launches OSINT tools in Kitty terminal sessions with output capture via FIFO
pipes, enabling automated result import and session lifecycle tracking.

Now integrates with SessionPersistenceEngine for MongoDB-backed session management.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import threading
import time
import select
import asyncio
from pathlib import Path
from typing import Optional, Dict
from PySide6.QtCore import QObject, Signal

from nexus_osint.core.plugin import PluginManifest
from nexus_osint.models.session import KittySession, SessionStatus
from nexus_osint.models.nexus_schemas import SessionEnvironment
from nexus_osint.services.paths import PathService
from nexus_osint.services.session_persistence import SessionPersistenceEngine


class KittyBridge(QObject):
    """Manages Kitty terminal sessions for OSINT tool execution.
    
    Features:
    - FIFO-based output streaming
    - Background monitoring threads
    - MongoDB session persistence
    - Session lifecycle management
    
    Signals:
        session_started: Emitted when session starts (session_id, plugin_name, target)
        session_completed: Emitted when session completes (session_id, exit_code)
        session_failed: Emitted when session fails (session_id, error)
        session_zombie: Emitted when zombie detected (session_id)
    """
    
    session_started = Signal(str, str, str)  # session_id, plugin_name, target
    session_completed = Signal(str, int)  # session_id, exit_code
    session_failed = Signal(str, str)  # session_id, error_message
    session_zombie = Signal(str)  # session_id
    
    def __init__(
        self,
        kitty_bin: Optional[str] = None,
        persistence_engine: Optional[SessionPersistenceEngine] = None
    ):
        """Initialize the Kitty bridge.
        
        Args:
            kitty_bin: Path to kitty executable (auto-detected if None)
            persistence_engine: SessionPersistenceEngine for MongoDB integration
        """
        super().__init__()
        self.kitty_bin = kitty_bin or shutil.which("kitty")
        self.sessions: Dict[str, KittySession] = {}
        self.persistence_engine = persistence_engine
        self._check_remote_control()
    
    def _check_remote_control(self) -> bool:
        """Check if Kitty remote control is enabled.
        
        Returns:
            True if remote control is available, False otherwise
        """
        if not self.kitty_bin:
            return False
        try:
            result = subprocess.run(
                [self.kitty_bin, "@", "ls"],
                capture_output=True,
                timeout=2,
                check=False
            )
            return result.returncode == 0
        except Exception:
            return False
    
    def is_available(self) -> bool:
        """Check if Kitty is available and configured correctly."""
        return self.kitty_bin is not None and self._check_remote_control()
    
    def launch(
        self,
        plugin: PluginManifest,
        target: str,
        case_id: str,
        env: Optional[Dict[str, str]] = None,
        proxy: Optional[str] = None
    ) -> KittySession:
        """Launch a tool in a new Kitty session with MongoDB persistence.
        
        Args:
            plugin: Plugin manifest defining the tool
            target: Target input (username, domain, etc.)
            case_id: Active case ID for organizing output
            env: Additional environment variables
            proxy: Proxy URL for tool execution
        
        Returns:
            KittySession handle for tracking
        """
        # Generate session ID
        session_id = f"{plugin.name}_{int(time.time())}"
        
        # Prepare output directory
        output_dir = Path(PathService.get_results_dir()) / case_id / session_id
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create FIFO for output streaming
        fifo_path = output_dir / "output.fifo"
        if fifo_path.exists():
            fifo_path.unlink()
        os.mkfifo(fifo_path)
        
        # Interpolate command arguments
        args = []
        for arg in plugin.args:
            interpolated = (
                arg.replace("{target}", target)
                   .replace("{output_dir}", str(output_dir))
                   .replace("{tools_dir}", PathService.get_tools_dir())
            )
            args.append(interpolated)
        
        # Build Kitty launch command
        working_dir = plugin.working_dir or os.getcwd()
        title = f"{plugin.name}: {target}"
        
        # Inject nexus_callback helper into environment
        callback_helper = f'''
nexus_callback() {{
    echo "{{\\"session_id\\":\\"{session_id}\\",\\"type\\":\\"$1\\",\\"data\\":$2}}" | nc localhost 5555
}}
export -f nexus_callback 2>/dev/null || true
export SESSION_ID="{session_id}"
'''
        
        # Use 'sh -c' to enable piping to tee and inject helper
        shell_cmd = f"{callback_helper}\n{plugin.command} {shlex.join(args)} 2>&1 | tee {fifo_path}"
        
        cmd = [
            self.kitty_bin,
            "@", "launch",
            "--type=tab",
            f"--tab-title={title}",
            f"--cwd={working_dir}",
            "--hold",
            "bash", "-c",
            shell_cmd
        ]
        
        # Prepare environment
        launch_env = os.environ.copy()
        if env:
            launch_env.update(env)
        if proxy:
            launch_env.update({
                "HTTP_PROXY": proxy,
                "HTTPS_PROXY": proxy,
                "ALL_PROXY": proxy
            })
        
        # Launch process
        proc = subprocess.Popen(cmd, env=launch_env)
        
        # Create session object
        session = KittySession(
            id=session_id,
            plugin_name=plugin.name,
            target=target,
            output_dir=output_dir,
            fifo_path=fifo_path,
            process=proc
        )
        
        self.sessions[session_id] = session
        
        # Persist to MongoDB (async)
        if self.persistence_engine:
            asyncio.create_task(self._create_mongodb_session(
                session_id=session_id,
                case_id=case_id,
                plugin=plugin,
                target=target,
                working_dir=working_dir,
                output_dir=str(output_dir),
                environment=SessionEnvironment(
                    proxy=proxy,
                    custom_vars=env or {}
                )
            ))
        
        # Start monitoring thread
        monitor_thread = threading.Thread(
            target=self._monitor_output,
            args=(session,),
            daemon=True
        )
        monitor_thread.start()
        
        # Emit signal
        self.session_started.emit(session_id, plugin.name, target)
        
        return session
    
    async def _create_mongodb_session(self, **kwargs):
        """Create session in MongoDB (async helper)."""
        try:
            await self.persistence_engine.create_session(**kwargs)
        except Exception as e:
            print(f"[KittyBridge] MongoDB session creation failed: {e}")
    
    def _monitor_output(self, session: KittySession) -> None:
        """Monitor FIFO output and update session state.
        
        Args:
            session: Session to monitor
        """
        try:
            # Open FIFO with non-blocking I/O
            fd = os.open(session.fifo_path, os.O_RDONLY | os.O_NONBLOCK)
            
            silence_timeout = 300  # 5 minutes of no output = zombie
            last_activity = time.time()
            
            while session.is_active():
                # Check if there's data to read
                ready, _, _ = select.select([fd], [], [], 1.0)
                
                if ready:
                    chunk = os.read(fd, 4096)
                    if chunk:
                        text = chunk.decode('utf-8', errors='replace')
                        for line in text.splitlines(keepends=True):
                            session.append_output(line)
                        last_activity = time.time()
                    else:
                        # EOF reached - process completed
                        break
                
                # Check for zombie condition
                if time.time() - last_activity > silence_timeout:
                    session.mark_zombie()
                    self.session_zombie.emit(session.id)
                    
                    # Update MongoDB
                    if self.persistence_engine:
                        asyncio.create_task(
                            self.persistence_engine.update_session_status(
                                session.id,
                                from nexus_osint.models.nexus_schemas import SessionStatus as MongoStatus,
                                MongoStatus.ZOMBIE
                            )
                        )
                    break
                
                # Check if process has exited
                if session.process:
                    exit_code = session.process.poll()
                    if exit_code is not None:
                        session.mark_completed(exit_code)
                        self.session_completed.emit(session.id, exit_code)
                        
                        # Update MongoDB
                        if self.persistence_engine:
                            asyncio.create_task(
                                self.persistence_engine.update_session_status(
                                    session.id,
                                    from nexus_osint.models.nexus_schemas import SessionStatus as MongoStatus,
                                    MongoStatus.COMPLETED,
                                    exit_code=exit_code
                                )
                            )
                        break
            
            os.close(fd)
            
            # If we broke out without marking completion, do so now
            if session.is_active():
                if session.process:
                    exit_code = session.process.poll()
                    session.mark_completed(exit_code if exit_code is not None else 0)
                    self.session_completed.emit(session.id, exit_code or 0)
                else:
                    session.mark_completed(0)
                    self.session_completed.emit(session.id, 0)
        
        except Exception as e:
            print(f"[KittyBridge] Monitor error for {session.id}: {e}")
            session.mark_failed()
            self.session_failed.emit(session.id, str(e))
            
            # Update MongoDB
            if self.persistence_engine:
                asyncio.create_task(
                    self.persistence_engine.update_session_status(
                        session.id,
                        from nexus_osint.models.nexus_schemas import SessionStatus as MongoStatus,
                        MongoStatus.FAILED,
                        error_message=str(e)
                    )
                )
        
        finally:
            # Clean up FIFO
            if session.fifo_path.exists():
                try:
                    session.fifo_path.unlink()
                except Exception:
                    pass
    
    def terminate_session(self, session_id: str, force: bool = False) -> bool:
        """
        Terminate a running session.
        
        Args:
            session_id: Session to terminate
            force: If True, use SIGKILL; if False, use SIGTERM
        
        Returns:
            True if terminated successfully
        """
        session = self.sessions.get(session_id)
        if not session or not session.is_active():
            return False
        
        try:
            # Try to close Kitty tab first
            subprocess.run(
                [self.kitty_bin, "@", "close-tab", "--match", f"title:{session_id}"],
                timeout=5,
                check=False
            )
            
            # Terminate process if still running
            if session.process and session.process.poll() is None:
                if force:
                    session.process.kill()
                else:
                    session.process.terminate()
            
            session.mark_terminated()
            
            # Update MongoDB
            if self.persistence_engine:
                asyncio.create_task(
                    self.persistence_engine.update_session_status(
                        session_id,
                        from nexus_osint.models.nexus_schemas import SessionStatus as MongoStatus,
                        MongoStatus.TERMINATED
                    )
                )
            
            return True
            
        except Exception as e:
            print(f"[KittyBridge] Failed to terminate {session_id}: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[KittySession]:
        """Get a session by ID."""
        return self.sessions.get(session_id)
    
    def list_sessions(self) -> list[KittySession]:
        """List all sessions."""
        return list(self.sessions.values())
    
    def active_sessions(self) -> list[KittySession]:
        """List all active (running) sessions."""
        return [s for s in self.sessions.values() if s.is_active()]
    
    def cleanup(self) -> None:
        """Clean up completed sessions and resources."""
        to_remove = []
        for session_id, session in self.sessions.items():
            if not session.is_active():
                # Remove FIFO if it still exists
                if session.fifo_path.exists():
                    try:
                        session.fifo_path.unlink()
                    except Exception:
                        pass
                to_remove.append(session_id)
        
        for session_id in to_remove:
            del self.sessions[session_id]
