"""
Async Callback Listener - Producer pattern for tool telemetry.

Flow: Socket Message → MongoDB (Motor) → Qt Signal → UI Update

This service runs a Unix socket server that receives JSON callbacks from
OSINT tools running in Kitty terminals. All messages are persisted to MongoDB
before being emitted as Qt signals for real-time UI updates.
"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from PySide6.QtCore import QObject, Signal, QThread
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from nexus_osint.models.nexus_schemas import (
    TelemetryDocument,
    TelemetryType,
    IntelDocument,
    IntelType,
    IntelSource
)

logger = logging.getLogger(__name__)


class CallbackListener(QThread):
    """
    Async callback listener using Motor for non-blocking MongoDB writes.
    
    Signals:
        telemetry_received: Emitted when new telemetry arrives (session_id, type, data)
        intel_discovered: Emitted when deduplicatable intel is found (type, value)
        connection_status: Emitted on DB connection changes (connected: bool)
    """
    
    telemetry_received = Signal(str, str, dict)  # session_id, type, data
    intel_discovered = Signal(str, str, dict)  # type, value, metadata
    connection_status = Signal(bool, str)  # connected, message
    
    def __init__(
        self,
        mongo_uri: str,
        database_name: str = "Nexus",
        socket_path: str = "/tmp/nexus_callback.sock",
        port: int = 5555,
        parent: Optional[QObject] = None
    ):
        super().__init__(parent)
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.socket_path = Path(socket_path)
        self.port = port
        
        # Motor client (async)
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
        
        # Sequence tracking per session
        self.session_sequences: Dict[str, int] = {}
        
        # Control flags
        self._running = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
    
    def run(self):
        """QThread entry point - runs async event loop."""
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._async_main())
        except Exception as e:
            logger.error(f"CallbackListener crashed: {e}", exc_info=True)
        finally:
            if self._loop:
                self._loop.close()
    
    async def _async_main(self):
        """Main async coroutine."""
        await self._connect_mongodb()
        await self._ensure_collections()
        
        # Run both socket server and network server concurrently
        await asyncio.gather(
            self._run_unix_socket_server(),
            self._run_network_server(),
            return_exceptions=True
        )
    
    async def _connect_mongodb(self):
        """Connect to MongoDB using Motor."""
        try:
            self.client = AsyncIOMotorClient(self.mongo_uri, serverSelectionTimeoutMS=5000)
            self.db = self.client[self.database_name]
            
            # Test connection
            await self.client.admin.command('ping')
            logger.info(f"Connected to MongoDB: {self.database_name}")
            self.connection_status.emit(True, "Connected to Nexus database")
        except Exception as e:
            logger.error(f"MongoDB connection failed: {e}")
            self.connection_status.emit(False, f"Connection failed: {e}")
            raise
    
    async def _ensure_collections(self):
        """Create collections and indexes if they don't exist."""
        try:
            # Create capped collection for telemetry_stream (100MB, ~1M documents)
            try:
                await self.db.create_collection(
                    "telemetry_stream",
                    capped=True,
                    size=104857600,  # 100MB
                    max=1000000
                )
                logger.info("Created capped collection: telemetry_stream")
            except Exception:
                # Collection already exists
                pass
            
            # Indexes for telemetry_stream
            await self.db.telemetry_stream.create_index(
                [("session_id", ASCENDING), ("sequence", ASCENDING)],
                unique=True
            )
            await self.db.telemetry_stream.create_index([("timestamp", ASCENDING)])
            await self.db.telemetry_stream.create_index([("high_value", ASCENDING)])
            
            # Indexes for intel_objects (deduplication)
            await self.db.intel_objects.create_index(
                [("value", ASCENDING), ("type", ASCENDING)],
                unique=True
            )
            await self.db.intel_objects.create_index([("last_seen", ASCENDING)])
            await self.db.intel_objects.create_index([("case_ids", ASCENDING)])
            
            # Indexes for sessions
            await self.db.sessions.create_index([("session_id", ASCENDING)], unique=True)
            await self.db.sessions.create_index([("case_id", ASCENDING)])
            await self.db.sessions.create_index([("status", ASCENDING)])
            
            logger.info("Collection indexes created")
        except Exception as e:
            logger.warning(f"Error ensuring collections: {e}")
    
    async def _run_unix_socket_server(self):
        """Run Unix domain socket server for local callbacks."""
        # Remove existing socket file
        if self.socket_path.exists():
            self.socket_path.unlink()
        
        server = await asyncio.start_unix_server(
            self._handle_client,
            path=str(self.socket_path)
        )
        
        self.socket_path.chmod(0o666)  # Make socket writable
        logger.info(f"Unix socket server listening: {self.socket_path}")
        
        async with server:
            await server.serve_forever()
    
    async def _run_network_server(self):
        """Run TCP network server for remote callbacks (e.g., SSH sessions)."""
        server = await asyncio.start_server(
            self._handle_client,
            host='127.0.0.1',
            port=self.port
        )
        
        logger.info(f"Network callback server listening: 127.0.0.1:{self.port}")
        
        async with server:
            await server.serve_forever()
    
    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming callback connection."""
        try:
            data = await reader.read(65536)  # 64KB max message size
            message = data.decode('utf-8').strip()
            
            if not message:
                return
            
            # Parse JSON
            try:
                payload = json.loads(message)
            except json.JSONDecodeError as e:
                logger.warning(f"Invalid JSON callback: {message[:100]}")
                return
            
            # Process the callback
            await self._process_callback(payload, message)
            
            # Send acknowledgment
            writer.write(b"ACK\n")
            await writer.drain()
            
        except Exception as e:
            logger.error(f"Error handling callback: {e}", exc_info=True)
        finally:
            writer.close()
            await writer.wait_closed()
    
    async def _process_callback(self, payload: Dict[str, Any], raw_log: str):
        """
        Process a callback message: Write to MongoDB, then emit Qt signal.
        
        Flow:
        1. Extract session_id and type
        2. Write to telemetry_stream (capped collection)
        3. If finding, upsert to intel_objects
        4. Update session telemetry count
        5. Emit Qt signal for UI update
        """
        session_id = payload.get("session_id", "unknown")
        msg_type = payload.get("type", "log")
        data = payload.get("data", {})
        
        try:
            # Get sequence number for this session
            if session_id not in self.session_sequences:
                # Fetch last sequence from DB
                last = await self.db.telemetry_stream.find_one(
                    {"session_id": session_id},
                    sort=[("sequence", -1)]
                )
                self.session_sequences[session_id] = (last["sequence"] if last else 0) + 1
            else:
                self.session_sequences[session_id] += 1
            
            sequence = self.session_sequences[session_id]
            
            # Create telemetry document
            telemetry = TelemetryDocument(
                session_id=session_id,
                sequence=sequence,
                type=TelemetryType(msg_type),
                data=data,
                raw_log=raw_log,
                timestamp=datetime.utcnow(),
                high_value=await self._is_high_value(msg_type, data)
            )
            
            # Write to MongoDB (Producer step - non-blocking)
            await self.db.telemetry_stream.insert_one(telemetry.dict())
            
            # Update session telemetry count
            await self.db.sessions.update_one(
                {"session_id": session_id},
                {
                    "$inc": {"telemetry_count": 1},
                    "$set": {"last_telemetry_at": datetime.utcnow()}
                }
            )
            
            # If finding type, process for intel_objects deduplication
            if msg_type == "finding":
                await self._process_finding(session_id, data)
            
            # Emit Qt signal for UI update
            self.telemetry_received.emit(session_id, msg_type, data)
            
        except Exception as e:
            logger.error(f"Error processing callback for {session_id}: {e}", exc_info=True)
    
    async def _is_high_value(self, msg_type: str, data: Dict[str, Any]) -> bool:
        """Determine if message is high-value for AI-Observer."""
        if msg_type == "finding":
            # High confidence findings
            if data.get("confidence", 0) > 0.8:
                return True
            # Certain intel types are always high value
            if data.get("type") in ["email", "phone", "domain"]:
                return True
        return False
    
    async def _process_finding(self, session_id: str, data: Dict[str, Any]):
        """
        Process finding and upsert to intel_objects with deduplication.
        
        Deduplication logic:
        - If (value, type) already exists → update last_seen and append source
        - If new → create new document
        """
        try:
            value = data.get("value")
            intel_type = data.get("type", "other")
            
            if not value:
                return
            
            # Get session info for source attribution
            session = await self.db.sessions.find_one({"session_id": session_id})
            if not session:
                logger.warning(f"Session not found: {session_id}")
                return
            
            # Create source attribution
            source = IntelSource(
                session_id=session_id,
                plugin_name=session.get("plugin_name", "unknown"),
                found_at=datetime.utcnow(),
                confidence=data.get("confidence", 0.0)
            )
            
            # Upsert with deduplication
            result = await self.db.intel_objects.update_one(
                {"value": value, "type": IntelType(intel_type)},
                {
                    "$set": {
                        "last_seen": datetime.utcnow(),
                        "metadata": data.get("metadata", {})
                    },
                    "$setOnInsert": {
                        "first_seen": datetime.utcnow(),
                        "analyzed": False
                    },
                    "$addToSet": {
                        "sources": source.dict(),
                        "case_ids": session.get("case_id"),
                        "labels": {"$each": data.get("labels", [])}
                    }
                },
                upsert=True
            )
            
            # Emit signal if new intel discovered
            if result.upserted_id:
                logger.info(f"New intel discovered: {intel_type}={value}")
                self.intel_discovered.emit(intel_type, value, data)
            
        except Exception as e:
            logger.error(f"Error processing finding: {e}", exc_info=True)
    
    def stop(self):
        """Stop the callback listener gracefully."""
        self._running = False
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)
        
        if self.client:
            self.client.close()
