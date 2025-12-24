"""
Controller interfaces for Clean Architecture implementation.

This module defines the contracts that all controller implementations must follow,
enabling dependency inversion and easy mocking for tests.
"""

from nexus_osint.controllers.interfaces.i_plugin_controller import IPluginController
from nexus_osint.controllers.interfaces.i_database_controller import IDatabaseController
from nexus_osint.controllers.interfaces.i_session_controller import ISessionController

__all__ = [
    'IPluginController',
    'IDatabaseController',
    'ISessionController',
]
