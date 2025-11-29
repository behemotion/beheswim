# Feature Specification: Swim Server Management Ecosystem

**Feature Branch**: `001-swim-server-manager`
**Created**: 2025-11-29
**Status**: Draft
**Input**: User description: "Swim - a split-package server management ecosystem designed for speed, security, and modularity"

## Clarifications

### Session 2025-11-29

- Q: How should the system behave when keyring is unavailable or locked? → A: Combined fallback - first offer SSH key-only authentication (no password storage), then if no SSH key is configured, prompt for password each time without storing (with warning).
- Q: How are servers and projects deleted? → A: `swim remove <server>` and `swim remove -p <project>` with confirmation prompt; `--force` flag skips confirmation.
- Q: How does the client communicate with the swims agent for Tier 2 health checks? → A: Configurable - SSH command execution (`swims status --json`) by default; optional dedicated HTTP/JSON API on port 8018 if configured on host.
- Q: What happens when adding a duplicate server alias in the same project? → A: Warn and prompt with options: update existing server, choose new alias, or cancel.
- Q: What happens when stored credentials become invalid during connection? → A: Prompt for new password inline, offer to update keyring after successful authentication.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Connect to a Server (Priority: P1)

As a system administrator, I want to quickly connect to a managed server using a simple command so that I can perform remote administration tasks without remembering complex SSH details.

**Why this priority**: This is the core functionality of the tool - if users cannot connect to servers, no other features matter. Connection is the primary use case.

**Independent Test**: Can be fully tested by adding a server and then connecting to it using `swim <server>` command. Delivers immediate value by simplifying SSH access.

**Acceptance Scenarios**:

1. **Given** a server "web-01" exists in the default "hosts" project, **When** I run `swim web-01`, **Then** an interactive SSH session opens to that server using stored credentials
2. **Given** a server "db-01" exists in multiple projects, **When** I run `swim db-01`, **Then** I see a numbered list of matching servers and can select one
3. **Given** a server "api-01" exists in project "prod", **When** I run `swim api-01@prod`, **Then** I connect directly to that specific server without ambiguity prompts
4. **Given** a server exists with stored credentials, **When** I run `swim admin@server`, **Then** I connect using the "admin" user instead of the default configured user

---

### User Story 2 - Add a New Server (Priority: P1)

As a system administrator, I want to add new servers to my managed inventory through a guided wizard so that I can quickly onboard infrastructure without manual configuration file editing.

**Why this priority**: Users must be able to add servers before they can connect to them. This is foundational to the entire system.

**Independent Test**: Can be fully tested by running `swim add myserver` and completing the wizard prompts. Delivers value by creating a managed server entry.

**Acceptance Scenarios**:

1. **Given** I run `swim add web-01`, **When** I complete the wizard (IP, port, username, passwords), **Then** the server is added to the default "hosts" project with credentials stored securely
2. **Given** I run `swim add -p production`, **When** the command completes, **Then** a new project named "production" is created
3. **Given** a project "staging" exists, **When** I run `swim add -p staging app-01`, **Then** the server is added to the "staging" project
4. **Given** a server exists, **When** I run `swim add user@server`, **Then** I can configure additional user credentials for that server
5. **Given** I enter an IP address during the wizard, **When** the ICMP ping fails, **Then** I see a warning but can continue
6. **Given** I enter a port during the wizard, **When** the TCP connection fails, **Then** I see an error and cannot proceed

---

### User Story 3 - List Infrastructure (Priority: P2)

As a system administrator, I want to view my managed servers and projects in organized views so that I can understand my infrastructure at a glance.

**Why this priority**: Viewing what servers exist is important but secondary to being able to add and connect to them.

**Independent Test**: Can be fully tested by having servers added and running `swim list` commands. Delivers value by providing infrastructure visibility.

**Acceptance Scenarios**:

1. **Given** servers exist in multiple projects, **When** I run `swim list`, **Then** I see a tree view of all projects and their servers
2. **Given** multiple projects exist, **When** I run `swim list -p`, **Then** I see only the project names
3. **Given** a project "dev" has servers, **When** I run `swim list dev`, **Then** I see only the servers in the "dev" project

---

### User Story 4 - Perform Health Checks (Priority: P2)

As a system administrator, I want to check the health status of my servers so that I can monitor availability and diagnose connectivity issues.

**Why this priority**: Health monitoring adds operational value but requires servers to be added first.

**Independent Test**: Can be fully tested by running `swim server --health` on an added server. Delivers value by showing server availability and metrics.

**Acceptance Scenarios**:

1. **Given** a server exists, **When** I run `swim server --health`, **Then** I see Tier 1 results (ping status, SSH port status)
2. **Given** a server has swim_server agent installed, **When** I run `swim server --health`, **Then** I also see Tier 2 results (CPU, RAM, service status)
3. **Given** a server is behind a firewall, **When** I run `swim server --health --ssh`, **Then** health checks are performed through an SSH tunnel

---

### User Story 5 - Manage Sudo Passwords (Priority: P3)

As a system administrator, I want to update sudo passwords for specific servers so that I can maintain secure access for privileged operations.

**Why this priority**: Sudo password management is a specialized operation needed less frequently than basic connection.

**Independent Test**: Can be fully tested by running `swim -s server` and entering a new sudo password. Delivers value by securely updating stored credentials.

**Acceptance Scenarios**:

1. **Given** a server exists, **When** I run `swim -s web-01`, **Then** I am prompted to enter a new sudo password which is stored securely
2. **Given** a sudo password is stored, **When** the password is updated, **Then** the new password is used for subsequent sudo operations

---

### User Story 6 - Server Agent Operations (Priority: P3)

As a system administrator who has installed the swim_server agent, I want to start and monitor the agent so that I can enable advanced health metrics.

**Why this priority**: The agent is optional and only needed for Tier 2 health monitoring.

**Independent Test**: Can be fully tested by running `swims start` and `swims status` on a host. Delivers value by enabling detailed health monitoring.

**Acceptance Scenarios**:

1. **Given** swim_server is installed on a host, **When** I run `swims start`, **Then** the daemon starts and runs in the background
2. **Given** the daemon is running, **When** I run `swims status`, **Then** I see the current agent status

---

### User Story 7 - Remove Servers and Projects (Priority: P3)

As a system administrator, I want to remove servers or projects from my managed inventory so that I can keep my configuration clean and remove decommissioned infrastructure.

**Why this priority**: Removal is less frequent than adding/connecting and can be deferred to later iterations.

**Independent Test**: Can be fully tested by adding a server, then running `swim remove <server>` and confirming deletion. Delivers value by enabling configuration cleanup.

**Acceptance Scenarios**:

1. **Given** a server "old-01" exists, **When** I run `swim remove old-01`, **Then** I see a confirmation prompt and the server is removed after confirming
2. **Given** a server exists, **When** I run `swim remove old-01 --force`, **Then** the server is removed without confirmation
3. **Given** a project "legacy" exists with servers, **When** I run `swim remove -p legacy`, **Then** I see a warning about contained servers and confirmation prompt
4. **Given** a project exists, **When** I run `swim remove -p legacy --force`, **Then** the project and all its servers are removed without confirmation

---

### Edge Cases

- When keyring is unavailable or locked: System offers SSH key-only authentication first; if no SSH key configured, prompts for password each time without storing (displays warning about degraded security mode)
- SSH connection timeouts: Connection attempts timeout after 30 seconds with user-friendly error message "Connection timed out after 30s - check network connectivity and firewall rules"; configurable via `--timeout` flag
- When stored credentials are invalid: System prompts for new password inline and offers to update keyring after successful authentication
- Network switching behavior: No special handling required; each connection attempt uses current DNS resolution and routing. If connection fails after network change, user retries manually.
- When adding duplicate server alias in same project: System warns and prompts with options to update existing server, choose new alias, or cancel
- Shell completion fallback: When shell doesn't support dynamic completion (e.g., older bash without bash-completion), system provides static completion for commands and flags only; server aliases require full typing

## Requirements *(mandatory)*

### Functional Requirements

**Installation & Setup**
- **FR-001**: Client MUST be installable via `uv tool install swim` command
- **FR-002**: Client MUST provide a globally available `swim` command after installation
- **FR-003**: Client MUST provide shell autocompletion with static completion for flags/commands and dynamic completion for server aliases and project names
- **FR-004**: Server agent MUST be installable manually and provide a globally available `swims` command

**Configuration Management**
- **FR-005**: System MUST use a flat project architecture with "hosts" as the default project
- **FR-006**: Server aliases MUST be unique within a project but MAY be duplicated across different projects
- **FR-007**: Configuration MUST be stored in `~/.config/swim/` directory

**Security & Secrets**
- **FR-008**: System MUST NOT store passwords in plain text
- **FR-009**: System MUST use the operating system keyring for credential storage
- **FR-010**: Credentials MUST be stored with composite key format: `Project:ServerAlias:User`
- **FR-011**: System MUST support configurable SSH key paths per server
- **FR-012**: Server agent MUST manage its own identity keys on the host
- **FR-042**: When keyring is unavailable, system MUST first offer SSH key-only authentication; if no key configured, MUST prompt for password each time without storing and display a degraded security warning

**Transport & Connectivity**
- **FR-013**: All management traffic MUST be SSH-based
- **FR-014**: System MUST support configurable SSH port with default of 22
- **FR-015**: `swim <target>` MUST launch a standard interactive SSH session
- **FR-052**: When authentication fails with stored credentials, system MUST prompt for new password inline
- **FR-053**: After successful inline re-authentication, system MUST offer to update stored credentials in keyring

**Target Resolution**
- **FR-016**: `swim <server>` MUST search default project first, then perform global search
- **FR-017**: When multiple matches exist, system MUST display numbered list for user selection
- **FR-018**: `swim <server>@<project>` MUST connect to specific server in specific project
- **FR-019**: `swim <user>@<server>` MUST connect with specified user override
- **FR-020**: `swim <user>@<server>@<project>` MUST connect with both user and project specified

**Server Onboarding**
- **FR-021**: `swim add` and `swim init` MUST be aliases for the same wizard
- **FR-022**: Wizard MUST validate server address via ICMP ping (warn on failure, allow continue)
- **FR-023**: Wizard MUST validate SSH port via TCP connection (error on failure, block continue)
- **FR-024**: Wizard MUST securely prompt for and store SSH and sudo passwords in keyring
- **FR-025**: Wizard MUST test SSH login after credential collection
- **FR-051**: When adding a duplicate alias, wizard MUST warn and offer options: update existing, choose new alias, or cancel

**Server Removal**
- **FR-043**: `swim remove <server>` MUST prompt for confirmation before removing a server and its credentials
- **FR-044**: `swim remove -p <project>` MUST warn about contained servers and prompt for confirmation before removing
- **FR-045**: `--force` flag MUST skip confirmation prompts for remove commands
- **FR-046**: Removing a server MUST also remove all associated credentials from keyring

**Health Monitoring**
- **FR-026**: Tier 1 health check MUST include ping and SSH port check (always available)
- **FR-027**: Tier 2 health check MUST query swims agent for CPU, RAM, and service status
- **FR-028**: `swim <target> --health` MUST run Tier 1, then attempt Tier 2
- **FR-029**: `--ssh` flag MUST force health check transport via SSH tunnel
- **FR-047**: By default, Tier 2 MUST use SSH command execution (`swims status --json` over SSH)
- **FR-048**: If agent HTTP API is configured on host, Tier 2 MAY use direct HTTP/JSON on port 8018
- **FR-049**: Agent MUST expose `swims status --json` command returning structured health data
- **FR-050**: Agent MAY expose optional HTTP/JSON API on configurable port (default: 8018)

**User Interface**
- **FR-030**: System MUST use consistent visual theme via rich library for all outputs
- **FR-031**: Prompts MUST use bold white text
- **FR-032**: Headers MUST use cyan panels
- **FR-033**: Success messages MUST use bold green with checkmark symbol
- **FR-034**: Error messages MUST use bold red with cross symbol
- **FR-035**: Warning messages MUST use yellow with warning symbol
- **FR-036**: Lists MUST use tables or tree views for structured data
- **FR-037**: All UI output MUST be imported from `swim.ui` module (no raw print statements)

**Non-Functional**
- **FR-038**: Client startup MUST complete in under 500 milliseconds
- **FR-039**: Client MUST support Linux and macOS operating systems
- **FR-040**: Client MUST have minimal external dependencies
- **FR-041**: Server agent MUST be lightweight and low-resource

### Key Entities

- **Project**: A logical grouping tag for organizing servers. Default project is "hosts". Contains zero or more servers.
- **Server**: A distinct infrastructure node identified by a unique alias within its project. Has address (IP/hostname), SSH port, default username, and optional SSH key path.
- **SSH User**: A specific user account on a server with associated credentials (password and optional sudo password) stored in the system keyring.
- **Credential**: Securely stored authentication data identified by composite key `Project:ServerAlias:User` in the system keyring.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can add a new server and connect to it within 3 minutes of first use
- **SC-002**: Connection to a known server completes in under 5 seconds after command entry
- **SC-003**: Client startup and command parsing completes in under 500 milliseconds
- **SC-004**: Ambiguous server names are resolved with single user selection (maximum 1 prompt)
- **SC-005**: 95% of onboarding wizard failures provide actionable error messages
- **SC-006**: Health check results display within 10 seconds for Tier 1 and 30 seconds for Tier 2
- **SC-007**: Users can list their entire infrastructure in under 2 seconds
- **SC-008**: Tab completion suggestions appear within 200 milliseconds
- **SC-009**: Zero credentials are stored in plain text (100% keyring usage)
- **SC-010**: All UI elements follow the defined visual theme consistently across commands

## Assumptions

- Users have Python 3.13+ and `uv` installed on their admin machines
- Target servers are accessible via SSH from the admin machine
- The operating system provides a functional keyring service (macOS Keychain, Linux Secret Service, etc.)
- Users have appropriate network access and firewall rules to reach managed servers
- ICMP ping may be blocked by some firewalls (hence warning-only behavior)
- The `rich` library is used for terminal UI rendering
