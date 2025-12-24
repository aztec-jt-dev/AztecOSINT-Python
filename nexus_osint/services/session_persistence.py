"""
Session Persistence Engine - MongoDB-backed session management.

Provides:
- Session snapshot creation (Investigation Ghost)
- Session recovery/replay from MongoDB
- Dynamic proxy injection
-Change Streams monitoring for AI integration
"""

import asyncio
import logging
import subprocess
import shlex
from datetime import datetime
from typing import Optional, Dict, Any, List, Callable
from pathlib import Path

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import DESCENDING

from nexus_osint.models.nexus_schemas import (
    SessionDocument,
    SessionSnapshot,
    SessionStatus,
    SessionEnvironment
)
from nexus_osint.core.plugin import PluginManifest

logger = logging.getLogger(__name__)


class SessionPersistenceEngine:
    """
    Manages session persistence, snapshots, and recovery using MongoDB.
    """
    
    def __init__(self, mongo_uri: str, database_name: str = "Nexus"):
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
    
    async def connect(self):
        """Connect to MongoDB."""
        if not self.client:
            self.client = AsyncIOMotorClient(self.mongo_uri)
            self.db = self.client[self.database_name]
            logger.info(f"SessionPersistenceEngine connected to {self.database_name}")
    
    async def create_session(
        self,
        session_id: str,
        case_id: str,
        plugin: PluginManifest,
        target: str,
        working_dir: str,
        output_dir: str,
        environment: Optional[SessionEnvironment] = None
    ) -> SessionDocument:
        """
        Create a new session document in MongoDB.
        
        Args:
            session_id: Unique session identifier
            case_id: Associated case ID
            plugin: Plugin manifest
            target: Investigation target
            working_dir: Tool working directory
            output_dir: Output directory for results
            environment: Environment configuration (proxy, API keys, etc)
        
        Returns:
            Created SessionDocument
        """
        await self.connect()
        
        session_doc = SessionDocument(
            session_id=session_id,
            case_id=case_id,
            plugin_name=plugin.name,
            plugin_version=plugin.version,
            target=target,
            status=SessionStatus.RUNNING,
            environment=environment or SessionEnvironment(),
            working_dir=working_dir,
            output_dir=output_dir
        )
        
        await self.db.sessions.insert_one(session_doc.dict())
        logger.info(f"Created session: {session_id}")
        
        return session_doc
    
    async def capture_snapshot(
        self,
        session_id: str,
        kitty_window_id: Optional[str] = None
    ) -> Optional[SessionSnapshot]:
        """
        Capture terminal scrollback snapshot using Kitty's remote control.
        
        Uses: `kitten @ get-text --extent all` to capture full scrollback buffer.
        
        Args:
            session_id: Session to snapshot
            kitty_window_id: Kitty window/tab ID (if None, matches by title)
        
        Returns:
            SessionSnapshot or None if capture fails
        """
        await self.connect()
        
        try:
            # Build kitten command to get terminal text
            if kitty_window_id:
                cmd = [
                    "kitten", "@", "get-text",
                    "--extent", "all",
                    "--match", f"id:{kitty_window_id}"
                ]
            else:
                # Match by title (session_id is in tab title)
                cmd = [
                    "kitten", "@", "get-text",
                    "--extent", "all",
                    "--match", f"title:{session_id}"
                ]
            
            # Execute and capture scrollback
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
                check=False
            )
            
            if result.returncode != 0:
                logger.warning(f"Failed to capture snapshot for {session_id}: {result.stderr}")
                return None
            
            scrollback = result.stdout
            
            # Create snapshot
            snapshot = SessionSnapshot(
                timestamp=datetime.utcnow(),
                scrollback_buffer=scrollback,
                cursor_position=None,  # Could be enhanced with more kitten commands
                exit_code=None
            )
            
            # Update session in MongoDB
            await self.db.sessions.update_one(
                {"session_id": session_id},
                {
                    "$set": {"last_snapshot": snapshot.dict()},
                    "$push": {"snapshots": snapshot.dict()}
                }
            )
            
            logger.info(f"Captured snapshot for {session_id} ({len(scrollback)} bytes)")
            return snapshot
            
        except Exception as e:
            logger.error(f"Error capturing snapshot: {e}", exc_info=True)
            return None
    
    async def update_session_status(
        self,
        session_id: str,
        status: SessionStatus,
        error_message: Optional[str] = None,
        exit_code: Optional[int] = None
    ):
        """Update session status and completion metadata."""
        await self.connect()
        
        update_data = {"status": status.value}
        
        if status in [SessionStatus.COMPLETED, SessionStatus.FAILED, SessionStatus.TERMINATED]:
            update_data["completed_at"] = datetime.utcnow()
            
            # Calculate duration
            session = await self.db.sessions.find_one({"session_id": session_id})
            if session:
                started = session.get("started_at")
                if started:
                    duration = (datetime.utcnow() - started).total_seconds()
                    update_data["duration_seconds"] = duration
        
        if error_message:
            update_data["error_message"] = error_message
        
        # Capture final snapshot on completion
        if status == SessionStatus.COMPLETED:
            await self.capture_snapshot(session_id)
            if exit_code is not None:
                update_data["last_snapshot.exit_code"] = exit_code
        
        await self.db.sessions.update_one(
            {"session_id": session_id},
            {"$set": update_data}
        )
        
        logger.info(f"Updated session {session_id} status: {status.value}")
    
    async def get_session(self, session_id: str) -> Optional[SessionDocument]:
        """Retrieve session document from MongoDB."""
        await self.connect()
        
        doc = await self.db.sessions.find_one({"session_id": session_id})
        if doc:
            doc.pop("_id", None)  # Remove MongoDB ObjectId
            return SessionDocument(**doc)
        return None
    
    async def list_sessions(
        self,
        case_id: Optional[str] = None,
        status: Optional[SessionStatus] = None,
        limit: int = 50
    ) -> List[SessionDocument]:
        """List sessions with optional filters."""
        await self.connect()
        
        query = {}
        if case_id:
            query["case_id"] = case_id
        if status:
            query["status"] = status.value
        
        cursor = self.db.sessions.find(query).sort("started_at", DESCENDING).limit(limit)
        sessions = []
        
        async for doc in cursor:
            doc.pop("_id", None)
            sessions.append(SessionDocument(**doc))
        
        return sessions
    
    async def recover_session_environment(self, session_id: str) -> Dict[str, str]:
        """
        Recover environment variables for session replay/recovery.
        
        Returns:
            Environment dict including proxy, API keys, etc.
        """
        await self.connect()
        
        session = await self.get_session(session_id)
        if not session or not session.environment:
            return {}
        
        env_dict = {}
        
        # Proxy configuration
        if session.environment.proxy:
            env_dict["HTTP_PROXY"] = session.environment.proxy
            env_dict["HTTPS_PROXY"] = session.environment.proxy
            env_dict["ALL_PROXY"] = session.environment.proxy
        
        # User agent
        if session.environment.user_agent:
            env_dict["USER_AGENT"] = session.environment.user_agent
        
        # API keys (decrypted - assumes they were encrypted at rest)
        # TODO: Add decryption logic here if encryption is implemented
        if session.environment.api_keys:
            env_dict.update(session.environment.api_keys)
        
        # Custom vars
        if session.environment.custom_vars:
            env_dict.update(session.environment.custom_vars)
        
        return env_dict
    
    async def add_output_file(self, session_id: str, file_path: str):
        """Register an output file for a session."""
        await self.connect()
        
        await self.db.sessions.update_one(
            {"session_id": session_id},
            {"$addToSet": {"output_files": file_path}}
        )
    
    async def increment_findings_count(self, session_id: str, delta: int = 1):
        """Increment findings counter for a session."""
        await self.connect()
        
        await self.db.sessions.update_one(
            {"session_id": session_id},
            {"$inc": {"findings_count": delta}}
        )
    
    def close(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("SessionPersistenceEngine connection closed")


class ChangeStreamMonitor:
    """
    Monitors MongoDB Change Streams for AI-Observer integration.
    
    Watches the telemetry_stream collection for high-value findings
    and triggers AI-Pivot logic.
    """
    
    def __init__(
        self,
        mongo_uri: str,
        database_name: str = "Nexus",
        on_high_value_callback: Optional[Callable] = None
    ):
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.on_high_value_callback = on_high_value_callback
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
        self._watching = False
    
    async def start_watching(self):
        """Start monitoring change streams."""
        self.client = AsyncIOMotorClient(self.mongo_uri)
        self.db = self.client[self.database_name]
        self._watching = True
        
        logger.info("ChangeStreamMonitor started")
        
        try:
            # Watch for inserts into telemetry_stream with high_value=True
            pipeline = [
                {
                    "$match": {
                        "operationType": "insert",
                        "fullDocument.high_value": True
                    }
                }
            ]
            
            async with self.db.telemetry_stream.watch(pipeline=pipeline) as stream:
                async for change in stream:
                    if not self._watching:
                        break
                    
                    await self._handle_high_value_event(change)
        
        except Exception as e:
            logger.error(f"Change stream error: {e}", exc_info=True)
        finally:
            if self.client:
                self.client.close()
    
    async def _handle_high_value_event(self, change: Dict[str, Any]):
        """Process high-value finding event."""
        try:
            full_doc = change.get("fullDocument", {})
            session_id = full_doc.get("session_id")
            data = full_doc.get("data", {})
            
            logger.info(f"High-value finding detected in session {session_id}")
            
            # Trigger AI-Observer callback
            if self.on_high_value_callback:
                # Call async callback
                if asyncio.iscoroutinefunction(self.on_high_value_callback):
                    await self.on_high_value_callback(session_id, data)
                else:
                    self.on_high_value_callback(session_id, data)
        
        except Exception as e:
            logger.error(f"Error handling high-value event: {e}", exc_info=True)
    
    def stop(self):
        """Stop watching change streams."""
        self._watching = False
        if self.client:
            self.client.close()
