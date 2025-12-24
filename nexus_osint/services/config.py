import os
import json
from pathlib import Path
from typing import Any, Dict

class ConfigService:
    """
    Manages persistent application configuration stored in the user's home directory.
    Follows XDG Desktop standards for Linux.
    """
    APP_NAME = "nexus_osint"
    
    def __init__(self):
        self.config_dir = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / self.APP_NAME
        self.config_file = self.config_dir / "config.json"
        self.defaults = {
            "db_host": "aztecosint.lnvc8ed.mongodb.net",
            "db_user": "aztecjt_db_user",
            "db_pass": "", # Password to be entered by user
            "db_name": "AztecOSINT",
            "local_db": "mongodb://localhost:27017/",
            "use_atlas": True,
            "agent_location": {"lat": 13.7563, "lon": 100.5018},
            "longdo_key": "3e9c595a84c02e4dd26a645bca3eba50",
            "ui_scaling": 1.0,
            "logo_path": "",
            "notifications_enabled": True,
            "current_user": "aztecinfosec@proton.me",
            "users": [
                {"username": "aztecinfosec@proton.me", "role": "SuperAdmin"},
                {"username": "jonny.townsend@gmail.com", "role": "General User"}
            ],
            "api_keys": {
                "shodan": "",
                "alienvault_otx": "",
                "abuseipdb": "",
                "virustotal": "",
                "maxmind_license": "",
                "whois_xml": "",
                "gemini": "AIzaSyDOaHG1UP9MNOYoW6C4lLEnwwfqy87Z2U8"
            },
            "ai_config": {
                "enabled": True,
                "provider": "gemini",
                "api_key": "AIzaSyDOaHG1UP9MNOYoW6C4lLEnwwfqy87Z2U8",
                "endpoint_url": "https://generativelanguage.googleapis.com",
                "chat_model": "gemini-1.5-flash",
                "vision_model": "gemini-1.5-pro-latest",
                "timeout_seconds": 60,
                "max_retries": 3,
                "logging_level": "INFO"
            },
            "rate_limits": {
                "requests_per_minute": 30
            }
        }
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Loads config from disk or returns defaults."""
        if not self.config_file.exists():
            return self.defaults.copy()
        
        try:
            with open(self.config_file, 'r') as f:
                data = json.load(f)
                # Merge with defaults to ensure new keys exist
                return {**self.defaults, **data}
        except Exception as e:
            print(f"Error loading config: {e}")
            return self.defaults.copy()

    def save(self) -> bool:
        """Saves current config to disk."""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            # Ensure directory is 0700
            os.chmod(self.config_dir, 0o700)
            
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=4)
            
            # Ensure file is 0600
            os.chmod(self.config_file, 0o600)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False

    def get(self, key: str) -> Any:
        return self.config.get(key, self.defaults.get(key))

    def set(self, key: str, value: Any):
        self.config[key] = value
    
    def get_mongo_uri(self) -> str:
        """
        Build MongoDB connection URI from configuration.
        
        Returns:
            MongoDB connection string (Atlas or local)
        """
        if self.get("use_atlas"):
            host = self.get("db_host")
            user = self.get("db_user")
            pw = self.get("db_pass")
            
            if not pw:
                # Try environment variable
                pw = os.environ.get("MONGO_PASSWORD", "")
            
            if user and pw:
                return f"mongodb+srv://{user}:{pw}@{host}/?retryWrites=true&w=majority"
            else:
                return f"mongodb+srv://{host}/?retryWrites=true&w=majority"
        else:
            return self.get("local_db")
