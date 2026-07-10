# Swim

SSH connection manager for your servers — and a way to let automated agents
operate on them without ever handing over SSH access.

Full SSH is all-or-nothing: whoever holds the key can run anything, as any
user. That's the wrong shape of access for an agent. Swim's `swims` server
agent exposes a fixed, named set of plugin commands over HTTP instead
(`inference:status`, `inference:switch`, `embedding:status`, ...) — an agent
gets exactly those levers and nothing else. The `swim` CLI's SSH features
(connect, deploy, health) are for the human operator setting that up, not for
agents.

## Installation

```bash
# Using uv (recommended)
uv tool install swim

# Or with pip
pip install swim
```

## Quick Start

```bash
# Add a server
swim add myserver

# Connect to it
swim myserver

# List all servers
swim list

# Check health
swim health
```

## Usage

### Connecting to Servers

```bash
swim <target>
```

Target formats:
- `swim myserver` - Connect by alias
- `swim root@myserver` - Override the default user
- `swim myserver@prod` - Specify the project
- `swim root@myserver@prod` - Full specification

### Managing Servers

```bash
# Add a new server (interactive wizard)
swim add <alias>
swim add web-01
swim add db-server -p production

# List all projects and servers
swim list
swim list production          # Filter by project
swim list -p                  # Show only projects

# Remove a server
swim remove <alias>
swim remove web-01
swim remove production -p     # Remove entire project
```

### Health Checks

```bash
# Check all servers in all projects
swim health

# Check all servers in a specific project
swim health production

# Check a specific server
swim health web-01

# Include Tier 2 agent checks (requires SSH)
swim health --ssh
swim health web-01 --ssh
```

### Sudo Password Management

```bash
# Update sudo password for a server
swim -s myserver
```

## Server Agent

Install the server agent on remote machines for enhanced health monitoring:

```bash
# Install with server extras
pip install "swim[server]"

# Start the agent
swims start

# Check status
swims status

# Stop the agent
swims stop
```

## Development

```bash
# Clone and setup
git clone <repository-url>
cd swim
uv venv && source .venv/bin/activate
uv pip install -e ".[dev,server]"

# Run tests
pytest

# Lint
ruff check .

# Install globally (includes server agent support)
uv tool install --force ".[server]"
```

## License

MIT
