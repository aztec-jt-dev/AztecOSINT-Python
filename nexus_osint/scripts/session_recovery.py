"""
Session Recovery Utility - Restore Kitty environment from MongoDB.

Usage:
    python -m nexus_osint.scripts.session_recovery <session_id>
    
This script:
1. Fetches session document from MongoDB
2. Recreates the Kitty terminal environment
3. Restores working directory, environment variables, and proxy settings
4. Optionally replays the terminal scrollback for review
"""

import asyncio
import argparse
import sys
import os
import subprocess
import tempfile
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from nexus_osint.services.session_persistence import SessionPersistenceEngine
from nexus_osint.services.config import ConfigService


async def recover_session(session_id: str, replay_mode: bool = False):
    """
    Recover and restore a session from MongoDB.
    
    Args:
        session_id: Session to recover
        replay_mode: If True, display scrollback in terminal; if False, just restore env
    """
    # Get MongoDB URI from config
    config = ConfigService()
    mongo_uri = config.get_mongo_uri()
    
    if not mongo_uri:
        print("❌ MongoDB configuration not found")
        return 1
    
    # Initialize persistence engine
    engine = SessionPersistenceEngine(mongo_uri)
    await engine.connect()
    
    # Fetch session
    session = await engine.get_session(session_id)
    if not session:
        print(f"❌ Session not found: {session_id}")
        return 1
    
    print(f"✅ Found session: {session.plugin_name} → {session.target}")
    print(f"   Status: {session.status.value}")
    print(f"   Case: {session.case_id}")
    print(f"   Started: {session.started_at}")
    
    # Recover environment
    env_dict = await engine.recover_session_environment(session_id)
    print(f"\n🔧 Environment variables: {len(env_dict)} vars")
    for key in env_dict.keys():
        if "KEY" in key or "TOKEN" in key or "SECRET" in key:
            print(f"   {key}=***REDACTED***")
        else:
            print(f"   {key}={env_dict[key]}")
    
    # Replay mode: Show scrollback
    if replay_mode and session.last_snapshot:
        print("\n📜 Replaying terminal scrollback...")
        print("=" * 80)
        print(session.last_snapshot.scrollback_buffer)
        print("=" * 80)
        
        if session.last_snapshot.exit_code is not None:
            print(f"\n Exit Code: {session.last_snapshot.exit_code}")
    
    # Restore environment in new Kitty tab
    print(f"\n🚀 Restoring environment in Kitty terminal...")
    
    # Create temporary script to source environment
    env_script = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.sh')
    env_script.write("#!/bin/bash\n\n")
    env_script.write(f"# Recovered session: {session_id}\n")
    env_script.write(f"# Plugin: {session.plugin_name} v{session.plugin_version}\n")
    env_script.write(f"# Target: {session.target}\n\n")
    
    # Export environment variables
    for key, value in env_dict.items():
        env_script.write(f"export {key}='{value}'\n")
    
    env_script.write(f"\ncd '{session.working_dir}'\n")
    env_script.write("\necho '✅ Session environment restored'\n")
    env_script.write(f"echo 'Session ID: {session_id}'\n")
    env_script.write(f"echo 'Plugin: {session.plugin_name}'\n")
    env_script.write(f"echo 'Target: {session.target}'\n")
    env_script.write(f"echo 'Output Dir: {session.output_dir}'\n")
    env_script.write("\nbash\n")  # Start interactive shell
    env_script.close()
    
    os.chmod(env_script.name, 0o755)
    
    # Launch Kitty with restored environment
    kitty_cmd = [
        "kitty",
        "@", "launch",
        "--type=tab",
        f"--tab-title=Recovered: {session_id}",
        f"--cwd={session.working_dir}",
        "--hold",
        "bash", env_script.name
    ]
    
    try:
        subprocess.run(kitty_cmd, check=True)
        print(f"✅ Session restored in Kitty!")
        print(f"   Working directory: {session.working_dir}")
        print(f"   Output directory: {session.output_dir}")
        
        # Clean up temp script after a delay
        await asyncio.sleep(5)
        os.unlink(env_script.name)
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to launch Kitty: {e}")
        os.unlink(env_script.name)
        return 1
    except FileNotFoundError:
        print("❌ Kitty not found. Is it installed?")
        os.unlink(env_script.name)
        return 1
    
    engine.close()
    return 0


async def list_recoverable_sessions(case_id: str = None):
    """List all sessions that can be recovered."""
    config = ConfigService()
    mongo_uri = config.get_mongo_uri()
    
    if not mongo_uri:
        print("❌ MongoDB configuration not found")
        return 1
    
    engine = SessionPersistenceEngine(mongo_uri)
    await engine.connect()
    
    sessions = await engine.list_sessions(case_id=case_id, limit=100)
    
    if not sessions:
        print("No sessions found")
        return 0
    
    print(f"\n📋 Recoverable Sessions ({len(sessions)}):\n")
    print(f"{'SESSION ID':<30} {'PLUGIN':<15} {'TARGET':<20} {'STATUS':<12} {'STARTED':<20}")
    print("=" * 100)
    
    for session in sessions:
        started = session.started_at.strftime("%Y-%m-%d %H:%M:%S")
        print(f"{session.session_id:<30} {session.plugin_name:<15} {session.target:<20} {session.status.value:<12} {started:<20}")
    
    print(f"\nTo recover a session: python -m nexus_osint.scripts.session_recovery <session_id>\n")
    
    engine.close()
    return 0


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Session Recovery Utility - Restore Kitty environment from MongoDB"
    )
    parser.add_argument(
        "session_id",
        nargs="?",
        help="Session ID to recover (omit to list all sessions)"
    )
    parser.add_argument(
        "--replay",
        action="store_true",
        help="Replay terminal scrollback before restoring"
    )
    parser.add_argument(
        "--case",
        help="Filter sessions by case ID"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all recoverable sessions"
    )
    
    args = parser.parse_args()
    
    if args.list or not args.session_id:
        return asyncio.run(list_recoverable_sessions(case_id=args.case))
    else:
        return asyncio.run(recover_session(args.session_id, replay_mode=args.replay))


if __name__ == "__main__":
    sys.exit(main())
