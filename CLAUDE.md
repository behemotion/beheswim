# swim Development Guidelines

Auto-generated from all feature plans. Last updated: 2025-11-29

## Active Technologies
- Python 3.13+ (per pyproject.toml) (002-swims-plugin-system)
- TOML config files (`~/.config/swim/config.toml`), plugin files in `~/.config/swim/plugins/` (002-swims-plugin-system)

- Python 3.13+ (leveraging modern typing, performance improvements, built-in tomllib) (001-swim-server-manager)

## Project Structure

```text
swim/                    # Client package
├── __init__.py
├── __main__.py          # CLI entry point (swim command)
├── ui.py                # Centralized Rich theme styling
├── core/
│   ├── __init__.py
│   ├── config.py        # TOML config management
│   ├── keyring_manager.py  # Credential storage
│   ├── resolver.py      # Target resolution
│   ├── ssh.py           # SSH connections
│   ├── health.py        # Health check logic (Tier1/Tier2)
│   └── validation.py    # Network validation (ping/port)
└── commands/
    ├── __init__.py      # Command registration
    ├── connect.py       # swim <target>
    ├── add.py           # swim add
    ├── list.py          # swim list
    ├── remove.py        # swim remove
    ├── health.py        # swim health
    ├── deploy.py        # swim deploy
    ├── execute.py       # swim exec
    └── update.py        # swim update (cache plugin schemas)

swim_server/             # Agent package (requires [server] extras)
├── __init__.py
├── __main__.py          # CLI entry point (swims command)
├── daemon.py            # Background service management
├── metrics.py           # System metrics collection (psutil)
└── cli.py               # swims start/stop/status commands

tests/
├── conftest.py          # Shared fixtures
├── unit/                # Unit tests
├── integration/         # Integration tests
└── contract/            # Protocol tests
```

## Commands

```bash
# Development setup
uv venv && source .venv/bin/activate
uv pip install -e ".[dev,server]"

# Run tests
pytest                           # All tests
pytest tests/unit/               # Unit tests only
pytest tests/unit/test_config.py # Specific test file
pytest -v --tb=short             # Verbose with short traceback

# Linting
ruff check .                     # Check for issues
ruff check --fix .               # Auto-fix issues

# Verify CLI
swim --version
swims --version
```

## Deploy & Test Strategy

### Local Installation (Global)

Install `swim` and `swims` commands globally so they're available from any directory:

```bash
# Install globally using uv tool (with server extras for swims command)
uv tool install --force "/Users/alexandr/Repo/BEHEMOTION-PUB/swim[server]"

# Verify installation
swim --version   # Should output: swim 0.1.0
swims --version  # Should output: swims 0.1.0
```

### Reinstall After Changes

After making code changes, reinstall to update the global commands:

```bash
uv tool install --force "/Users/alexandr/Repo/BEHEMOTION-PUB/swim[server]"
```

### Test Strategy

1. **Unit Tests** (`tests/unit/`): Test individual modules in isolation
   - Mock external dependencies (keyring, SSH, filesystem)
   - Target: >90% coverage for core/

2. **Integration Tests** (`tests/integration/`): Test component interactions
   - Use temp directories for config files
   - Mock SSH connections with paramiko mocks

3. **Contract Tests** (`tests/contract/`): Verify API contracts
   - Agent JSON schema validation
   - CLI exit codes and output format

### TDD Workflow (Mandatory)

```bash
# 1. Write failing test first
pytest tests/unit/test_new_feature.py -v
# Expected: FAILED

# 2. Implement minimal code to pass
# Edit the source file

# 3. Run test again
pytest tests/unit/test_new_feature.py -v
# Expected: PASSED

# 4. Refactor, keep tests green
pytest && ruff check .
```

### Pre-Commit Checklist

Before committing changes:
```bash
ruff check .           # Linting passes
pytest                 # All tests pass
swim --version         # CLI works
```

## Code Style

Python 3.13+: Follow standard conventions, use modern typing features (PEP 695 type aliases, etc.)

- All UI output through `swim/ui.py` (never raw `print()`)
- Credentials only in keyring (never in config files)
- Atomic config writes (temp file + rename)
- Composite key format: `project:alias:user`

## Recent Changes
- 002-swims-plugin-system: Added Python 3.13+ (per pyproject.toml)

- Added `swim health` command with Tier 1 (ping/port) and Tier 2 (SSH/agent) checks
- Added `swims start/stop/status` commands for server agent management

<!-- MANUAL ADDITIONS START -->

## Remote Server Deployment (swims)

Deploy the swims agent to remote servers using `swim deploy` command.

### Simple Deployment (Recommended)

```bash
# Deploy to a single server (builds wheel automatically)
swim deploy strix-halo

# Deploy to all servers in a project
swim deploy homelab

# Deploy without starting daemon
swim deploy --no-start strix-halo

# Use a pre-built wheel
swim deploy --no-build --wheel dist/swim-0.2.0-py3-none-any.whl strix-halo
```

The `swim deploy` command automatically:
1. Builds the wheel locally (`uv build`)
2. Uploads wheel + install script via SFTP (single session)
3. Installs uv if needed (via `curl https://astral.sh/uv/install.sh`)
4. Creates Python 3.13 venv at `~/.local/swims/.venv`
5. Installs swims with server extras
6. Creates system-wide symlink at `/usr/local/bin/swims` (if sudo available)
7. Starts the daemon, polls up to 10s for readiness

### Plugin Deployment

After deploying swims, copy plugins to `~/.config/swim/plugins/` on the server:

```bash
# Copy inference plugin to strix-halo
sshpass -p <pass> scp swim_server/plugins/examples/inference_plugin.py \
  aleksandr@192.168.88.56:~/.config/swim/plugins/inference.py

# Hot-reload running daemon (no restart needed)
ssh aleksandr@192.168.88.56 'kill -HUP $(cat /tmp/swims.pid)'

# Cache plugin schemas locally
swim update strix-halo
```

### Live Homelab Servers

Both servers are in the `homelab` swim project. Credentials stored in system keyring.

| Alias | Host | IP | User | OS | Role |
|-------|------|----|------|-----|------|
| strix-halo | strix-halo | 192.168.88.56 | aleksandr | Arch/ROCm | Inference (llama.cpp :3340, 122GB GTT) |
| abraxas | abraxas-pc | 192.168.88.20 | abraxas | Ubuntu 24.04 | Embeddings (llama.cpp :3340, RTX 5060 Ti) |

**swims status as of 2026-07-10:** strix-halo running v0.3.0, daemon up, `inference` plugin loaded (1 plugin, 6 commands). abraxas has swims v0.3.0 *installed* but the daemon is **not running** (`swims status --json` reports `"running": false`, nothing listening on :8018) and its plugin directory is empty — the `embedding` plugin source doesn't exist anywhere in this repo (hand-written directly on that box at some point, now gone). `swim health --ssh`'s Tier 2 check still reports "Agent: Running" for abraxas because it only checks that `swims status --json` exits 0 and parses, not that the daemon itself is up — don't trust that column alone for abraxas.

```bash
# Quick semi-production checks
swim health strix-halo --ssh       # Tier 1+2 health
swim health abraxas --ssh          # Tier 1+2 health (see caveat above)
swim exec strix-halo inference:status        # Inference services + GPU
swim exec strix-halo inference:list_models   # All 5 available models
swim exec strix-halo inference:gpu_memory    # AMD GTT memory via sysfs
# swim exec abraxas embedding:status         # NOT AVAILABLE — no plugin loaded on abraxas

# Verbose HTTP health (includes system metrics + plugin details)
curl 'http://192.168.88.56:8018/health?verbose=true'   # works
curl 'http://192.168.88.20:8018/health?verbose=true'   # unreachable — daemon not running
```

### Deployed Plugins

**strix-halo** — `inference` plugin v2.0 (`swim_server/plugins/examples/inference_plugin.py`):
- Fully self-contained — reads `~/llama/config/llama-model.conf` directly, no bash script dependency
- `inference:status` — 6 services via systemctl + whisper via TCP, GPU sysfs, model desc from conf
- `inference:list_models` — all models with descriptions read from conf (`MODEL_<name>_DESC`)
- `inference:switch model=<name>` — writes conf atomically + `sudo systemctl restart llama-server`, polls /health 90s
- `inference:gpu_memory` — AMD GTT bytes via `/sys/class/drm/card0/device/mem_info_gtt_*`
- Old bash `/usr/local/bin/swim` is no longer used by swims; can be kept or removed independently

**abraxas** — no plugin currently loaded. A prior `embedding` plugin (`~/.config/swim/plugins/embedding.py`, `embedding:status` for llama-embedding.service systemd status + HTTP health) was hand-written directly on the box and is now gone — its source was never committed to this repo, so it can't be redeployed as-is. The swims daemon on abraxas is also currently stopped (see status note above); restoring embeddings requires both starting the daemon and re-authoring the plugin.

### Manual Deployment Steps

For custom deployments or debugging:

```bash
# 1. Build the wheel locally
uv build

# 2. Copy wheel to remote server
sshpass -p 716253 scp dist/swim-*.whl aleksandr@192.168.88.56:/tmp/

# 3. Install uv on remote server (if not present)
ssh user@host 'curl -LsSf https://astral.sh/uv/install.sh | sh'

# 4. Create venv with Python 3.13 and install swims
ssh user@host 'export PATH="$HOME/.local/bin:$PATH" && \
  mkdir -p ~/.local/swims && \
  cd ~/.local/swims && \
  uv venv --python 3.13 && \
  uv pip install /tmp/swim-*-py3-none-any.whl[server]'

# 5. Create symlinks for CLI access
ssh user@host 'ln -sf ~/.local/swims/.venv/bin/swims ~/.local/bin/swims && \
  sudo ln -sf ~/.local/bin/swims /usr/local/bin/swims'

# 6. Start the daemon
ssh user@host 'nohup swims start >/dev/null 2>&1 &'

# 7. Verify from local machine
swim health <alias> --ssh
curl http://<server-ip>:8018/health
```

<!-- MANUAL ADDITIONS END -->
