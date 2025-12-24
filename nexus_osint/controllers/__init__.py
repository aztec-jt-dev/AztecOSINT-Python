"""
Controllers package for NexusOSINT.

Implements Clean Architecture with specialized controllers following SOLID principles.
"""

from nexus_osint.controllers.main_controller import MainController
from nexus_osint.controllers.plugin_controller import PluginController
from nexus_osint.controllers.database_controller import DatabaseController
from nexus_osint.controllers.session_controller import SessionController

__all__ = [
    'MainController',
    'PluginController',
    'DatabaseController',
    'SessionController',
]
