"""Plugin registry for discovering, loading, and managing plugins.

Provides the PluginRegistry class that handles:
- Plugin discovery from filesystem
- Plugin loading via importlib
- Plugin validation
- Hot-reload support
"""

from __future__ import annotations

import contextlib
import importlib.util
import inspect
import logging
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

from swim.core.version import check_min_version
from swim_server.plugins.base import (
    CommandArgument,
    CommandResult,
    HealthCheckResult,
    HealthStatus,
    Plugin,
    PluginCommand,
    PluginMeta,
    PluginStatus,
)
from swim_server.plugins.manifest import ManifestValidationError, load_manifest

logger = logging.getLogger(__name__)

# Validation patterns
NAME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")
COMMAND_NAME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]*$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+.*$")


class PluginValidationError(Exception):
    """Raised when plugin validation fails."""

    pass


class PluginLoadError(Exception):
    """Raised when plugin loading fails."""

    pass


class PluginConfigError(PluginValidationError):
    """Raised when plugin config fails schema validation."""

    pass


class DependencyError(PluginValidationError):
    """Raised when plugin dependency resolution fails."""

    pass


class DependencyCycleError(DependencyError):
    """Raised when a dependency cycle is detected."""

    pass


@dataclass
class PluginRegistry:
    """Central registry for all plugins.

    Manages plugin discovery, loading, and lifecycle.
    """

    plugin_dir: Path
    plugins: dict[str, Plugin] = field(default_factory=dict)
    load_errors: list[tuple[Path, str]] = field(default_factory=list)
    last_reload: datetime | None = None
    _executor: ThreadPoolExecutor | None = field(default=None, repr=False)
    plugin_timeout: float = 5.0
    command_timeout: float = 30.0
    plugins_config: dict[str, dict[str, Any]] = field(default_factory=dict)
    require_manifest: bool = False
    plugin_versions: dict[str, str] = field(default_factory=dict)
    _dependency_graph: dict[str, list[str]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        """Initialize the thread pool executor."""
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=10)

    def discover(self) -> list[Path]:
        """Discover plugin files in the plugin directory.

        Scans the plugin directory for .py files, excluding __init__.py
        and files starting with underscore.

        Returns:
            List of paths to discovered plugin files.
        """
        if not self.plugin_dir.exists():
            logger.warning(f"Plugin directory does not exist: {self.plugin_dir}")
            return []

        plugins: list[Path] = []
        for path in self.plugin_dir.glob("*.py"):
            if path.name.startswith("_"):
                continue
            plugins.append(path)

        logger.info(f"Discovered {len(plugins)} plugin files in {self.plugin_dir}")
        return plugins

    def load(self, plugin_path: Path) -> Plugin:
        """Load a single plugin from file.

        Args:
            plugin_path: Path to the plugin file.

        Returns:
            Loaded Plugin instance.

        Raises:
            PluginLoadError: If plugin loading fails.
            PluginValidationError: If plugin validation fails.
        """
        logger.info(f"Loading plugin from {plugin_path}")

        try:
            module = self._import_module(plugin_path)
        except Exception as e:
            raise PluginLoadError(f"Failed to import plugin: {e}") from e

        try:
            meta = self._extract_metadata(module, plugin_path)
        except PluginValidationError:
            raise
        except Exception as e:
            raise PluginValidationError(f"Failed to extract metadata: {e}") from e

        # Check for duplicate plugin names
        if meta.name in self.plugins:
            raise PluginValidationError(
                f"Plugin with name '{meta.name}' already loaded from {self.plugins[meta.name].file_path}"
            )

        # Extract health check function
        health_check = self._extract_health_check(module)

        # Extract commands
        commands = self._extract_commands(module, meta.name)

        # Extract and apply config
        configure_fn = self._extract_configure_fn(module)
        set_logger_fn = self._extract_set_logger_fn(module)

        # Load manifest sidecar (required if configured)
        try:
            manifest = load_manifest(plugin_path, require=self.require_manifest)
        except ManifestValidationError as e:
            raise PluginValidationError(
                f"Plugin manifest validation failed: {e}"
            ) from e

        # Validate version pinning if configured
        if manifest and meta.name in self.plugin_versions:
            pinned_version = self.plugin_versions[meta.name]
            if manifest.version != pinned_version:
                raise PluginValidationError(
                    f"Plugin '{meta.name}' version '{manifest.version}' does not match "
                    f"pinned version '{pinned_version}' in config"
                )

        # Check dependencies if manifest exists
        if manifest and manifest.dependencies:
            self._check_dependencies(meta.name, manifest.dependencies)

        # If manifest is required, validate it matches PLUGIN_META
        if self.require_manifest and manifest:
            if manifest.name != meta.name:
                raise PluginValidationError(
                    f"Manifest name '{manifest.name}' does not match PLUGIN_META name '{meta.name}'"
                )
            if manifest.version != meta.version:
                raise PluginValidationError(
                    f"Manifest version '{manifest.version}' does not match PLUGIN_META version '{meta.version}'"
                )

            # Check minimum swims version requirement
            if manifest.min_swims:
                try:
                    # Get current swims version from __init__
                    from swim_server import __version__ as server_version

                    meets_req, msg = check_min_version(
                        manifest.min_swims, server_version
                    )
                    if not meets_req:
                        raise PluginValidationError(
                            f"Plugin '{manifest.name}' requires swims {manifest.min_swims}, "
                            f"but running {server_version}"
                        )
                except ImportError:
                    # Version not available, skip check
                    pass

        # Merge manifest config defaults under plugins_config (user values win)
        effective_user_cfg: dict[str, Any] | None = None
        if manifest and manifest.config_defaults:
            merged = dict(manifest.config_defaults)
            merged.update(self.plugins_config.get(meta.name, {}))
            effective_user_cfg = merged

        # Apply plugin config (pass merged config explicitly if manifest defaults present)
        self._apply_plugin_config(
            module, meta.name, configure_fn, user_cfg=effective_user_cfg
        )

        # Inject logger
        if set_logger_fn is not None:
            plugin_logger = logging.getLogger(f"swim_plugins.{meta.name}")
            set_logger_fn(plugin_logger)

        plugin = Plugin(
            meta=meta,
            module=module,
            file_path=plugin_path,
            health_check=health_check,
            commands=commands,
            config_schema=getattr(module, "CONFIG_SCHEMA", None),
            configure_fn=configure_fn,
            set_logger_fn=set_logger_fn,
            manifest=manifest,
            status=PluginStatus.LOADED,
        )

        self.plugins[meta.name] = plugin
        logger.info(f"Loaded plugin: {meta.name} v{meta.version}")
        return plugin

    def unload(self, name: str) -> bool:
        """Unload a plugin by name.

        Args:
            name: Name of the plugin to unload.

        Returns:
            True if plugin was unloaded, False if not found.
        """
        if name not in self.plugins:
            return False

        plugin = self.plugins.pop(name)

        # Remove from sys.modules if present
        module_name = plugin.module.__name__
        if module_name in sys.modules:
            del sys.modules[module_name]

        logger.info(f"Unloaded plugin: {name}")
        return True

    def _build_dependency_graph(self, plugins: list[Path]) -> dict[str, list[str]]:
        """Build dependency graph from discovered plugin files.

        Args:
            plugins: List of plugin file paths.

        Returns:
            Dictionary mapping plugin name to list of dependency names.
        """
        graph: dict[str, list[str]] = {}

        for plugin_path in plugins:
            manifest = load_manifest(plugin_path, require=False)
            # Use manifest name if available, otherwise use file stem
            plugin_name = (
                manifest.name if manifest and manifest.name else plugin_path.stem
            )
            if manifest and manifest.dependencies:
                graph[plugin_name] = manifest.dependencies
            else:
                graph[plugin_name] = []

        return graph

    def _topological_sort(self, graph: dict[str, list[str]]) -> list[str]:
        """Perform topological sort on dependency graph.

        Args:
            graph: Dependency graph mapping plugin name to dependencies.

        Returns:
            List of plugin names in load order (dependencies first).

        Raises:
            DependencyCycleError: If a dependency cycle is detected.
        """
        visited: set[str] = set()
        temp_visited: set[str] = set()
        result: list[str] = []

        def visit(node: str) -> None:
            if node in temp_visited:
                raise DependencyCycleError(
                    f"Dependency cycle detected involving plugin '{node}'"
                )
            if node in visited:
                return

            temp_visited.add(node)

            for dep in graph.get(node, []):
                visit(dep)

            temp_visited.remove(node)
            visited.add(node)
            result.append(node)

        for node in graph:
            if node not in visited:
                visit(node)

        return result

    def _check_dependencies(self, plugin_name: str, dependencies: list[str]) -> None:
        """Check that plugin dependencies are satisfied.

        Args:
            plugin_name: Name of the plugin being checked.
            dependencies: List of required dependency names.

        Raises:
            DependencyError: If a dependency is not found.
        """
        for dep in dependencies:
            if dep not in self.plugins:
                raise DependencyError(
                    f"Plugin '{plugin_name}' requires '{dep}', but it is not loaded"
                )

    def reload_all(self) -> tuple[int, int]:
        """Reload all plugins from disk.

        If all plugins fail to load (loaded == 0, errors > 0), restores the
        previously loaded set from their file paths (best-effort rollback).

        Returns:
            Tuple of (loaded_count, error_count).

        Raises:
            DependencyCycleError: If a dependency cycle is detected.
        """
        logger.info("Reloading all plugins")

        # Snapshot current plugin objects for rollback (preserves in-memory state)
        snapshot: dict[str, Plugin] = dict(self.plugins)

        # Clear current plugins
        for name in list(self.plugins.keys()):
            self.unload(name)

        self.load_errors.clear()

        # Discover plugins and build dependency graph
        plugin_paths = self.discover()
        if not plugin_paths:
            self.last_reload = datetime.now(UTC)
            logger.info("No plugins to load")
            return 0, 0

        # Build dependency graph and resolve load order
        try:
            dep_graph = self._build_dependency_graph(plugin_paths)
            load_order = self._topological_sort(dep_graph)
            logger.info(f"Plugin load order: {' -> '.join(load_order)}")
        except DependencyCycleError as e:
            logger.error(f"Dependency cycle detected: {e}")
            # Restore snapshot on cycle error
            self._restore_snapshot(snapshot)
            raise

        # Create ordered mapping from name to path
        name_to_path: dict[str, Path] = {}
        for path in plugin_paths:
            manifest = load_manifest(path, require=False)
            name = manifest.name if manifest and manifest.name else path.stem
            name_to_path[name] = path

        # Load plugins in dependency order
        loaded = 0
        errors = 0

        for plugin_name in load_order:
            plugin_path = name_to_path.get(plugin_name)
            if not plugin_path:
                logger.warning(
                    f"Plugin '{plugin_name}' not found in discovered plugins"
                )
                continue

            try:
                self.load(plugin_path)
                loaded += 1
            except PluginConfigError:
                raise  # Config errors are fatal — operator must fix their config
            except (PluginLoadError, PluginValidationError) as e:
                logger.error(f"Failed to load plugin {plugin_path}: {e}")
                self.load_errors.append((plugin_path, str(e)))
                errors += 1

        self.last_reload = datetime.now(UTC)
        logger.info(f"Reload complete: {loaded} loaded, {errors} errors")

        # Catastrophic failure: all plugins failed — attempt rollback
        if loaded == 0 and errors > 0 and snapshot:
            logger.critical(
                "All plugins failed to load — attempting rollback from snapshot"
            )
            self._restore_snapshot(snapshot)

        return loaded, errors

    def _restore_snapshot(self, snapshot: dict[str, Plugin]) -> None:
        """Restore plugins from a previously snapshotted dict of Plugin objects.

        Best-effort: restores directly from in-memory Plugin objects without
        re-importing from disk, so a broken file on disk does not prevent rollback.

        Args:
            snapshot: Mapping of plugin name -> Plugin object from the previous load.
        """
        self.plugins.clear()
        self.load_errors.clear()
        for name, plugin in snapshot.items():
            self.plugins[name] = plugin
            logger.info(f"Rollback: restored plugin {name}")

    def get(self, name: str) -> Plugin | None:
        """Get a plugin by name.

        Args:
            name: Name of the plugin.

        Returns:
            Plugin if found, None otherwise.
        """
        return self.plugins.get(name)

    def list_plugins(self) -> list[Plugin]:
        """List all loaded plugins.

        Returns:
            List of all loaded plugins.
        """
        return list(self.plugins.values())

    def run_all_health_checks(
        self, timeout: float | None = None
    ) -> list[tuple[Plugin, HealthCheckResult]]:
        """Run all plugin health checks in parallel.

        Submits all health checks concurrently, then collects results within
        a shared wall-clock deadline. Total time is max(plugin times) instead
        of sum(plugin times).

        Args:
            timeout: Per-plugin timeout budget in seconds (uses default if None).

        Returns:
            List of (plugin, result) tuples in plugin registration order.
        """
        plugins = self.list_plugins()
        if not plugins:
            return []

        effective_timeout = timeout or self.plugin_timeout
        deadline = time.perf_counter() + effective_timeout

        assert self._executor is not None, "Executor not initialized"
        # Split into plugins with and without health checks
        with_check = [
            (p, self._executor.submit(p.health_check))
            for p in plugins
            if p.health_check is not None
        ]
        without_check = [p for p in plugins if p.health_check is None]

        results: list[tuple[Plugin, HealthCheckResult]] = []

        for plugin, future in with_check:
            start = time.perf_counter()
            remaining = max(0.0, deadline - start)
            try:
                result = future.result(timeout=remaining)
                result.duration_ms = (time.perf_counter() - start) * 1000
            except FuturesTimeoutError:
                result = HealthCheckResult(
                    status=HealthStatus.TIMEOUT,
                    message=f"Health check timed out after {effective_timeout}s",
                    duration_ms=(time.perf_counter() - start) * 1000,
                )
            except Exception as e:
                result = HealthCheckResult(
                    status=HealthStatus.ERROR,
                    message=f"Health check error: {e}",
                    duration_ms=(time.perf_counter() - start) * 1000,
                )
            results.append((plugin, result))

        for plugin in without_check:
            results.append(
                (
                    plugin,
                    HealthCheckResult(
                        status=HealthStatus.HEALTHY,
                        message="No health check defined",
                    ),
                )
            )

        return results

    def run_health_check(
        self, plugin: Plugin, timeout: float | None = None
    ) -> HealthCheckResult:
        """Run a plugin's health check with timeout.

        Args:
            plugin: The plugin to check.
            timeout: Timeout in seconds (uses default if None).

        Returns:
            HealthCheckResult from the plugin.
        """
        if plugin.health_check is None:
            return HealthCheckResult(
                status=HealthStatus.HEALTHY,
                message="No health check defined",
            )

        timeout = timeout or self.plugin_timeout

        start_time = time.perf_counter()
        try:
            future = self._executor.submit(plugin.health_check)
            result = future.result(timeout=timeout)
            duration_ms = (time.perf_counter() - start_time) * 1000
            result.duration_ms = duration_ms
            return result
        except FuturesTimeoutError:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return HealthCheckResult(
                status=HealthStatus.TIMEOUT,
                message=f"Health check timed out after {timeout}s",
                duration_ms=duration_ms,
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"Health check error: {e}",
                duration_ms=duration_ms,
            )

    def execute_command(
        self,
        plugin_name: str,
        command_name: str,
        args: dict[str, Any],
        timeout: float | None = None,
    ) -> CommandResult:
        """Execute a plugin command with timeout.

        Args:
            plugin_name: Name of the plugin.
            command_name: Name of the command.
            args: Command arguments.
            timeout: Timeout in seconds (uses command default if None).

        Returns:
            CommandResult from the command execution.
        """
        plugin = self.get(plugin_name)
        if plugin is None:
            return CommandResult(
                success=False,
                message=f"Plugin not found: {plugin_name}",
                exit_code=1,
            )

        command = plugin.commands.get(command_name)
        if command is None:
            return CommandResult(
                success=False,
                message=f"Command not found: {command_name}",
                exit_code=1,
            )

        # Validate arguments
        is_valid, error = command.validate_args(args)
        if not is_valid:
            return CommandResult(
                success=False,
                message=error,
                exit_code=1,
            )

        # Determine timeout
        if timeout is None:
            timeout = command.timeout_override or self.command_timeout

        if command.execute is None:
            return CommandResult(
                success=False,
                message="Command has no execute function",
                exit_code=1,
            )

        start_time = time.perf_counter()
        cancel_event: threading.Event | None = None
        try:
            # Detect if command accepts _cancel for cooperative cancellation
            sig = inspect.signature(command.execute)
            uses_cancel = "_cancel" in sig.parameters

            if uses_cancel:
                cancel_event = threading.Event()
                future = self._executor.submit(
                    command.execute, _cancel=cancel_event, **args
                )
            else:
                future = self._executor.submit(command.execute, **args)

            result = future.result(timeout=timeout)
            duration_ms = (time.perf_counter() - start_time) * 1000
            result.duration_ms = duration_ms
            return result
        except FuturesTimeoutError:
            if cancel_event is not None:
                cancel_event.set()
                with contextlib.suppress(Exception):
                    future.result(timeout=2.0)  # wait up to 2s for cooperative exit
            duration_ms = (time.perf_counter() - start_time) * 1000
            return CommandResult(
                success=False,
                message=f"Command timed out after {timeout}s",
                exit_code=124,
                duration_ms=duration_ms,
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return CommandResult(
                success=False,
                message=f"Command error: {e}",
                exit_code=1,
                duration_ms=duration_ms,
            )

    def get_all_commands(self) -> list[dict[str, Any]]:
        """Get all commands from all plugins.

        Returns:
            List of command dictionaries with plugin info.
        """
        commands = []
        for plugin in self.plugins.values():
            for cmd in plugin.commands.values():
                commands.append(
                    {
                        "plugin": plugin.meta.name,
                        "command": cmd.name,
                        "description": cmd.description,
                        "arguments": [arg.to_dict() for arg in cmd.arguments],
                    }
                )
        return commands

    def _resolve_load_order(self) -> list[str]:
        """Resolve optimal plugin load order based on dependencies.

        Returns:
            List of plugin names in dependency-respecting order.
        """
        # Topological sort of dependency graph
        visited: set[str] = set()
        order: list[str] = []

        def visit(name: str) -> None:
            if name in visited:
                return
            visited.add(name)
            # Visit dependencies first
            for dep in self._dependency_graph.get(name, []):
                if dep in self.plugins:
                    visit(dep)
            order.append(name)

        for name in self.plugins:
            visit(name)

        return order

    def shutdown(self) -> None:
        """Shutdown the registry and release resources."""
        if self._executor:
            self._executor.shutdown(wait=False)
            self._executor = None

    def _import_module(self, plugin_path: Path) -> ModuleType:
        """Import a module from file path.

        Args:
            plugin_path: Path to the Python file.

        Returns:
            Loaded module.
        """
        module_name = f"swim_plugins.{plugin_path.stem}"

        spec = importlib.util.spec_from_file_location(module_name, plugin_path)
        if spec is None or spec.loader is None:
            raise PluginLoadError(f"Could not create module spec for {plugin_path}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        return module

    def _extract_metadata(self, module: ModuleType, plugin_path: Path) -> PluginMeta:
        """Extract and validate plugin metadata.

        Args:
            module: The loaded module.
            plugin_path: Path to the plugin file (for error messages).

        Returns:
            Validated PluginMeta.

        Raises:
            PluginValidationError: If metadata is invalid.
        """
        if not hasattr(module, "PLUGIN_META"):
            raise PluginValidationError("Plugin must define PLUGIN_META dict")

        meta_dict = module.PLUGIN_META
        if not isinstance(meta_dict, dict):
            raise PluginValidationError("PLUGIN_META must be a dict")

        # Validate required fields
        name = meta_dict.get("name")
        if not name:
            raise PluginValidationError("PLUGIN_META must include 'name'")
        if not NAME_PATTERN.match(name):
            raise PluginValidationError(
                f"Invalid plugin name '{name}': must start with letter, contain only alphanumeric and underscores"
            )

        version = meta_dict.get("version")
        if not version:
            raise PluginValidationError("PLUGIN_META must include 'version'")
        if not VERSION_PATTERN.match(version):
            raise PluginValidationError(
                f"Invalid version '{version}': must be semver format (e.g., 1.0.0)"
            )

        description = meta_dict.get("description")
        if not description:
            raise PluginValidationError("PLUGIN_META must include 'description'")

        return PluginMeta(
            name=name,
            version=version,
            description=description,
            author=meta_dict.get("author"),
        )

    def _extract_health_check(self, module: ModuleType) -> Any:
        """Extract health check function from module.

        Args:
            module: The loaded module.

        Returns:
            Health check callable or None.
        """
        health_check = getattr(module, "health_check", None)
        if health_check is not None and not callable(health_check):
            logger.warning(f"Plugin {module.__name__} has non-callable health_check")
            return None
        return health_check

    def _extract_configure_fn(self, module: ModuleType) -> Any:
        """Extract optional configure() function from module."""
        fn = getattr(module, "configure", None)
        if fn is not None and not callable(fn):
            logger.warning(f"Plugin {module.__name__} has non-callable configure")
            return None
        return fn

    def _extract_set_logger_fn(self, module: ModuleType) -> Any:
        """Extract optional set_logger() function from module."""
        fn = getattr(module, "set_logger", None)
        if fn is not None and not callable(fn):
            logger.warning(f"Plugin {module.__name__} has non-callable set_logger")
            return None
        return fn

    def _apply_plugin_config(
        self,
        module: ModuleType,
        plugin_name: str,
        configure_fn: Any,
        user_cfg: dict[str, Any] | None = None,
    ) -> None:
        """Validate and apply plugin config, then call configure().

        Args:
            module: The loaded plugin module.
            plugin_name: Name of the plugin (for error messages).
            configure_fn: The configure() callable from the plugin.
            user_cfg: Merged config to apply. If None, uses self.plugins_config.get(plugin_name).
                      Passed explicitly when manifest config_defaults need to be merged first.
        """
        schema = getattr(module, "CONFIG_SCHEMA", None)
        if schema is None or configure_fn is None:
            return

        if user_cfg is None:
            user_cfg = self.plugins_config.get(plugin_name, {})

        # Validate no unknown keys
        for key in user_cfg:
            if key not in schema:
                raise PluginConfigError(
                    f"Plugin '{plugin_name}' config: unknown key '{key}'. "
                    f"Valid keys: {list(schema.keys())}"
                )

        # Build final config with defaults + user overrides
        final_cfg: dict[str, Any] = {}
        for key, field_def in schema.items():
            if key in user_cfg:
                value = user_cfg[key]
                expected = field_def["type"]
                if not isinstance(value, expected):
                    raise PluginConfigError(
                        f"Plugin '{plugin_name}' config: '{key}' must be {expected.__name__}, "
                        f"got {type(value).__name__}"
                    )
                final_cfg[key] = value
            elif "default" in field_def:
                final_cfg[key] = field_def["default"]
            else:
                raise PluginConfigError(
                    f"Plugin '{plugin_name}' config: required key '{key}' not provided"
                )

        configure_fn(final_cfg)

    def _extract_commands(
        self, module: ModuleType, plugin_name: str
    ) -> dict[str, PluginCommand]:
        """Extract commands from module.

        Args:
            module: The loaded module.
            plugin_name: Name of the plugin (for logging).

        Returns:
            Dictionary of command name -> PluginCommand.
        """
        commands_dict = getattr(module, "COMMANDS", None)
        if commands_dict is None:
            return {}

        if not isinstance(commands_dict, dict):
            logger.warning(f"Plugin {plugin_name} COMMANDS must be a dict")
            return {}

        commands: dict[str, PluginCommand] = {}
        for cmd_name, cmd_def in commands_dict.items():
            if not COMMAND_NAME_PATTERN.match(cmd_name):
                logger.warning(
                    f"Invalid command name '{cmd_name}' in plugin {plugin_name}"
                )
                continue

            if not isinstance(cmd_def, dict):
                logger.warning(f"Command {cmd_name} definition must be a dict")
                continue

            # Extract command definition
            description = cmd_def.get("description", "")
            execute_fn = cmd_def.get("execute")
            timeout_override = cmd_def.get("timeout_override")

            if execute_fn is not None and not callable(execute_fn):
                logger.warning(f"Command {cmd_name} execute must be callable")
                continue

            # Extract arguments
            args_defs = cmd_def.get("arguments", [])
            arguments: list[CommandArgument] = []
            for arg_def in args_defs:
                if isinstance(arg_def, dict):
                    arguments.append(
                        CommandArgument(
                            name=arg_def.get("name", ""),
                            type=arg_def.get("type", "string"),
                            required=arg_def.get("required", True),
                            default=arg_def.get("default"),
                            description=arg_def.get("description", ""),
                        )
                    )

            commands[cmd_name] = PluginCommand(
                name=cmd_name,
                description=description,
                arguments=arguments,
                execute=execute_fn,
                timeout_override=timeout_override,
            )

        return commands
