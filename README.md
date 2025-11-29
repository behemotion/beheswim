# Swim

Server management CLI with SSH connection management and health monitoring.

## Installation

```bash
pip install swim
```

## Usage

```bash
# Connect to a server
swim <server-alias>

# Add a new server
swim add <alias>

# List infrastructure
swim list

# Health check
swim <server-alias> --health
```

## Development

```bash
# Clone and install
git clone <repository-url>
cd swim
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check .
```

## License

MIT
