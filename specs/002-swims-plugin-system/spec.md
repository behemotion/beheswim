# Feature Specification: Swims Plugin System & Global Configuration

**Feature Branch**: `002-swims-plugin-system`
**Created**: 2025-11-30
**Status**: Draft
**Input**: User description: "swims plugin tool we need to provide swims command with plugin interface and guidelines to write multiple plugins for it since tools monitored on the server side may be different, and users will need to get health checks for different services and different applications. we need to make swims architecture robust and its api work in various situations. endpoints should provide verbose healthchecks as option. and user should be able to change its port in swim config. so we need a swim config command with swim global settings."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Plugin Developer Creates Custom Health Check Plugin (Priority: P1)

A developer needs to monitor a custom application (e.g., PostgreSQL, Redis, Docker containers, or a proprietary service) running on a server. They write a plugin following the swims plugin guidelines that provides health check data for their specific service.

**Why this priority**: Without plugins, swims is limited to built-in metrics. Plugins are the core extensibility mechanism that allows swims to work with any service, making it valuable across diverse environments.

**Independent Test**: Can be fully tested by creating a simple plugin that checks a file's existence or a port's availability, loading it into swims, and verifying it appears in health check output.

**Acceptance Scenarios**:

1. **Given** a developer has written a plugin following the plugin specification, **When** they place the plugin file in the designated plugin directory, **Then** swims discovers and loads the plugin automatically on next startup.

2. **Given** a plugin is loaded, **When** swims performs a health check, **Then** the plugin's health data is included in the combined health check response.

3. **Given** a plugin has an error during initialization, **When** swims starts, **Then** swims logs the error, disables that plugin, and continues running with other plugins.

4. **Given** a plugin takes too long to respond, **When** swims requests health data, **Then** the plugin is timed out and marked as unhealthy without blocking other plugins.

---

### User Story 2 - System Admin Requests Verbose Health Checks (Priority: P1)

A system administrator troubleshooting an issue needs detailed health information beyond the basic status. They request verbose health check output to see extended diagnostics, timing information, and detailed metrics from all plugins.

**Why this priority**: Verbose health checks are essential for debugging and detailed monitoring. Without them, administrators cannot diagnose issues effectively.

**Independent Test**: Can be tested by calling the health endpoint with a verbose flag and verifying additional diagnostic information is returned.

**Acceptance Scenarios**:

1. **Given** swims is running with plugins loaded, **When** a client requests health check with verbose option, **Then** the response includes detailed metrics, response times, and diagnostic messages from each plugin.

2. **Given** verbose mode is enabled, **When** a plugin reports warnings (not failures), **Then** the verbose output includes warning details that would be hidden in non-verbose mode.

3. **Given** verbose mode is enabled, **When** health check completes, **Then** the response includes timing breakdown for each plugin's response time.

---

### User Story 3 - User Configures Swims Port via Swim Config (Priority: P1)

A user needs to change the default port that swims runs on because port 8080 conflicts with another service. They use the `swim config` command to set the port globally, and when connecting to servers, swims uses this configured port.

**Why this priority**: Port configuration is essential for real-world deployment where default ports often conflict. Without configurable ports, swims cannot be deployed in many environments.

**Independent Test**: Can be tested by running `swim config set swims.port 9090`, starting swims on a server, and verifying it listens on port 9090.

**Acceptance Scenarios**:

1. **Given** no port configuration exists, **When** swims starts, **Then** it uses the default port (8018).

2. **Given** a user runs `swim config set swims.port 9090`, **When** swims starts on that machine, **Then** swims listens on port 9090.

3. **Given** a port is configured, **When** swim client connects to a server, **Then** the client uses the configured port instead of the default.

4. **Given** an invalid port value is provided, **When** user runs `swim config set swims.port invalid`, **Then** an error is displayed and the configuration is not saved.

---

### User Story 4 - User Manages Global Swim Settings (Priority: P2)

A user wants to view and manage all swim configuration settings in one place, including swims port, default timeout values, and plugin directories. They use the `swim config` command to list, get, set, and reset configuration values.

**Why this priority**: Centralized configuration management improves user experience and reduces errors. While individual settings (like port) are P1, the comprehensive config management is P2.

**Independent Test**: Can be tested by running `swim config list` and verifying all settings are displayed, then using get/set/reset commands.

**Acceptance Scenarios**:

1. **Given** swim is installed, **When** user runs `swim config list`, **Then** all configurable settings are displayed with their current values and defaults.

2. **Given** a setting has been customized, **When** user runs `swim config get swims.port`, **Then** the current value is displayed.

3. **Given** a setting has been customized, **When** user runs `swim config reset swims.port`, **Then** the setting returns to its default value.

4. **Given** swim config file doesn't exist, **When** user runs any config command, **Then** the config file is created with default values.

---

### User Story 5 - Plugin Developer Uses Built-in Plugin Types (Priority: P2)

A developer wants to quickly create plugins for common services (HTTP endpoints, TCP ports, process checks). They use built-in base plugin types that provide common functionality, only needing to specify service-specific parameters.

**Why this priority**: Built-in plugin types accelerate plugin development and ensure consistent behavior. This is valuable but depends on the core plugin system (P1) being in place.

**Independent Test**: Can be tested by creating a simple HTTP health check plugin using the built-in HTTP plugin base and verifying it works with minimal configuration.

**Acceptance Scenarios**:

1. **Given** a developer wants to check an HTTP endpoint, **When** they create a plugin using the HTTPHealthCheck base, **Then** they only need to specify the URL and expected status code.

2. **Given** a developer wants to check a TCP port, **When** they create a plugin using the TCPHealthCheck base, **Then** they only need to specify the host and port.

3. **Given** a developer wants to check a running process, **When** they create a plugin using the ProcessHealthCheck base, **Then** they only need to specify the process name or pattern.

---

### User Story 6 - User Executes Plugin Commands Remotely (Priority: P1)

A user managing a server running llama.cpp wants to change the loaded model without SSH-ing into the server. They use `swim <hostname> llama:load-model mistral-7b` to execute the plugin command remotely. The swim client discovers available commands from the server and can cache them locally for future use.

**Why this priority**: Remote command execution transforms swim from a monitoring tool into a complete remote management solution. This is essential for the llama.cpp use case and similar scenarios where users need to control services, not just monitor them.

**Independent Test**: Can be tested by creating a plugin with a simple command (e.g., write to a file), executing it via `swim <hostname> <plugin>:<command>`, and verifying the action occurred on the server.

**Acceptance Scenarios**:

1. **Given** a plugin exposes commands, **When** swims starts, **Then** the plugin's commands are registered and available via the API.

2. **Given** a user runs `swim <hostname> <plugin>:<command> [args]`, **When** the command exists on the server, **Then** the command is executed and the result is returned to the client.

3. **Given** a user runs `swim update <hostname>`, **When** the server has plugins with commands, **Then** the client fetches, displays, and caches all available plugin commands with descriptions.

4. **Given** multiple configured hosts, **When** user runs `swim update -a`, **Then** commands from all hosts are fetched and cached for tab-completion and offline reference.

5. **Given** a command execution fails, **When** the plugin returns an error, **Then** the client displays the error message with appropriate exit code.

---

### Edge Cases

- What happens when a plugin directory doesn't exist? Swims creates it or logs a warning and continues.
- How does swims handle plugin file permission errors? Logs the error and skips that plugin.
- What happens when two plugins have the same name? The second is rejected with an error message.
- How does swims handle malformed plugin configuration? Reports the validation error with line number and continues without that plugin.
- What happens when the config file is corrupted? Logs error, uses defaults, and offers to reset config.
- How does swims handle plugins that consume excessive memory or CPU? Plugin execution is limited by `plugin_timeout` (default 5s) and `command_timeout` (default 30s). No memory or CPU limits are enforced in v1; this may be added in future versions.
- What happens when a user invokes a non-existent plugin command? Returns error with list of available commands for that plugin.
- What happens when command arguments are invalid? Plugin validates and returns descriptive error with usage information.
- How does the client handle server unreachable during command execution? Times out with clear error; cached commands remain available for reference.

## Requirements *(mandatory)*

### Functional Requirements

#### Plugin System

- **FR-001**: System MUST provide a documented plugin interface specification that plugins implement to provide health check data.
- **FR-002**: System MUST automatically discover and load plugins from the designated plugin directory on startup.
- **FR-003**: System MUST support hot-reloading of plugins without restarting swims (via signal or command).
- **FR-004**: System MUST isolate plugin failures so one failing plugin doesn't affect others or the core system.
- **FR-005**: System MUST enforce a configurable timeout for plugin health check responses (default: 5 seconds).
- **FR-006**: System MUST validate plugin metadata (name, version, description) on load and reject invalid plugins.
- **FR-007**: System MUST provide built-in base plugin types for common checks: HTTP endpoint, TCP port, and process monitoring.

#### Plugin Commands

- **FR-023**: Plugins MAY expose action commands in addition to health checks via a unified plugin interface.
- **FR-024**: System MUST expose an API endpoint to list all available plugin commands with metadata (name, description, arguments, plugin name).
- **FR-025**: System MUST expose an API endpoint to execute a plugin command with arguments and return the result.
- **FR-026**: Swim client MUST support `swim <hostname> <plugin>:<command> [args]` syntax for remote command execution.
- **FR-027**: Swim client MUST support `swim update <host>` to fetch and cache available plugin commands from a specific host.
- **FR-028**: Swim client MUST support `swim update -a` to fetch and cache commands from all configured hosts.
- **FR-031**: Swim client MUST support `swim update <project>` to fetch commands from all hosts in a project.
- **FR-032**: Swim client MUST support `swim update <host>@<project>` to fetch commands from a specific host within a project.
- **FR-029**: Plugin commands MUST include argument validation with descriptive error messages and usage information.
- **FR-030**: System MUST enforce a configurable timeout for plugin command execution (default: 30 seconds).

#### Verbose Health Checks

- **FR-008**: System MUST support a verbose flag on health check requests that returns extended diagnostic information.
- **FR-009**: System MUST include timing information for each plugin's response time in verbose mode.
- **FR-010**: System MUST include warning-level messages in verbose mode that are hidden in standard mode.
- **FR-011**: System MUST include plugin metadata (name, version) in verbose health check responses.

#### Global Configuration (swim config)

- **FR-012**: System MUST provide a `swim config` command for managing global settings.
- **FR-013**: System MUST support `swim config list` to display all settings with current and default values.
- **FR-014**: System MUST support `swim config get <key>` to display a specific setting's value.
- **FR-015**: System MUST support `swim config set <key> <value>` to update a setting.
- **FR-016**: System MUST support `swim config reset <key>` to restore a setting to its default value.
- **FR-017**: System MUST validate configuration values and provide clear error messages for invalid values.
- **FR-018**: System MUST persist configuration in a user-accessible file (TOML format, consistent with existing config).

#### Port Configuration

- **FR-019**: System MUST allow configuring the swims server port via `swim config set swims.port <port>`.
- **FR-020**: System MUST validate port numbers are within valid range (1-65535) and provide appropriate warnings for privileged ports (1-1023).
- **FR-021**: Swim client MUST use the configured port when connecting to swims servers unless overridden per-connection.
- **FR-022**: Swims server MUST read port configuration on startup and listen on the configured port.

### Key Entities

- **Plugin**: A loadable module that provides health check data and/or action commands for a specific service. Contains: name, version, description, author, health check function (optional), commands (optional), configuration schema.
- **PluginCommand**: An action that can be executed remotely via a plugin. Contains: name, description, arguments schema, execute function, timeout override (optional).
- **PluginRegistry**: Manages discovered, loaded, and active plugins. Tracks plugin status and errors.
- **HealthCheckResult**: The response from a plugin's health check. Contains: status (healthy/unhealthy/degraded), message, metrics, warnings, duration.
- **GlobalConfig**: User-configurable settings for swim/swims. Contains: swims.port, swims.timeout, swims.plugin_dir, plugin-specific settings under `[plugins.<name>]` sections, and cached commands under `[hosts.<name>.commands]`.
- **CachedCommand**: A command discovered from a remote host, stored locally. Contains: plugin name, command name, description, arguments schema, last updated timestamp.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Plugin developers can create and deploy a new health check plugin in under 30 minutes using documentation and examples.
- **SC-002**: System remains stable when 10+ plugins are loaded, with individual plugin failures not affecting others.
- **SC-003**: Verbose health checks complete within 2x the time of standard health checks, providing at least 5 additional diagnostic fields per plugin.
- **SC-004**: Users can configure and verify port changes in under 1 minute using `swim config` commands.
- **SC-005**: 100% of built-in plugin types (HTTP, TCP, Process) work correctly with only service-specific configuration (no code required).
- **SC-006**: Plugin hot-reload completes within 5 seconds without dropping active health check requests.
- **SC-007**: Users can discover, execute, and cache plugin commands for a new server in under 2 minutes.
- **SC-008**: Plugin command execution round-trip (client → server → plugin → response) completes within 2 seconds for typical commands (excluding command-specific processing time).

## Clarifications

### Session 2025-11-30

- Q: What is the plugin security/trust model? → A: Trust plugins fully (author responsibility) - plugins run with full system access; security is the plugin author's responsibility.
- Q: Where are plugin-specific settings stored? → A: Single config file with `[plugins.<name>]` sections in config.toml.
- Q: Can plugins provide action commands in addition to health checks? → A: Yes, plugins provide both health checks AND action commands via a unified interface.
- Q: How does the client discover/refresh available commands? → A: Via `swim update` command: `swim update -a` (all hosts), `swim update <host>`, `swim update <project>`, or `swim update <host>@<project>`. Server exposes commands via dedicated API endpoint. Uses existing project structure from `config.py`.

## Assumptions

- Plugins are trusted code with full system access; no sandboxing is applied. Plugin authors are responsible for security.
- Plugin directory defaults to `~/.config/swim/plugins/` on the server machine.
- Plugins are Python modules following the specified interface (Python-based plugin system consistent with swims being Python).
- Configuration file is stored at `~/.config/swim/config.toml` (consistent with existing swim config location). Plugin-specific settings use `[plugins.<name>]` sections within this file.
- Default swims port is 8018 unless configured otherwise.
- Plugin timeout default is 5 seconds, configurable via `swims.plugin_timeout`.
- Verbose mode is opt-in per request, not a global setting.
- `swim update` command uses existing project/host structure from `swim/core/config.py` and `swim/core/resolver.py`.
- Cached commands are stored in config.toml under `[hosts.<hostname>.commands.<plugin>.<command>]` sections.
