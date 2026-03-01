"""Hello World Plugin - Example plugin demonstrating the swims plugin interface.

This plugin serves as documentation and a template for plugin development.
It demonstrates:
- PLUGIN_META definition
- health_check() function
- COMMANDS dictionary with execute functions

To use this plugin:
1. Copy to ~/.config/swim/plugins/hello_plugin.py
2. Restart swims or send SIGHUP to reload
3. Check health: curl http://localhost:8018/health
4. Execute command: swim <host> hello:greet --name="World"
"""

from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

# Required: Plugin metadata
# - name: Unique identifier (alphanumeric + underscores)
# - version: Semantic version string
# - description: Human-readable description
# - author: Optional author info
PLUGIN_META = {
    "name": "hello",
    "version": "1.0.0",
    "description": "Hello World example plugin",
    "author": "Swim Team",
}


def health_check() -> HealthCheckResult:
    """Perform health check for this plugin.

    Returns:
        HealthCheckResult with status and optional metrics.
    """
    return HealthCheckResult(
        status=HealthStatus.HEALTHY,
        message="Hello plugin is ready",
        metrics={
            "greeting_count": 42,  # Example metric
        },
        warnings=[],  # Optional warnings (shown in verbose mode)
    )


def greet_command(name: str = "World") -> CommandResult:
    """Greet someone by name.

    Args:
        name: Name to greet (default: "World").

    Returns:
        CommandResult with greeting message.
    """
    greeting = f"Hello, {name}!"
    return CommandResult(
        success=True,
        message=greeting,
        data={"greeting": greeting, "name": name},
    )


def echo_command(message: str) -> CommandResult:
    """Echo a message back.

    Args:
        message: Message to echo.

    Returns:
        CommandResult with echoed message.
    """
    return CommandResult(
        success=True,
        message=f"Echo: {message}",
        data={"echoed": message},
    )


# Optional: Commands exposed by this plugin
# Each command is a dictionary with:
# - description: Human-readable description
# - arguments: List of argument definitions
# - execute: Function to call (receives kwargs matching arguments)
# - timeout_override: Optional custom timeout in seconds
COMMANDS = {
    "greet": {
        "description": "Greet someone by name",
        "arguments": [
            {
                "name": "name",
                "type": "string",
                "required": False,
                "default": "World",
                "description": "Name to greet",
            },
        ],
        "execute": greet_command,
    },
    "echo": {
        "description": "Echo a message back",
        "arguments": [
            {
                "name": "message",
                "type": "string",
                "required": True,
                "description": "Message to echo",
            },
        ],
        "execute": echo_command,
    },
}
