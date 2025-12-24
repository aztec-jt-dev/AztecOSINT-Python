# MongoDB Bidirectional Communication - Deployment Guide

## Overview

This implementation adds production-grade MongoDB-backed persistence to the Plugin-K

itty integration, enabling:
- **Real-time telemetry** from running OSINT tools
- **Session persistence** for recovery and replay
- **Automated deduplication** of intelligence findings
- **AI-Observer integration** via MongoDB Change Streams

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        NexusOSINT UI                            │
│   ┌───────────┐  ┌───────────┐  ┌────────────┐                │
│   │ Sessions  │  │ Telemetry │  │ Evidence   │                │
│   │ Panel     │  │ Display   │  │ Board      │                │
│   └─────┬─────┘  └─────┬─────┘  └──────┬─────┘                │
│         │              │                │                       │
│         └──────────────┴────────────────┘                       │
│                        │                                        │
│                        v                                        │
│         ┌──────────────────────────────┐                       │
│         │   Qt Signals & Callbacks     │                       │
│         └──────────────┬───────────────┘                       │
└────────────────────────┼────────────────────────────────────────┘
                         │
         ┌───────────────┴────────────────┐
         │                                 │
         v                                 v
  ┌─────────────┐                  ┌──────────────┐
  │  KittyBridge│                  │   Callback   │
  │             │                  │   Listener   │
  │  • Launch   │                  │              │
  │  • Monitor  │                  │  Unix Socket │
  │  • Signals  │                  │  TCP Server  │
  └──────┬──────┘                  └───────┬──────┘
         │                                 │
         │                                 │
         v                                 v
  ┌──────────────────────────────────────────────┐
  │      SessionPersistenceEngine (Motor)        │
  │                                              │
  │  • Async MongoDB writes                      │
  │  • Session snapshots                         │
  │  • Change Streams monitoring                 │
  └──────────────────┬───────────────────────────┘
                     │
                     v
        ┌────────────────────────────┐
        │     MongoDB Atlas          │
        │                            │
        │  ┌─────────────────────┐  │
        │  │  sessions           │  │
        │  ├─────────────────────┤  │
        │  │  telemetry_stream   │  │
        │  │  (capped collection)│  │
        │  ├─────────────────────┤  │
        │  │  intel_objects      │  │
        │  │  (deduplicated)     │  │
        │  └─────────────────────┘  │
        └────────────────────────────┘
                     ▲
                     │
         ┌───────────┴────────────┐
         │                        │
         v                        v
  ┌─────────────┐        ┌───────────────┐
  │    Kitty    │──nc──▶ │  Tool Output  │
  │  Terminal   │        │  + Callbacks  │
  └─────────────┘        └───────────────┘
```

## Installation

### 1. Install Dependencies

```bash
cd /home/aztec/Documents/Apps/AztecOSINT
pip install -r requirements_nexus.txt
```

**Required packages:**
- `motor==3.3.2` - Async MongoDB driver
- `pydantic==2.5.3` - Data validation

### 2. Configure MongoDB

Set your MongoDB password as an environment variable:

```bash
export MONGO_PASSWORD="your_password_here"
```

Or update the config file:

```json
{
  "db_pass": "your_password"
}
```

### 3. Initialize the Application

The application will automatically:
1. Create MongoDB collections on first run
2. Set up indexes for performance
3. Start the callback listener (Unix socket + TCP)
4. Initialize Change Streams monitoring

## Usage Examples

### Basic Tool Execution with Telemetry

```python
from nexus_osint.drivers.callback_listener import CallbackListener
from nexus_osint.drivers.kitty_bridge import KittyBridge
from nexus_osint.services.session_persistence import SessionPersistenceEngine
from nexus_osint.services.config import ConfigService

# Initialize components
config = ConfigService()
mongo_uri = config.get_mongo_uri()

# Create persistence engine
persistence = SessionPersistenceEngine(mongo_uri)

# Create KittyBridge with persistence
kitty = KittyBridge(persistence_engine=persistence)

# Start callback listener
listener = CallbackListener(mongo_uri)
listener.start()

# Connect signals
listener.telemetry_received.connect(lambda sid, t, d: print(f"Telemetry: {t}"))
kitty.session_completed.connect(lambda sid, code: print(f"Completed: {sid}"))

# Launch tool
session = kitty.launch(plugin, target="johndoe", case_id="case_001")
print(f"Session started: {session.id}")
```

### Sending Callbacks from Tools

From within a Kitty terminal session:

```bash
# Send progress update
nexus_callback "progress" '{"value": 50, "message": "Halfway done"}'

# Send finding
nexus_callback "finding" '{"type": "email", "value": "suspect@example.com", "confidence": 0.9}'

# Send error
nexus_callback "error" '{"message": "Network timeout"}'
```

### Session Recovery

List all recoverable sessions:

```bash
python -m nexus_osint.scripts.session_recovery --list
```

Recover a specific session:

```bash
python -m nexus_osint.scripts.session_recovery sherlock_1703400000
```

With scrollback replay:

```bash
python  -m nexus_osint.scripts.session_recovery sherlock_1703400000 --replay
```

### MongoDB Queries

#### Get Active Sessions

```javascript
db.sessions.find({ status: "running" })
```

#### Get High-Value Telemetry

```javascript
db.telemetry_stream.find({ high_value: true }).sort({ timestamp: -1 }).limit(10)
```

#### Get Deduplicated Intel by Type

```javascript
db.intel_objects.find({ type: "email" }).sort({ last_seen: -1 })
```

#### Find Intel from Specific Session

```javascript
db.intel_objects.find({ "sources.session_id": "sherlock_1703400000" })
```

## Features

### 1. Session Persistence

Every tool execution automatically creates a MongoDB document:

```python
{
  "session_id": "sherlock_1703400000",
  "case_id": "case_suspect_001",
  "plugin_name": "sherlock",
  "target": "johndoe",
  "status": "completed",
  "environment": {
    "proxy": "socks5://localhost:9050",
    "custom_vars": {"USER_AGENT": "..."}
  },
  "last_snapshot": {
    "timestamp": "2024-12-24T04:00:00Z",
    "scrollback_buffer": "...",
    "exit_code": 0
  },
  "telemetry_count": 142,
  "findings_count": 8
}
```

### 2. Real-Time Telemetry Streaming

Tools send structured callbacks:

```bash
nexus_callback "finding" '{
  "type": "username",
  "value": "johndoe",
  "platform": "Twitter",
  "url": "https://twitter.com/johndoe",
  "confidence": 0.95
}'
```

These are:
1. Written to `telemetry_stream` (capped collection)
2. Processed for deduplication in `intel_objects`
3. Emitted as Qt signals to UI

### 3. Automated Deduplication

If two tools find the same email:

```javascript
// First finding from Sherlock
{
  "value": "suspect@example.com",
  "type": "email",
  "sources": [
    {"session_id": "sherlock_1703400000", "plugin_name": "sherlock", "confidence": 0.9}
  ],
  "first_seen": "2024-12-24T03:00:00Z",
  "last_seen": "2024-12-24T03:00:00Z"
}

// After second finding from Holehe (upserted, not duplicated)
{
  "value": "suspect@example.com",
  "type": "email",
  "sources": [
    {"session_id": "sherlock_1703400000", "plugin_name": "sherlock", "confidence": 0.9},
    {"session_id": "holehe_1703400100", "plugin_name": "holehe", "confidence": 0.95}
  ],
  "first_seen": "2024-12-24T03:00:00Z",
  "last_seen": "2024-12-24T03:01:40Z"  // Updated
}
```

### 4. AI-Observer (Change Streams)

MongoDB Change Streams watch for high-value findings:

```python
monitor = ChangeStreamMonitor(
    mongo_uri,
    on_high_value_callback=lambda sid, data: cerebro.analyze(data)
)
monitor.start_watching()
```

When a finding with `high_value: true` is inserted:
1. Change Stream triggers callback
2. AI service (Cerebro) analyzes the finding
3. Autopilot logic can be triggered

## Performance Considerations

### Capped Collection Size

`telemetry_stream` is capped at 100MB (~1M documents). Oldest entries are automatically deleted.

To adjust:

```javascript
db.runCommand({
  collMod: "telemetry_stream",
  cappedSize: 209715200,  // 200MB
  cappedMax: 2000000
})
```

### Indexes

Automatically created:
- `sessions`: `session_id` (unique), `case_id`, `status`
- `telemetry_stream`: `(session_id, sequence)` (unique), `timestamp`, `high_value`
- `intel_objects`: `(value, type)` (unique), `last_seen`, `case_ids`

## Security

### Encryption at Rest

MongoDB Atlas encrypts data at rest by default. For additional encryption of sensitive fields (API keys):

```python
from cryptography.fernet import Fernet

# In your environment
export ENCRYPTION_KEY=$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')
```

Update `SessionEnvironment` to encrypt API keys before storage.

### Network Security

Callback listener binds to `127.0.0.1` only. For remote callbacks:
1. Use SSH tunneling
2. Or update to bind to specific interface with firewall rules

## Troubleshooting

### Connection Errors

```
ConnectionFailure: [Errno 111] Connection refused
```

**Solution**: Check MongoDB URI and password:

```python
from nexus_osint.services.config import ConfigService
config = ConfigService()
print(config.get_mongo_uri())
```

### Callback Not Received

**Check 1**: Is listener running?

```bash
netstat -an | grep 5555
```

**Check 2**: Test callback manually:

```bash
echo '{"session_id":"test","type":"log","data":{}}' | nc localhost 5555
```

**Check 3**: Check Unix socket permissions:

```bash
ls -l /tmp/nexus_callback.sock
# Should be writable
```

### Session Not Persisting

**Check**: Verify async event loop:

```python
import asyncio
print(asyncio.get_event_loop())
# Should not be None
```

## Next Steps

1. **UI Integration**: Connect `SessionPanel` widget to display live sessions
2. **Evidence Board**: Visualize deduplicated `intel_objects`
3. **Cerebro Integration**: Full AI-Pivot automation
4. **Encryption**: Implement field-level encryption for API keys

## API Reference

### CallbackListener

```python
listener = CallbackListener(
    mongo_uri="mongodb+srv://...",
    database_name="Nexus",
    socket_path="/tmp/nexus_callback.sock",
    port=5555
)

# Signals
listener.telemetry_received.connect(callback)  # (session_id, type, data)
listener.intel_discovered.connect(callback)    # (type, value, metadata)
listener.connection_status.connect(callback)   # (connected, message)

listener.start()
listener.stop()
```

### SessionPersistenceEngine

```python
engine = SessionPersistenceEngine(mongo_uri)

# Create session
await engine.create_session(session_id, case_id, plugin, target, ...)

# Capture snapshot
snapshot = await engine.capture_snapshot(session_id)

# Update status
await engine.update_session_status(session_id, SessionStatus.COMPLETED)

# Retrieve
session = await engine.get_session(session_id)
sessions = await engine.list_sessions(case_id="case_001", status=SessionStatus.RUNNING)
```

### KittyBridge

```python
bridge = KittyBridge(persistence_engine=engine)

# Signals
bridge.session_started.connect(callback)    # (session_id, plugin_name, target)
bridge.session_completed.connect(callback)  # (session_id, exit_code)
bridge.session_failed.connect(callback)     # (session_id, error)
bridge.session_zombie.connect(callback)     # (session_id)

# Launch with proxy
session = bridge.launch(plugin, target, case_id, proxy="socks5://localhost:9050")

# Terminate
bridge.terminate_session(session_id, force=True)
```
