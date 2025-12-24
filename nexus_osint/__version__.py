"""
NexusOSINT Version Information
"""

__version__ = "1.0.0"
__version_name__ = "Nexus Prime"
__build_date__ = "2024-12-24"
__git_commit__ = None  # Will be populated by CI/CD

# Version history
VERSION_HISTORY = {
    "1.0.0": {
        "name": "Nexus Prime",
        "date": "2024-12-24",
        "features": [
            "Enhanced Case Management UI with card grid",
            "Digital Twin Builder with Gemini AI",
            "Identity Forge with reverse image search",
            "MongoDB bidirectional communication",
            "Kitty Terminal integration",
            "Web Triage browser with OSINT context menu"
        ]
    }
}

def get_version_string() -> str:
    """Get formatted version string."""
    return f"v{__version__} ({__version_name__})"

def get_full_version_info() -> dict:
    """Get complete version information."""
    return {
        "version": __version__,
        "version_name": __version_name__,
        "build_date": __build_date__,
        "git_commit": __git_commit__,
        "history": VERSION_HISTORY
    }
