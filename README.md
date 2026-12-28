# beheswim

The [BEHEMOTION](https://github.com/behemotion) layer that gives agents **curated access to hardware** and its
capabilities. An agent never holds an SSH key: it runs a fixed, named set of
commands and scripts on the fleet hosts it is allowed to use, and nothing else.

Full SSH is all-or-nothing: whoever holds the key can run anything, as any
user. That's the wrong shape of access for an agent. beheswim's `swims` server
agent exposes a fixed, named set of plugin commands over HTTP instead
(`inference:status`, `inference:switch`, `inference:gpu_memory`, ... from the
example `inference` plugin) — an agent
gets exactly those levers, on exactly those hosts. The `swim` CLI's SSH
features (connect, deploy, health) are for the human operator setting that up,
not for agents.

**Names.** The project, repository and Python distribution are `beheswim`. The
commands stay `swim` (operator CLI) and `swims` (host agent), as do the import
packages, the `~/.config/swim/` config directory, the `SWIM_CONFIG` / `SWIM_THEME`
environment variables and the agent's port 8018 — renaming those would break
every host already running swims.

## Installation

Python 3.13 or newer. beheswim is on [PyPI](https://pypi.org/project/beheswim/):

```bash
# Using uv (recommended)
uv tool install "beheswim[server]"   # installs the swim and swims commands

# Or with pip
pip install "beheswim[server]"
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

### Running commands on the fleet

```bash
swim deploy <alias>                       # install and start the swims agent on a host
swim plugin install <file> <alias>        # give that host a plugin (its named commands)
swim exec <alias> <plugin>:<command> [key=value ...]
swim update <alias>                       # upgrade the agent
```

`swim config`, `swim tls-generate` and `swim version` complete the set;
`swim <command> --help` documents each. Writing a plugin:
[`docs/plugin-development-guide.md`](docs/plugin-development-guide.md).

## Server Agent

The `swims` agent runs on each fleet host and serves its plugin commands and
health over HTTP on port 8018. `swim deploy` installs it for you
([`DEPLOY.md`](DEPLOY.md)); by hand:

```bash
# Install with server extras
pip install "beheswim[server]"

# Start the agent
swims start

# Check status
swims status

# Stop the agent
swims stop
```

`swims start` runs in the foreground; `swim deploy` starts it in the background.
Set `token` under `[settings.swims]` in the host's `~/.config/swim/config.toml`
before exposing the agent: without it the API is unauthenticated on all
interfaces. To confirm the daemon is up, `curl http://<host>:8018/health`.

## Development

```bash
# Clone and setup
git clone https://github.com/behemotion/beheswim
cd beheswim
uv venv && source .venv/bin/activate
uv pip install -e ".[dev,server]"

# Run tests
pytest

# Lint
ruff check .

# Install globally (includes server agent support)
uv tool install --force ".[server]"
```

## Part of BEHEMOTION

beheswim is the hardware layer of the [BEHEMOTION](https://github.com/behemotion)
harness and runs on its own. Planned, not built: a CLI on
[beheaxi](https://github.com/behemotion/beheaxi), the suite's CLI standard, and a
mount at [beherouter](https://github.com/behemotion/beherouter), the gateway.

## License

Apache License 2.0 — see [`LICENSE`](LICENSE). Apache 2.0 §4(d) requires the
attribution notices in [`NOTICE`](NOTICE) to be reproduced in any redistribution
or derivative work.
