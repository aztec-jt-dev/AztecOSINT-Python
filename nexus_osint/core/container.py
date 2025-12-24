"""
ServiceContainer - Dependency Injection Container

Implements the Inversion of Control (IoC) pattern for managing service lifecycles
and dependencies. Supports singleton and transient service registration.

Example Usage:
    container = ServiceContainer()
    
    # Register singleton service
    container.register(IDatabase, MongoDatabase, singleton=True)
    
    # Register transient service
    container.register(ILogger, FileLogger, singleton=False)
    
    # Register existing instance
    container.register_instance(IConfig, config_instance)
    
    # Resolve service
    db = container.resolve(IDatabase)
"""

from typing import TypeVar, Type, Dict, Any, Callable, Optional
from threading import Lock
import inspect


T = TypeVar('T')


class ServiceContainer:
    """
    Dependency Injection container for managing service lifecycles.
    
    Features:
    - Singleton and transient service registration
    - Constructor dependency injection
    - Thread-safe instance management
    - Lazy initialization
    """
    
    def __init__(self):
        """Initialize the service container."""
        self._services: Dict[Type, Dict[str, Any]] = {}
        self._instances: Dict[Type, Any] = {}
        self._lock = Lock()
    
    def register(
        self, 
        interface: Type[T], 
        implementation: Type[T], 
        singleton: bool = True
    ) -> None:
        """
        Register a service implementation for an interface.
        
        Args:
            interface: Interface type (abstract base class)
            implementation: Concrete implementation class
            singleton: If True, create single instance; if False, create new instance per resolve
            
        Example:
            container.register(IPluginController, PluginController, singleton=True)
        """
        with self._lock:
            self._services[interface] = {
                'implementation': implementation,
                'singleton': singleton,
                'factory': None
            }
    
    def register_factory(
        self,
        interface: Type[T],
        factory: Callable[['ServiceContainer'], T],
        singleton: bool = True
    ) -> None:
        """
        Register a factory function for creating service instances.
        
        Useful for complex initialization logic.
        
        Args:
            interface: Interface type
            factory: Factory function that takes ServiceContainer and returns instance
            singleton: If True, cache the result
            
        Example:
            def create_database(container):
                config = container.resolve(IConfig)
                return MongoDatabase(config.get('db_uri'))
            
            container.register_factory(IDatabase, create_database)
        """
        with self._lock:
            self._services[interface] = {
                'implementation': None,
                'singleton': singleton,
                'factory': factory
            }
    
    def register_instance(self, interface: Type[T], instance: T) -> None:
        """
        Register an existing instance.
        
        Always treated as singleton.
        
        Args:
            interface: Interface type
            instance: Pre-constructed instance
            
        Example:
            config = ConfigService()
            container.register_instance(IConfig, config)
        """
        with self._lock:
            self._instances[interface] = instance
    
    def resolve(self, interface: Type[T]) -> T:
        """
        Resolve and return an instance of the requested service.
        
        Args:
            interface: Interface type to resolve
            
        Returns:
            Service instance
            
        Raises:
            KeyError: If service not registered
            TypeError: If dependencies cannot be resolved
            
        Example:
            db_controller = container.resolve(IDatabaseController)
        """
        # Check if we already have an instance
        if interface in self._instances:
            return self._instances[interface]
        
        # Check if service is registered
        if interface not in self._services:
            raise KeyError(f"Service not registered: {interface.__name__}")
        
        service_config = self._services[interface]
        
        # Use factory if provided
        if service_config['factory']:
            instance = service_config['factory'](self)
        else:
            # Create instance using constructor injection
            implementation = service_config['implementation']
            instance = self._create_instance(implementation)
        
        # Cache if singleton
        if service_config['singleton']:
            with self._lock:
                self._instances[interface] = instance
        
        return instance
    
    def _create_instance(self, implementation: Type[T]) -> T:
        """
        Create an instance with automatic dependency injection.
        
        Inspects constructor parameters and resolves dependencies.
        
        Args:
            implementation: Class to instantiate
            
        Returns:
            Instance with dependencies injected
        """
        # Get constructor signature
        sig = inspect.signature(implementation.__init__)
        
        # Resolve dependencies
        kwargs = {}
        for param_name, param in sig.parameters.items():
            if param_name == 'self':
                continue
            
            # Check if parameter has type annotation
            if param.annotation != inspect.Parameter.empty:
                param_type = param.annotation
                
                # Try to resolve the dependency
                if param_type in self._services or param_type in self._instances:
                    kwargs[param_name] = self.resolve(param_type)
                elif param.default != inspect.Parameter.empty:
                    # Use default value if available
                    kwargs[param_name] = param.default
                else:
                    raise TypeError(
                        f"Cannot resolve dependency '{param_name}: {param_type.__name__}' "
                        f"for {implementation.__name__}"
                    )
            elif param.default != inspect.Parameter.empty:
                # Use default value
                kwargs[param_name] = param.default
        
        return implementation(**kwargs)
    
    def clear(self) -> None:
        """
        Clear all registrations and cached instances.
        
        Useful for testing.
        """
        with self._lock:
            self._services.clear()
            self._instances.clear()
    
    def has_service(self, interface: Type) -> bool:
        """
        Check if a service is registered.
        
        Args:
            interface: Interface type to check
            
        Returns:
            True if registered, False otherwise
        """
        return interface in self._services or interface in self._instances
