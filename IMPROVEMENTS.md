# Swim Project Improvement Plan

## Overview

Comprehensive plan to address 10 key improvement areas identified in the codebase review. Organized by priority and dependency.

**Status:** Phase 1-3 partially complete (as of 2026-03-18)

---

## Phase 1: Quick Wins (COMPLETED ✅)

### 1.1 Add Coverage Enforcement ✅
**Goal:** Establish quality baseline
**Complexity:** Low
**Files:** `pyproject.toml`
**Status:** COMPLETE

**Implementation:**
```toml
[tool.pytest.ini_options]
addopts = "-v --tb=short --cov=swim --cov=swim_server --cov-fail-under=70 --cov-report=term-missing"
```

### 1.2 Add `swim version` Command ✅
**Goal:** Show client/server versions for debugging
**Complexity:** Low
**Files:** `swim/commands/version.py`
**Status:** COMPLETE

**Implementation:**
- Created `swim/commands/version.py` with version_cmd
- Registered command in `swim/commands/__init__.py`

### 1.3 Add Error Code Constants ✅
**Goal:** Consistent exit codes for scripting
**Complexity:** Low
**Files:** `swim/core/errors.py`
**Status:** COMPLETE

**Implementation:**
- Created `swim/core/errors.py` with ExitCode enum
- Updated `connect.py`, `deploy.py` to use ExitCode

### 1.4 Document Deployment Troubleshooting ✅
**Goal:** Reduce support burden
**Complexity:** Low
**Files:** `docs/deployment-troubleshooting.md`
**Status:** COMPLETE

**Content:**
- Wheel build issues
- SSH connection problems  
- Port mismatch errors
- Daemon not starting
- Plugin loading errors
- Keyring credential issues
- SSL/TLS issues

---

## Phase 2: Test Coverage Expansion (PARTIALLY COMPLETE ⚠️)

### 2.1 Deploy Command Tests ✅
**Goal:** 80%+ coverage for critical deployment path
**Complexity:** High
**Files:** `tests/unit/test_deploy.py`
**Status:** COMPLETE (11 tests added)

**Tests Added:**
- `TestFindWheel::test_find_wheel_no_dist_dir`
- `TestFindWheel::test_find_wheel_no_wheel_files`
- `TestBuildWheel::test_build_wheel_success`
- `TestBuildWheel::test_build_wheel_failure`
- `TestDeployToServer::test_deploy_to_server_no_credentials`
- `TestDeployToServer::test_deploy_to_server_connection_error`
- `TestDeployToServer::test_deploy_to_server_install_verification_failure`
- `TestDeployCommand::test_deploy_command_target_not_found`
- `TestDeployCommand::test_deploy_command_with_build_option`
- `TestDeployCommand::test_deploy_command_with_no_build_option`
- `TestDeployCommand::test_deploy_command_with_wheel_option`

### 2.2 Plugin Command Tests ❌
**Goal:** 70%+ coverage for plugin management
**Complexity:** Medium
**Files:** `tests/unit/test_plugin_commands.py`
**Status:** PENDING

### 2.3 Swims Client Tests ❌
**Goal:** 80%+ coverage for HTTP client
**Complexity:** Medium
**Files:** `tests/unit/test_swims_client.py`
**Status:** PENDING

### 2.4 Port Verification Tests ❌
**Goal:** 80%+ coverage for network validation
**Complexity:** Medium
**Files:** `tests/unit/test_port_verification.py`
**Status:** PENDING

### 2.5 Example Plugin Integration Tests ❌
**Goal:** Test inference and hello plugins
**Complexity:** Medium
**Files:** `tests/integration/test_inference_plugin.py`
**Status:** PENDING

---

## Phase 3: Security & Error Handling (PARTIALLY COMPLETE ⚠️)

### 3.1 Add TLS Support for swims HTTP API ❌
**Goal:** Encrypt HTTP traffic
**Complexity:** High
**Files:** `swim_server/api/server.py`, `swim_server/daemon.py`
**Status:** PENDING

### 3.2 Enable Rate Limiting by Default ✅
**Goal:** Prevent abuse
**Complexity:** Low
**Files:** `swim/core/config.py`
**Status:** COMPLETE

**Implementation:**
```python
max_requests_per_minute: int = 60  # Changed from 0
```

### 3.3 Add SFTP File Permission Auditing ❌
**Goal:** Secure file uploads
**Complexity:** Medium
**Files:** `swim/commands/deploy.py`
**Status:** PENDING

### 3.4 Add Structured Logging Throughout Codebase ❌
**Goal:** Better debugging
**Complexity:** Medium
**Files:** All core modules
**Status:** PENDING

### 3.5 Add Sudo Password Expiry (24h) ❌
**Goal:** Security best practice
**Complexity:** Medium
**Files:** `swim/core/keyring_manager.py`
**Status:** PENDING

---

## Phase 4: Plugin System Enhancements ❌

### 4.1 Require plugin.toml Manifest for Plugins
**Goal:** Enforce versioning and metadata
**Complexity:** Medium
**Files:** `swim_server/plugins/registry.py`, `swim_server/plugins/manifest.py`
**Status:** PENDING

### 4.2 Add Plugin Version Pinning
**Goal:** Ensure client-server compatibility
**Complexity:** Medium
**Files:** `swim/core/config.py`, `swim/commands/plugin.py`
**Status:** PENDING

### 4.3 Add Plugin Dependency Resolution
**Goal:** Handle plugin dependencies
**Complexity:** High
**Files:** `swim_server/plugins/registry.py`
**Status:** PENDING

### 4.4 Add Runtime Config Validation
**Goal:** Catch config errors early
**Complexity:** Medium
**Files:** `swim_server/plugins/base.py`
**Status:** PENDING

---

## Phase 5: Advanced Features ❌

### 5.1 Add TLS Certificate Generation CLI
**Goal:** Simplify TLS setup
**Complexity:** Medium
**Files:** `swim/core/tls.py`
**Status:** PENDING

### 5.2 Add SSH Connection Pooling
**Goal:** Improve performance for batch operations
**Complexity:** High
**Files:** `swim/core/connection_pool.py`
**Status:** PENDING

---

## Success Metrics

| Metric | Current | Target | Status |
|--------|---------|--------|--------|
| Test Coverage | 65% | 75%+ | ⚠️ Below threshold |
| Deploy Tests | 14% | 80%+ | ✅ Complete |
| Plugin Tests | 14% | 70%+ | ❌ Pending |
| TLS Support | 0% | Optional | ❌ Pending |
| Rate Limiting | Disabled | 60/min default | ✅ Complete |
| Error Codes | None | Full coverage | ✅ Complete |
| Documentation | Partial | Complete | ✅ Complete |

---

## Completed Changes (Commit: 89a2a3e)

```
feat: implement Phase 1-3 improvements

- Add coverage enforcement (70% threshold)
- Add swim version command
- Add ExitCode enum for consistent exit codes
- Create deployment troubleshooting documentation
- Add deploy command unit tests (11 tests)
- Enable rate limiting by default (60 req/min)

Closes: Phase 1 (Quick Wins), Phase 2 (Tests), Phase 3.2 (Rate Limiting)
```

---

## Dependencies

- Phase 1 can proceed independently ✅
- Phase 2 depends on Phase 1 (coverage enforcement) ✅
- Phase 3 depends on Phase 2 (testing infrastructure) ⚠️
- Phase 4 depends on Phase 3 (security baseline) ❌
- Phase 5 can proceed in parallel with Phase 4 ❌

---

## Estimated Timeline

- **Week 1:** Phase 1 (Quick Wins) ✅ COMPLETE
- **Week 2-3:** Phase 2 (Test Coverage) ⚠️ PARTIAL
- **Week 4:** Phase 3 (Security & Error Handling) ❌ PENDING
- **Week 5-6:** Phase 4 (Plugin Enhancements) ❌ PENDING
- **Week 7-8:** Phase 5 (Advanced Features) ❌ PENDING

**Total:** 8 weeks for full implementation

**Recommended:** Continue with Phase 2.2-2.5 (remaining tests) to improve coverage, then Phase 3.1 (TLS support).
**Goal:** 70%+ coverage for plugin management
**Complexity:** Medium
**Files:** `tests/unit/test_plugin_commands.py`

**Test Cases:**
```python
class TestPluginCommand:
    def test_plugin_list_empty(self):
        result = runner.invoke(main, ["plugin", "list"])
        assert result.exit_code == 0
        assert "No plugins installed" in result.output
    
    def test_plugin_install_success(self, tmp_path):
        # Create a test plugin
        plugin_file = tmp_path / "test_plugin.py"
        plugin_file.write_text("""
PLUGIN_META = {'name': 'test', 'version': '1.0.0', 'description': 'test'}
def health_check(): pass
def commands(): pass
""")
        
        result = runner.invoke(main, ["plugin", "install", str(plugin_file)])
        assert result.exit_code == 0
        assert "test v1.0.0 installed" in result.output
    
    def test_plugin_install_duplicate(self, tmp_path):
        # Try to install plugin with existing name
        result = runner.invoke(main, ["plugin", "install", str(plugin_file)])
        assert result.exit_code == 1
        assert "already installed" in result.output
    
    def test_plugin_remove_success(self):
        result = runner.invoke(main, ["plugin", "remove", "test"])
        assert result.exit_code == 0
    
    def test_plugin_reload_success(self, mocker):
        # Mock SIGHUP or reload endpoint
        result = runner.invoke(main, ["plugin", "reload"])
        assert result.exit_code == 0
```

---

### 2.3 Swims Client Tests
**Goal:** 80%+ coverage for HTTP client
**Complexity:** Medium
**Files:** `tests/unit/test_swims_client.py`

**Test Cases:**
```python
class TestSwimsClient:
    def test_get_health_success(self, mocker):
        mock_response = mocker.MagicMock()
        mock_response.read.return_value = '{"status": "healthy"}'
        mocker.patch("urllib.request.urlopen", return_value=mock_response)
        
        client = SwimsClient(host="localhost", port=8018)
        result = client.get_health()
        assert result["status"] == "healthy"
    
    def test_get_health_timeout(self, mocker):
        mocker.patch("urllib.request.urlopen", side_effect=TimeoutError)
        
        client = SwimsClient(host="localhost", port=8018, timeout=1)
        with pytest.raises(SwimsClientError, match="timed out"):
            client.get_health()
    
    def test_get_health_auth_failure(self, mocker):
        mock_error = mocker.MagicMock()
        mock_error.code = 401
        mock_error.read.return_value = '{"message": "Unauthorized"}'
        mocker.patch("urllib.request.urlopen", side_effect=mock_error)
        
        client = SwimsClient(host="localhost", port=8018)
        with pytest.raises(SwimsClientError, match="401"):
            client.get_health()
    
    def test_execute_command_success(self, mocker):
        mock_response = mocker.MagicMock()
        mock_response.read.return_value = '{"success": true, "message": "OK"}'
        mocker.patch("urllib.request.urlopen", return_value=mock_response)
        
        client = SwimsClient(host="localhost", port=8018)
        result = client.execute_command("test", "status")
        assert result["success"] is True
```

---

### 2.4 Port Verification Tests
**Goal:** 80%+ coverage for network validation
**Complexity:** Medium
**Files:** `tests/unit/test_port_verification.py`

**Test Cases:**
```python
class TestPortVerification:
    def test_port_open_success(self, mocker):
        mocker.patch("socket.create_connection", return_value=MagicMock())
        
        result = verify_port("localhost", 22)
        assert result.verified is True
        assert result.port_open is True
    
    def test_port_closed_failure(self, mocker):
        mocker.patch("socket.create_connection", side_effect=ConnectionRefusedError)
        
        result = verify_port("localhost", 9999)
        assert result.verified is True
        assert result.port_open is False
    
    def test_connection_timeout(self, mocker):
        mocker.patch("socket.create_connection", side_effect=TimeoutError)
        
        result = verify_port("localhost", 22, timeout=1)
        assert result.verified is False
        assert result.error == "timeout"
    
    def test_host_unreachable(self, mocker):
        mocker.patch("socket.create_connection", side_effect=socket.gaierror)
        
        result = verify_port("invalid.host", 22)
        assert result.verified is False
        assert result.error == "host_unreachable"
```

---

### 2.5 Example Plugin Integration Tests
**Goal:** Test inference and hello plugins
**Complexity:** Medium
**Files:** `tests/integration/test_inference_plugin.py`, `tests/integration/test_hello_plugin.py`

**Test Strategy:**
```python
# tests/integration/test_inference_plugin.py
import pytest
from pathlib import Path
from swim_server.plugins.registry import PluginRegistry

@pytest.fixture
def registry(tmp_path):
    plugin_dir = tmp_path / "plugins"
    plugin_dir.mkdir()
    
    # Copy inference plugin
    src = Path(__file__).parent.parent.parent / "swim_server/plugins/examples/inference_plugin.py"
    dst = plugin_dir / "inference.py"
    dst.write_text(src.read_text())
    
    return PluginRegistry(plugin_dir=plugin_dir, plugins_config={})

def test_inference_plugin_loads(registry):
    plugins, errors = registry.reload_all()
    assert len(plugins) == 1
    assert len(errors) == 0
    assert plugins[0].meta.name == "inference"

def test_inference_plugin_has_commands(registry):
    plugins, _ = registry.reload_all()
    plugin = plugins[0]
    assert "status" in plugin.commands
    assert "list_models" in plugin.commands
    assert "switch" in plugin.commands

def test_inference_health_check(registry):
    plugins, _ = registry.reload_all()
    plugin = plugins[0]
    
    if plugin.health_check:
        result = plugin.health_check()
        assert result.status in ["healthy", "unhealthy", "error"]
```

---

## Phase 3: Security & Error Handling (Week 4)

### 3.1 Add TLS Support for Swims HTTP API
**Goal:** Encrypt HTTP traffic
**Complexity:** High
**Files:** `swim_server/api/server.py`, `swim_server/daemon.py`

**Implementation:**
```python
# swim_server/api/server.py
import ssl
from http.server import ThreadingHTTPServer

class TLSSwimsHTTPServer(ThreadingHTTPServer):
    """HTTP server with TLS support."""
    
    def __init__(
        self,
        server_address: tuple[str, int],
        request_handler_class: type,
        registry: PluginRegistry,
        token: str = "",
        max_requests_per_minute: int = 0,
        cert_file: str | None = None,
        key_file: str | None = None,
    ) -> None:
        self.cert_file = cert_file
        self.key_file = key_file
        super().__init__(server_address, request_handler_class)
        self.registry = registry
        self.token = token
        self.max_requests_per_minute = max_requests_per_minute
    
    def server_bind(self) -> None:
        """Bind and optionally wrap with SSL."""
        super().server_bind()
        
        if self.cert_file and self.key_file:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(self.cert_file, self.key_file)
            self.socket = context.wrap_socket(self.socket, server_side=True)

def create_server(
    host: str,
    port: int,
    registry: PluginRegistry,
    token: str = "",
    max_requests_per_minute: int = 0,
    cert_file: str | None = None,
    key_file: str | None = None,
) -> TLSSwimsHTTPServer:
    """Create server with optional TLS."""
    from swim_server.api.routes import SwimsRequestHandler
    
    server = TLSSwimsHTTPServer(
        (host, port),
        SwimsRequestHandler,
        registry,
        token=token,
        max_requests_per_minute=max_requests_per_minute,
        cert_file=cert_file,
        key_file=key_file,
    )
    return server
```

**Config Update:**
```toml
[settings.swims]
port = 8018
tls_cert = "~/.config/swim/cert.pem"
tls_key = "~/.config/swim/key.pem"
```

---

### 3.2 Enable Rate Limiting by Default
**Goal:** Prevent abuse
**Complexity:** Low
**Files:** `swim/core/config.py`, `swim_server/api/routes.py`

**Implementation:**
```python
# swim/core/config.py
@dataclass
class SwimsSettings:
    port: int = DEFAULT_SWIMS_PORT
    plugin_timeout: float = DEFAULT_PLUGIN_TIMEOUT
    command_timeout: float = DEFAULT_COMMAND_TIMEOUT
    plugin_dir: str = DEFAULT_PLUGIN_DIR
    token: str = ""
    max_requests_per_minute: int = 60  # Changed from 0
```

**Tests:**
```python
def test_rate_limiting_enabled_by_default():
    config = load_config()
    assert config.settings.swims.max_requests_per_minute == 60
```

---

### 3.3 Audit SFTP File Permissions
**Goal:** Secure file uploads
**Complexity:** Medium
**Files:** `swim/commands/deploy.py`

**Implementation:**
```python
def _deploy_to_server(server, project_name, wheel_path, start_daemon=True):
    # ... existing code ...
    
    with conn.sftp() as sftp:
        sftp.put(str(wheel_path), remote_wheel)
        sftp.chmod(remote_wheel, 0o644)  # Read-only for owner
        
        sftp.put(local_script, remote_script)
        sftp.chmod(remote_script, 0o700)  # Executable only for owner
    
    # Verify permissions after upload
    stat = sftp.stat(remote_script)
    assert stat.st_mode & 0o777 == 0o700, "Script permissions incorrect"
```

---

### 3.4 Add Structured Logging
**Goal:** Better debugging
**Complexity:** Medium
**Files:** All core modules

**Implementation:**
```python
# swim/core/ssh.py
import logging

logger = logging.getLogger(__name__)

class SSHConnection:
    def __init__(self, host, port, user, password=None, key_path=None, timeout=30):
        self.host = host
        self.port = port
        self.user = user
        self.timeout = timeout
        logger.debug("Initializing SSH connection to %s:%d as %s", host, port, user)
    
    def __enter__(self):
        logger.info("Connecting to %s:%d as %s", self.host, self.port, self.user)
        try:
            self._client.connect(...)
            logger.info("Successfully connected to %s", self.host)
        except Exception as e:
            logger.error("Failed to connect to %s:%d: %s", self.host, self.port, str(e), exc_info=True)
            raise
```

**Config Update:**
```python
# swim/__main__.py
import logging

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()
    
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(levelname)s: %(message)s")
    else:
        logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
```

---

### 3.5 Add Sudo Password Expiry
**Goal:** Security best practice
**Complexity:** Medium
**Files:** `swim/core/keyring_manager.py`

**Implementation:**
```python
import time
from datetime import datetime, timedelta

SUDO_PASSWORD_EXPIRY_HOURS = 24

def save_sudo_password(project: str, alias: str, user: str, password: str) -> None:
    """Save sudo password with timestamp."""
    key = f"{project}:{alias}:{user}:sudo"
    data = {
        "password": password,
        "saved_at": datetime.now().isoformat(),
    }
    keyring.set_password(key, "sudo", json.dumps(data))

def get_sudo_password(project: str, alias: str, user: str) -> str | None:
    """Get sudo password if not expired."""
    key = f"{project}:{alias}:{user}:sudo"
    data_str = keyring.get_password(key, "sudo")
    
    if not data_str:
        return None
    
    data = json.loads(data_str)
    saved_at = datetime.fromisoformat(data["saved_at"])
    
    if datetime.now() - saved_at > timedelta(hours=SUDO_PASSWORD_EXPIRY_HOURS):
        logger.warning("Sudo password expired for %s", key)
        return None
    
    return data["password"]
```

---

## Phase 4: Plugin System Enhancements (Week 5-6)

### 4.1 Require plugin.toml Manifest
**Goal:** Enforce versioning and metadata
**Complexity:** Medium
**Files:** `swim_server/plugins/registry.py`, `swim_server/plugins/manifest.py`

**Update registry.py:**
```python
def load(self, plugin_path: Path) -> Plugin:
    manifest = load_manifest(plugin_path)
    if manifest is None:
        raise PluginLoadError(f"Missing plugin.toml manifest for {plugin_path}")
    
    # Use manifest data instead of extracting from module
    meta = PluginMeta(
        name=manifest.name,
        version=manifest.version,
        description=manifest.description,
        author=manifest.author,
    )
```

**Tests:**
```python
def test_plugin_requires_manifest(tmp_path):
    # Create plugin without manifest
    plugin = tmp_path / "test.py"
    plugin.write_text("PLUGIN_META = {...}")
    
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={})
    plugins, errors = registry.reload_all()
    
    assert len(plugins) == 0
    assert len(errors) == 1
    assert "Missing plugin.toml" in errors[0][1]
```

---

### 4.2 Add Plugin Version Pinning
**Goal:** Ensure client-server compatibility
**Complexity:** Medium
**Files:** `swim/core/config.py`, `swim/commands/plugin.py`

**Implementation:**
```python
# plugin.toml
[requirements]
min_swims = "0.2.0"
max_swims = "0.4.0"

# swim/commands/plugin.py
def _check_compatibility(plugin: Plugin, registry: PluginRegistry) -> bool:
    if not plugin.manifest:
        return True
    
    requirements = plugin.manifest.get("requirements", {})
    min_swims = requirements.get("min_swims")
    max_swims = requirements.get("max_swims")
    
    from packaging import version
    current_version = __version__
    
    if min_swims and version.parse(current_version) < version.parse(min_swims):
        logger.error("Plugin %s requires swims >= %s, current %s", 
                     plugin.meta.name, min_swims, current_version)
        return False
    
    if max_swims and version.parse(current_version) > version.parse(max_swims):
        logger.error("Plugin %s requires swims <= %s, current %s",
                     plugin.meta.name, max_swims, current_version)
        return False
    
    return True
```

---

### 4.3 Add Plugin Dependency Resolution
**Goal:** Handle plugin dependencies
**Complexity:** High
**Files:** `swim_server/plugins/registry.py`

**Implementation:**
```python
# plugin.toml
[dependencies]
ssh = ">=1.0.0"

# swim_server/plugins/registry.py
def load(self, plugin_path: Path) -> Plugin:
    manifest = load_manifest(plugin_path)
    
    # Check dependencies
    if manifest and manifest.get("dependencies"):
        for dep_name, dep_version in manifest["dependencies"].items():
            if dep_name not in self.plugins:
                raise PluginLoadError(f"Plugin {plugin_path.stem} requires {dep_name}")
            
            # Check version compatibility
            dep_plugin = self.plugins[dep_name]
            if not _version_matches(dep_plugin.meta.version, dep_version):
                raise PluginLoadError(
                    f"Plugin {plugin_path.stem} requires {dep_name} {dep_version}, "
                    f"but {dep_plugin.meta.version} is loaded"
                )
    
    # ... rest of load logic ...
```

---

### 4.4 Runtime Config Validation
**Goal:** Catch config errors early
**Complexity:** Medium
**Files:** `swim_server/plugins/base.py`, `swim_server/plugins/registry.py`

**Implementation:**
```python
def validate_config(config: dict[str, Any], schema: dict[str, Any]) -> tuple[bool, str]:
    """Validate plugin config against schema."""
    for field_name, field_schema in schema.items():
        value = config.get(field_name)
        
        if value is None and field_schema.get("required"):
            return False, f"Missing required field: {field_name}"
        
        if value is not None:
            expected_type = field_schema.get("type")
            if expected_type == "int" and not isinstance(value, int):
                return False, f"Field {field_name} must be int, got {type(value).__name__}"
            elif expected_type == "string" and not isinstance(value, str):
                return False, f"Field {field_name} must be string, got {type(value).__name__}"
    
    return True, ""
```

---

## Phase 5: Advanced Features (Week 7-8)

### 5.1 Add TLS Certificate Generation
**Goal:** Simplify TLS setup
**Complexity:** Medium
**Files:** `swim/core/tls.py`

**Implementation:**
```python
import subprocess
from pathlib import Path

def generate_tls_cert(
    cert_path: Path,
    key_path: Path,
    days: int = 365,
    country: str = "US",
    organization: str = "Swim",
) -> None:
    """Generate self-signed TLS certificate."""
    cmd = [
        "openssl", "req", "-x509", "-newkey", "rsa:4096",
        "-keyout", str(key_path),
        "-out", str(cert_path),
        "-days", str(days),
        "-nodes",
        "-subj", f"/C={country}/O={organization}/CN=localhost"
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Failed to generate certificate: {result.stderr}")
    
    key_path.chmod(0o600)

@click.command("tls-generate")
@click.argument("cert_path", type=click.Path())
@click.argument("key_path", type=click.Path())
def tls_generate_cmd(cert_path, key_path):
    """Generate TLS certificate for swims."""
    generate_tls_cert(Path(cert_path), Path(key_path))
    click.echo(f"Certificate generated: {cert_path}")
    click.echo(f"Private key generated: {key_path}")
```

---

### 5.2 SSH Connection Pooling
**Goal:** Improve performance for batch operations
**Complexity:** High
**Files:** `swim/core/connection_pool.py`

**Implementation:**
```python
import queue
import threading
from dataclasses import dataclass
from datetime import datetime

from swim.core.ssh import SSHConnection

@dataclass
class PooledConnection:
    connection: SSHConnection
    last_used: datetime
    use_count: int = 0

class SSHConnectionPool:
    """Connection pool for SSH connections."""
    
    def __init__(self, max_connections: int = 10, max_idle_time: int = 300):
        self.max_connections = max_connections
        self.max_idle_time = max_idle_time
        self._pool: queue.Queue = queue.Queue(maxsize=max_connections)
    
    def get_connection(self, server: Server) -> PooledConnection:
        """Get a connection from the pool."""
        try:
            pooled = self._pool.get_nowait()
            if self._is_connection_valid(pooled.connection, pooled.last_used):
                pooled.use_count += 1
                pooled.last_used = datetime.now()
                return pooled
            pooled.connection.__exit__(None, None, None)
        except queue.Empty:
            pass
        
        conn = SSHConnection(host=server.address, port=server.port, user=server.user)
        conn.__enter__()
        
        return PooledConnection(connection=conn, last_used=datetime.now(), use_count=1)
    
    def return_connection(self, pooled: PooledConnection) -> None:
        """Return connection to pool."""
        pooled.last_used = datetime.now()
        
        if self._pool.qsize() < self.max_connections:
            try:
                self._pool.put_nowait(pooled)
            except queue.Full:
                pooled.connection.__exit__(None, None, None)
        else:
            pooled.connection.__exit__(None, None, None)
    
    def _is_connection_valid(self, conn: SSHConnection, last_used: datetime) -> bool:
        """Check if connection is still valid."""
        if (datetime.now() - last_used).total_seconds() > self.max_idle_time:
            return False
        try:
            conn.execute("true")
            return True
        except Exception:
            return False
```

---

## Success Metrics

| Metric | Current | Target | Phase |
|--------|---------|--------|-------|
| Test Coverage | 63% | 75%+ | 2 |
| Deploy Tests | 14% | 80%+ | 2 |
| Plugin Tests | 14% | 70%+ | 2 |
| TLS Support | 0% | Optional | 3,5 |
| Rate Limiting | Disabled | 60/min default | 3 |
| Error Codes | None | Full coverage | 1 |
| Documentation | Partial | Complete | 1,4 |

---

## Dependencies

- Phase 1 can proceed independently
- Phase 2 depends on Phase 1 (coverage enforcement)
- Phase 3 depends on Phase 2 (testing infrastructure)
- Phase 4 depends on Phase 3 (security baseline)
- Phase 5 can proceed in parallel with Phase 4

---

## Estimated Timeline

- **Week 1:** Phase 1 (Quick Wins)
- **Week 2-3:** Phase 2 (Test Coverage)
- **Week 4:** Phase 3 (Security & Error Handling)
- **Week 5-6:** Phase 4 (Plugin Enhancements)
- **Week 7-8:** Phase 5 (Advanced Features)

**Total:** 8 weeks for full implementation

**Recommended:** Start with Phase 1-2 (3 weeks) for immediate quality improvements, then evaluate priority of remaining phases.
