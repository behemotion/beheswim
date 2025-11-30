# Per-Host Swims Port Configuration

## Summary

Add per-server `swims_port` configuration so each remote host can run its swims daemon on a different port. The swim client uses this port when connecting to remote swims services.

## Data Model

### Server Dataclass Update

```python
@dataclass
class Server:
    alias: str
    address: str
    user: str
    port: int = 22                 # SSH port
    ssh_key: str | None = None
    swims_port: int | None = None  # Swims daemon port (None = use default)
```

### Port Resolution Priority

1. `server.swims_port` (if explicitly set)
2. `config.settings.swims.port` (global default, 8018)
3. Hardcoded fallback (8018) if config fails to load

### TOML Format

```toml
[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000  # Only written when explicitly set
```

## Client Usage

### SwimsClient

Keep `SwimsClient` simple - accept explicit port, no auto-resolution:

```python
@dataclass
class SwimsClient:
    host: str
    port: int = 8018

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"
```

### Command-Level Resolution

Commands resolve the port before creating the client:

```python
server = get_server(target)
config = load_config()
swims_port = server.swims_port or config.settings.swims.port

client = SwimsClient(host=server.address, port=swims_port)
```

## Configuration Management

### swim add Command

New optional flag for initial setup:

```bash
swim add myserver 192.168.1.10 admin --swims-port 9000
swim add myserver 192.168.1.10 admin --port 2222 --swims-port 9000
```

### swim config Command Extension

Extended path syntax for server properties:

```bash
# Get/set/reset server swims_port
swim config get servers.web-01.swims_port
swim config set servers.web-01.swims_port 9000
swim config reset servers.web-01.swims_port

# Also works for SSH port
swim config set servers.web-01.port 2222
```

### swim list Display

Show swims_port when non-default:

```
Project: hosts
  web-01    192.168.1.10    admin    (port 22, swims 9000)
  db-01     192.168.1.20    root     (port 22)
```

## Error Handling

### SSH-Based Port Verification

When swims connection fails, verify configuration via SSH:

1. Attempt SSH connection to the server
2. Read server's swims config (`~/.config/swim/config.toml` on remote)
3. Compare client and server port settings

### Error Messages

**Ports match, service not running:**
```
Error: swims service not running on web-01
The server is configured for port 9000, but the service is not responding.
Run 'swims start' on the server to start the daemon.
```

**Port mismatch (misconfiguration):**
```
Error: Port mismatch on web-01
  Client configured: 9000
  Server configured: 8018
Update your config: swim config set servers.web-01.swims_port 8018
```

**SSH verification failed:**
```
Error: Cannot connect to swims on web-01 (192.168.1.10:9000)
Unable to verify server config via SSH.
```

### Validation

- Port range: 1-65535
- Server alias must exist when using `swim config set servers.<alias>...`
- Warning for privileged ports (< 1024)

## Testing

### Unit Tests

- `Server.swims_port` serialization/deserialization
- Port resolution logic (server → global → fallback)
- Config command parsing for `servers.<alias>.swims_port` path
- Validation (port range, alias existence)

### Integration Tests

- `SwimsClient` uses correct port per server
- `swim add --swims-port` creates server with custom port
- `swim config set/get/reset` for server properties

### Contract Tests

- TOML format with optional `swims_port` field
- Backwards compatibility (configs without `swims_port` still work)

## Implementation Files

- `swim/core/config.py` - Server dataclass, serialization
- `swim/core/swims_client.py` - Explicit port parameter
- `swim/commands/add.py` - `--swims-port` flag
- `swim/commands/config.py` - Server property path parsing
- `swim/commands/list.py` - Display swims_port
- `swim/commands/execute.py` - Port resolution before client creation
- `swim/commands/health.py` - Port resolution, SSH verification on failure
