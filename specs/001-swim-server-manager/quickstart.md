# Quickstart: Swim Development

**Branch**: `001-swim-server-manager` | **Date**: 2025-11-29

This guide helps developers get started with the Swim codebase quickly.

---

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- Git

---

## Setup

### 1. Clone and Install

```bash
# Clone repository
git clone <repository-url>
cd swim

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # or `.venv\Scripts\activate` on Windows
uv pip install -e ".[dev]"
```

### 2. Verify Installation

```bash
# Client should be available
swim --version

# Run tests
pytest
```

---

## Project Structure

```
swim/                    # Client package
├── ui.py               # All visual output (Rich theme)
├── core/               # Business logic
│   ├── config.py       # TOML config management
│   ├── keyring.py      # Credential storage
│   ├── ssh.py          # SSH connections
│   ├── resolver.py     # Target resolution
│   └── health.py       # Health checks
└── commands/           # CLI commands
    ├── connect.py      # swim <target>
    ├── add.py          # swim add
    ├── remove.py       # swim remove
    ├── list.py         # swim list
    └── sudo.py         # swim -s

swim_server/            # Agent package
├── daemon.py           # Background service
├── metrics.py          # System metrics
├── api.py              # Optional HTTP API
└── cli.py              # swims commands

tests/
├── unit/               # Isolated unit tests
├── integration/        # End-to-end tests
└── contract/           # Protocol tests
```

---

## Development Workflow

### Constitution Compliance

All code must follow the [Constitution](/.specify/memory/constitution.md):

1. **Modular Architecture**: Keep ui.py, core/, commands/ separate
2. **Security-First**: Use keyring, never plaintext passwords
3. **CLI-Centric**: Use Rich theme consistently
4. **Test-First**: Write tests before implementation
5. **Split-Package**: No shared runtime dependencies between client/agent
6. **Simplicity**: Startup <500ms, minimal deps

### TDD Cycle (Required)

```bash
# 1. Write failing test first
pytest tests/unit/test_config.py::test_new_feature -v
# Expected: FAILED

# 2. Implement minimal code to pass
# Edit swim/core/config.py

# 3. Run test again
pytest tests/unit/test_config.py::test_new_feature -v
# Expected: PASSED

# 4. Refactor if needed, tests stay green
pytest
```

---

## Key Patterns

### UI Output

```python
# ALWAYS use ui module, NEVER print()
from swim.ui import console, success, error, warning

# Good
success("Server added successfully")
error("Connection failed: timeout")
warning("Keyring unavailable, using fallback")

# Bad - violates Constitution I
print("Server added")
```

### Keyring Access

```python
from swim.core.keyring import get_credential, set_credential

# Composite key format: project:server:user
password = get_credential("hosts", "web-01", "admin")
set_credential("hosts", "web-01", "admin", new_password)

# Sudo password uses :sudo suffix internally
sudo_password = get_credential("hosts", "web-01", "admin", sudo=True)
```

### Config Management

```python
from swim.core.config import load_config, save_config

config = load_config()  # ~/.config/swim/config.toml

# Access servers
servers = config.projects["hosts"].servers
server = servers["web-01"]

# Modify and save (atomic write)
server.port = 2222
save_config(config)
```

### SSH Connection

```python
from swim.core.ssh import connect, execute_command

# Interactive session
with connect("192.168.1.10", "admin", password) as session:
    session.interactive()

# Command execution (for health checks)
result = execute_command(host, user, password, "swims status --json")
```

---

## Testing

### Run All Tests

```bash
pytest
```

### Run Specific Categories

```bash
# Unit tests only (fast)
pytest tests/unit/

# Integration tests (may need SSH setup)
pytest tests/integration/

# Contract tests (protocol verification)
pytest tests/contract/

# With coverage
pytest --cov=swim --cov-report=html
```

### Test Fixtures

```python
# tests/conftest.py provides common fixtures

@pytest.fixture
def temp_config(tmp_path):
    """Temporary config directory."""
    ...

@pytest.fixture
def mock_keyring(monkeypatch):
    """Mocked keyring for testing."""
    ...

@pytest.fixture
def mock_ssh(mocker):
    """Mocked SSH client."""
    ...
```

---

## Common Tasks

### Add a New Command

1. Create `swim/commands/newcmd.py`
2. Define Click command with decorators
3. Register in `swim/commands/__init__.py`
4. Write tests in `tests/unit/test_newcmd.py`
5. Update CLI interface contract

### Modify Config Schema

1. Update `swim/core/config.py` schema
2. Update `data-model.md` documentation
3. Add migration logic if needed
4. Write tests for new fields

### Add Agent Metric

1. Implement in `swim_server/metrics.py`
2. Update `swims status --json` output
3. Update OpenAPI spec in `contracts/agent-api.yaml`
4. Add contract test

---

## Debugging

### Enable Debug Logging

```bash
SWIM_DEBUG=1 swim web-01
```

### Test Keyring Locally

```bash
# Check if keyring is available
python -c "import keyring; print(keyring.get_keyring())"
```

### Test SSH Connection

```bash
# Bypass swim, test raw SSH
ssh -v admin@192.168.1.10
```

---

## Code Quality

### Linting

```bash
ruff check swim/ swim_server/ tests/
ruff format swim/ swim_server/ tests/
```

### Type Checking

```bash
mypy swim/ swim_server/
```

### Pre-commit

```bash
# Install hooks
pre-commit install

# Run manually
pre-commit run --all-files
```

---

## Performance Validation

Startup time must be <500ms:

```bash
time swim --version
# Should complete in well under 500ms
```

Completion time must be <200ms:

```bash
time swim <TAB><TAB>
# Measure completion response time
```

---

## Next Steps

After development setup:

1. Read the [spec.md](./spec.md) for requirements
2. Read the [data-model.md](./data-model.md) for entity design
3. Check [contracts/](./contracts/) for API definitions
4. Run `/speckit.tasks` to generate implementation tasks
