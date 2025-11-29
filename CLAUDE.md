# swim Development Guidelines

Auto-generated from all feature plans. Last updated: 2025-11-29

## Active Technologies

- Python 3.13+ (leveraging modern typing, performance improvements, built-in tomllib) (001-swim-server-manager)

## Project Structure

```text
swim/                    # Client package
├── __init__.py
├── __main__.py          # CLI entry point (swim command)
├── ui.py                # Centralized Rich theme styling
├── core/
│   ├── config.py        # TOML config management
│   ├── keyring_manager.py  # Credential storage
│   ├── resolver.py      # Target resolution
│   ├── ssh.py           # SSH connections (TODO)
│   ├── health.py        # Health checks (TODO)
│   └── validation.py    # Network validation (TODO)
└── commands/
    ├── __init__.py      # Command registration
    ├── connect.py       # swim <target> (TODO)
    ├── add.py           # swim add (TODO)
    ├── list.py          # swim list (TODO)
    ├── remove.py        # swim remove (TODO)
    └── sudo.py          # swim -s (TODO)

swim_server/             # Agent package
├── __init__.py
├── __main__.py          # CLI entry point (swims command)
├── daemon.py            # Background service (TODO)
├── metrics.py           # System metrics (TODO)
├── api.py               # HTTP API (TODO)
└── cli.py               # swims commands (TODO)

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
# Install globally using uv tool
uv tool install --force /Users/alexandr/Repository/PROJECTS/swim

# Verify installation
swim --version   # Should output: swim 0.1.0
swims --version  # Should output: swims 0.1.0
```

### Reinstall After Changes

After making code changes, reinstall to update the global commands:

```bash
uv tool install --force /Users/alexandr/Repository/PROJECTS/swim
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

- 001-swim-server-manager: Added Python 3.13+ (leveraging modern typing, performance improvements, built-in tomllib)

<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->
