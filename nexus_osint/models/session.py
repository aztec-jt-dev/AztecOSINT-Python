"""Session models for tracking tool executions.

Defines dataclasses for Kitty and tmux sessions, including lifecycle
tracking, output capture, and status management.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, Callable
from subprocess import Popen


class SessionStatus(Enum):
    """Lifecycle states for a tool execution session."""
    STARTING = "starting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    ZOMBIE = "zombie"  # Process died but no exit code captured


@dataclass
class BaseSession:
    """Base class for tool execution sessions."""
    id: str
    plugin_name: str
    target: str
    output_dir: Path
    status: SessionStatus = SessionStatus.STARTING
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    exit_code: Optional[int] = None
    output_buffer: list[str] = field(default_factory=list)
    on_complete: Optional[Callable[[], None]] = None
    
    def append_output(self, line: str) -> None:
        """Append a line to the output buffer."""
        self.output_buffer.append(line)
        if self.status == SessionStatus.STARTING:
            self.status = SessionStatus.RUNNING
    
    def get_full_output(self) -> str:
        """Return the complete output as a single string."""
        return "".join(self.output_buffer)
    
    def mark_completed(self, exit_code: int = 0) -> None:
        """Mark the session as completed."""
        self.status = SessionStatus.COMPLETED if exit_code == 0 else SessionStatus.FAILED
        self.exit_code = exit_code
        self.end_time = time.time()
        if self.on_complete:
            self.on_complete()
    
    def mark_timeout(self) -> None:
        """Mark the session as timed out."""
        self.status = SessionStatus.TIMEOUT
        self.end_time = time.time()
        if self.on_complete:
            self.on_complete()
    
    def mark_zombie(self) -> None:
        """Mark the session as zombie (process died unexpectedly)."""
        self.status = SessionStatus.ZOMBIE
        self.end_time = time.time()
        if self.on_complete:
            self.on_complete()
    
    def mark_failed(self) -> None:
        """Mark the session as failed."""
        self.status = SessionStatus.FAILED
        self.end_time = time.time()
        if self.on_complete:
            self.on_complete()
    
    def mark_terminated(self) -> None:
        """Mark the session as manually terminated."""
        self.status = SessionStatus.TIMEOUT  # Reuse timeout for manual termination
        self.end_time = time.time()
        if self.on_complete:
            self.on_complete()
    
    def duration(self) -> float:
        """Return the session duration in seconds."""
        end = self.end_time or time.time()
        return end - self.start_time
    
    def is_active(self) -> bool:
        """Return True if the session is still running."""
        return self.status in (SessionStatus.STARTING, SessionStatus.RUNNING)


@dataclass
class KittySession(BaseSession):
    """Session for a tool running in Kitty terminal."""
    fifo_path: Path = field(default_factory=lambda: Path())
    process: Optional[Popen] = None
    window_id: Optional[str] = None  # Kitty window ID for remote control
    
    def __post_init__(self):
        """Create output directory and FIFO pipe."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if not self.fifo_path:
            self.fifo_path = self.output_dir / "output.fifo"


@dataclass
class TmuxSession(BaseSession):
    """Session for a tool running in tmux."""
    tmux_session_name: str = ""
    log_path: Path = field(default_factory=lambda: Path())
    
    def __post_init__(self):
        """Create output directory and log file."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if not self.log_path:
            self.log_path = self.output_dir / "output.log"
        if not self.tmux_session_name:
            self.tmux_session_name = f"osint_{self.id}"


@dataclass
class SessionTag:
    """Tag for grouping related sessions."""
    key: str
    value: str
    
    def __str__(self) -> str:
        return f"{self.key}:{self.value}"


@dataclass
class TaggedSession:
    """Session with associated tags for filtering/grouping."""
    session: BaseSession
    tags: list[SessionTag] = field(default_factory=list)
    
    def add_tag(self, key: str, value: str) -> None:
        """Add a tag to the session."""
        self.tags.append(SessionTag(key, value))
    
    def has_tag(self, key: str, value: Optional[str] = None) -> bool:
        """Check if the session has a specific tag."""
        for tag in self.tags:
            if tag.key == key:
                if value is None or tag.value == value:
                    return True
        return False
    
    def get_tag_value(self, key: str) -> Optional[str]:
        """Get the value of a tag by key."""
        for tag in self.tags:
            if tag.key == key:
                return tag.value
        return None
