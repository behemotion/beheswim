# SSH CLI Fallback & Health Load-Error Visibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended), superpowers:executing-plans, or — if continuing this plan in a fresh session — handoff to write a resume document first, then one of the two above. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix two bugs discovered during a live deploy to the homelab servers: (1) `swim_server/api/routes.py`'s `/health` endpoint silently reports `"status": "healthy"` even when a plugin fails to load, hiding real outages; (2) `swim/core/ssh.py`'s paramiko-based `SSHConnection` cannot connect at all on this Mac because macOS Local Network Privacy blocks raw sockets opened by the unsigned/ad-hoc-signed `uv`-managed Python interpreter, breaking `swim deploy`, `swim exec`, and `swim health --ssh`.

**Architecture:** For bug 1, thread the registry's existing `load_errors` list (already collected during `reload_all()`, already exposed on `POST /reload`) through to the `GET /health` response, and downgrade `overall_status` when errors are present. For bug 2, mirror the precedent already shipped in `swim/core/swims_client.py` (`_request_via_curl`): when paramiko's connect raises the specific "no route to host" style error caused by the OS-level socket block, fall back to shelling out to the system-signed `ssh`/`scp` binaries, which are exempt from the restriction. Unlike the one-shot HTTP client, `SSHConnection` is a stateful session (`execute()`, `sftp()` called multiple times per `with` block), so the fallback is a per-instance mode (`self._use_cli`) set once at `__enter__` and consulted by every subsequent method.

**Tech Stack:** Python 3.13, `paramiko` (existing dependency), stdlib `subprocess`, `errno`, `pytest` + `pytest-cov` for tests (existing test stack, `monkeypatch.setattr(paramiko, "SSHClient", ...)` pattern already used in `tests/unit/test_ssh.py`).

## Global Constraints

- Python 3.13+ typing (PEP 604 `X | None`, no `Optional`/`List`/`Dict`) — match existing style in both files.
- TDD mandatory (Constitution IV): write the failing test before the implementation for every step below.
- `ruff check .` must pass with zero errors before any commit.
- `pytest` must pass; do not lower `--cov-fail-under=70` in `pyproject.toml` to make a commit succeed.
- No raw `print()` — these are library modules with no UI surface anyway; use `logger` if any logging is added.
- Every new/modified public method needs a docstring in the existing Google-style format used throughout both files (`Args:`/`Returns:`/`Raises:`).
- Out of scope, explicitly deferred (do not implement): a CLI fallback for `SSHConnection.get_interactive_channel()` (used by `swim <target>`, the interactive connect command). That failure mode needs a pty/subprocess streaming redesign, not a request/response shim, and is a separate, larger piece of work. Note it in the final commit message as a known follow-up.

---

## File Structure

- Modify: `swim_server/api/routes.py` — `_handle_health` gains a `load_errors` field and downgrades `overall_status` when the registry has any.
- Modify: `swim/core/ssh.py` — add local-network-privacy detection, a CLI-backed command executor, and a CLI-backed SFTP shim; wire both into `SSHConnection.__enter__`, `.execute()`, and `.sftp()`.
- Test: `tests/unit/test_swims_api.py` — new test in `TestHealthEndpoint` for the load-error case.
- Test: `tests/unit/test_ssh.py` — new tests for the CLI fallback path (connect-time detection, `execute()`, `sftp()`).

---

### Task 1: Surface plugin load errors on `GET /health`

**Files:**
- Modify: `swim_server/api/routes.py:91-159` (`_handle_health`)
- Test: `tests/unit/test_swims_api.py` (add to `TestHealthEndpoint`, after `test_health_endpoint_returns_basic_response` at line 116)

**Interfaces:**
- Consumes: `PluginRegistry.load_errors: list[tuple[Path, str]]` (already exists, `swim_server/plugins/registry.py:88`); `HealthStatus` enum (`swim_server/plugins/base.py:23-30`, values `"healthy"`, `"unhealthy"`, `"degraded"`, `"timeout"`, `"error"`).
- Produces: `/health` JSON response gains `"load_errors": [{"file": str, "error": str}, ...]` (omitted when empty, same convention `_handle_reload` already uses at `routes.py:235-239`). `overall_status` becomes `"unhealthy"` when `registry.load_errors` is non-empty, regardless of what loaded plugins report.

- [ ] **Step 1: Write the failing test**

Add this to `tests/unit/test_swims_api.py`, inside `class TestHealthEndpoint` (it needs its own registry/server since `server_with_plugin` only loads a valid plugin — copy the `server_with_plugin` fixture pattern inline rather than reusing it, so the broken plugin is isolated to this test):

```python
    def test_health_reports_plugin_load_errors(
        self, temp_plugin_dir: Path
    ) -> None:
        """A plugin that fails to load must not be reported as healthy."""
        broken_plugin = temp_plugin_dir / "broken.py"
        broken_plugin.write_text('''"""Plugin with a manifest/code version mismatch."""
PLUGIN_META = {
    "name": "broken",
    "version": "2.3.0",
    "description": "Deliberately mismatched for the test",
}
''')
        manifest = temp_plugin_dir / "broken.toml"
        manifest.write_text('''[plugin]
name = "broken"
version = "2.2.0"
description = "Stale manifest version"
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()
        assert registry.load_errors, "fixture setup should produce a load error"

        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("", 0))
            port = s.getsockname()[1]

        from swim_server.api.server import create_server

        server = create_server("127.0.0.1", port, registry)
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.daemon = True
        server_thread.start()
        time.sleep(0.1)

        conn = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("GET", "/health")
            response = conn.getresponse()
            data = json.loads(response.read())
        finally:
            conn.close()
            server.shutdown()
            registry.shutdown()

        assert data["status"] == "unhealthy"
        assert "load_errors" in data
        assert data["load_errors"][0]["file"].endswith("broken.py")
        assert "version" in data["load_errors"][0]["error"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_swims_api.py::TestHealthEndpoint::test_health_reports_plugin_load_errors -v`
Expected: FAIL — `assert data["status"] == "unhealthy"` fails because current code returns `"healthy"` (`AssertionError: assert 'healthy' == 'unhealthy'`), and/or `KeyError`/`assert "load_errors" in data` fails since the key doesn't exist yet.

- [ ] **Step 3: Implement the fix**

In `swim_server/api/routes.py`, replace the tail of `_handle_health` (from the `response: dict[str, Any] = {...}` block at line 141 through `self._send_json(response)` at line 159):

```python
        response: dict[str, Any] = {
            "status": overall_status.value,
            "message": self._get_status_message(overall_status),
            "timestamp": datetime.now(UTC).isoformat(),
        }

        if registry.load_errors:
            response["status"] = HealthStatus.UNHEALTHY.value
            response["message"] = (
                f"{len(registry.load_errors)} plugin(s) failed to load"
            )
            response["load_errors"] = [
                {"file": str(path), "error": err}
                for path, err in registry.load_errors
            ]

        if verbose or plugins_health:
            response["plugins"] = plugins_health

        if verbose:
            response["system"] = {
                "hostname": platform.node(),
                "uptime": uptime,
                "cpu": cpu_percent,
                "memory": memory_percent,
                "load": load_avg,
            }

        self._send_json(response)
```

This keeps the existing `overall_status` computation (based on loaded plugins' health checks) but always escalates to unhealthy and attaches `load_errors` when the registry has any — a plugin that failed to load entirely is a strictly worse condition than one that loaded and reported degraded/unhealthy.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_swims_api.py::TestHealthEndpoint::test_health_reports_plugin_load_errors -v`
Expected: PASS

- [ ] **Step 5: Run the full API test file to check for regressions**

Run: `pytest tests/unit/test_swims_api.py -v`
Expected: all tests PASS, including the existing `test_health_endpoint_returns_basic_response` (which loads a valid plugin with no load errors, so `data["status"] == "healthy"` still holds there).

- [ ] **Step 6: Lint and commit**

```bash
ruff check swim_server/api/routes.py tests/unit/test_swims_api.py
git add swim_server/api/routes.py tests/unit/test_swims_api.py
git commit -m "fix(api): surface plugin load errors on GET /health

A plugin that fails to load (e.g. manifest/PLUGIN_META version
mismatch) was previously invisible to /health — it just reported
'status: healthy' with an empty plugins list. Only POST /reload
exposed load_errors. This silently broke inference monitoring on
strix-halo after a manifest version drifted from its plugin code."
```

---

### Task 2: Detect the macOS Local Network Privacy failure and add a CLI command-execution fallback

**Files:**
- Modify: `swim/core/ssh.py:1-163` (imports, `SSHConnection.__enter__`, `SSHConnection.execute`)
- Test: `tests/unit/test_ssh.py` (new tests, follow the existing `mock_ssh` fixture pattern from `tests/conftest.py:93-116`)

**Interfaces:**
- Consumes: nothing new from other tasks (independent of Task 1).
- Produces: `SSHConnection._use_cli: bool` (instance attribute, default `False`, set `True` in `__enter__` when the fallback activates); `SSHConnection._ssh_cli_base() -> list[str]`; `SSHConnection._execute_via_cli(command: str) -> CommandResult`. Task 3 consumes both of these plus `_use_cli`.

- [ ] **Step 1: Write the failing test for detection + fallback probe success**

Add to `tests/unit/test_ssh.py`:

```python
class TestCliFallback:
    """Tests for the system-ssh fallback used when paramiko cannot open a
    raw socket (macOS Local Network Privacy blocks unsigned interpreters)."""

    def test_falls_back_to_cli_on_no_valid_connections_error(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """NoValidConnectionsError wrapping EHOSTUNREACH triggers CLI fallback."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection

        underlying = OSError(65, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        captured_cmds: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            captured_cmds.append(cmd)
            return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            assert conn._use_cli is True

        assert captured_cmds, "expected a CLI probe to have been run"
        probe_cmd = captured_cmds[0]
        assert probe_cmd[0] == "ssh"
        assert "-i" in probe_cmd and "/k" in probe_cmd
        assert "admin@192.168.1.10" in probe_cmd

    def test_raises_original_error_when_cli_probe_also_fails(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """If the CLI probe fails too, surface the original connection error."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection, SSHConnectionError

        underlying = OSError(65, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(
                cmd, returncode=255, stdout=b"", stderr=b"ssh: connect to host 192.168.1.10 port 22: No route to host\n"
            )

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with pytest.raises(SSHConnectionError):
            with conn:
                pass

    def test_execute_routes_through_cli_after_fallback_activates(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Once CLI fallback is active, execute() must not touch paramiko."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection

        underlying = OSError(65, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if len(calls) == 1:
                # connect-time probe
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            return subprocess.CompletedProcess(
                cmd, returncode=0, stdout=b"hello\n", stderr=b""
            )

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            result = conn.execute("echo hello")

        assert result.exit_code == 0
        assert result.stdout == "hello\n"
        assert mock_ssh.exec_command.call_count == 0, "paramiko must not be used"
        assert len(calls) == 2
        assert calls[1][-1] == "echo hello"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/unit/test_ssh.py::TestCliFallback -v`
Expected: FAIL — `AttributeError: 'SSHConnection' object has no attribute '_use_cli'` (or `NoValidConnectionsError` propagates uncaught past the `with conn:` block instead of being handled), since none of this exists yet.

- [ ] **Step 3: Implement detection + CLI executor in `swim/core/ssh.py`**

Add imports at the top (after the existing `import socket` at line 13):

```python
import errno
import shlex
import subprocess
```

Add this module-level constant and function after the `SSHAuthenticationError` class (after line 44):

```python
_LOCAL_NETWORK_PRIVACY_ERRNOS = {errno.ENETUNREACH, errno.EHOSTUNREACH}


def _is_local_network_privacy_error(exc: OSError) -> bool:
    """Detect macOS Local Network Privacy blocking a raw socket connect.

    macOS silently blocks raw-socket connections (ENETUNREACH/EHOSTUNREACH)
    from unsigned/ad-hoc-signed Python interpreters (e.g. uv-managed venvs)
    even when the host is reachable. paramiko aggregates per-address
    failures into ``NoValidConnectionsError``, which reports ``errno=None``
    on itself but keeps the real per-address errors in ``.errors``.

    Args:
        exc: The OSError raised by paramiko's connect().

    Returns:
        True if this looks like the local network privacy block.
    """
    if isinstance(exc, paramiko.ssh_exception.NoValidConnectionsError):
        return any(
            getattr(sub_exc, "errno", None) in _LOCAL_NETWORK_PRIVACY_ERRNOS
            for sub_exc in exc.errors.values()
        )
    return exc.errno in _LOCAL_NETWORK_PRIVACY_ERRNOS
```

Add these methods to `SSHConnection` (place after `__init__`, before `__enter__`):

```python
    def _ssh_cli_base(self) -> list[str]:
        """Build the base system `ssh` command for this connection.

        Returns:
            Argument list, missing only the remote command.
        """
        cmd = [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", f"ConnectTimeout={self.timeout}",
            "-o", "StrictHostKeyChecking=accept-new",
            "-p", str(self.port),
        ]
        if self.key_path:
            cmd += ["-i", self.key_path]
        cmd.append(f"{self.user}@{self.host}")
        return cmd

    def _execute_via_cli(self, command: str) -> CommandResult:
        """Run a command through the system `ssh` binary.

        Used when paramiko cannot open a raw socket (see
        `_is_local_network_privacy_error`); the system `ssh` binary is
        Apple-signed and exempt from that restriction.

        Args:
            command: The command to execute remotely.

        Returns:
            CommandResult with exit code, stdout, and stderr.

        Raises:
            SSHError: If the local `ssh` binary is not installed, or the
                command times out.
        """
        cmd = self._ssh_cli_base() + [command]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, timeout=self.timeout + 5
            )
        except subprocess.TimeoutExpired:
            raise SSHError("Command timed out") from None
        except FileNotFoundError:
            raise SSHError("ssh binary not found for CLI fallback") from None

        return CommandResult(
            exit_code=proc.returncode,
            stdout=proc.stdout.decode("utf-8", errors="replace"),
            stderr=proc.stderr.decode("utf-8", errors="replace"),
        )

    def _verify_cli_fallback(self) -> None:
        """Probe connectivity/auth via the system ssh binary.

        Raises:
            SSHAuthenticationError: If the probe fails on authentication.
            SSHConnectionError: If the probe fails for any other reason.
        """
        result = self._execute_via_cli("true")
        if result.exit_code == 0:
            return
        stderr = result.stderr.strip()
        if "permission denied" in stderr.lower():
            raise SSHAuthenticationError(stderr or "ssh CLI authentication failed")
        raise SSHConnectionError(
            self.host, stderr or f"ssh CLI exited {result.exit_code}"
        )
```

Modify `__enter__`'s `except OSError as e:` clause (currently `swim/core/ssh.py:126-128`):

```python
        except OSError as e:
            if _is_local_network_privacy_error(e):
                self._verify_cli_fallback()
                self._use_cli = True
                return self
            self._client.close()
            raise SSHConnectionError(self.host, f"Connection refused: {e}") from e
```

Add `self._use_cli: bool = False` in `__init__`, right after `self._client: paramiko.SSHClient | None = None` (line 91).

Modify `execute()` (currently `swim/core/ssh.py:141-163`) to check the flag first:

```python
    def execute(self, command: str) -> CommandResult:
        """Execute a command on the remote server.

        Args:
            command: The command to execute.

        Returns:
            CommandResult with exit code, stdout, and stderr.

        Raises:
            SSHError: If not connected.
        """
        if self._use_cli:
            return self._execute_via_cli(command)

        if self._client is None:
            raise SSHError("Not connected")

        stdin, stdout, stderr = self._client.exec_command(command)
        exit_code = stdout.channel.recv_exit_status()

        return CommandResult(
            exit_code=exit_code,
            stdout=stdout.read().decode("utf-8"),
            stderr=stderr.read().decode("utf-8"),
        )
```

Note `_verify_cli_fallback` raising `SSHAuthenticationError` needs to propagate out of `__enter__` uncaught by the surrounding `except OSError` — since it's a different exception type than `OSError`'s branch already exited, this is fine as written (the raise happens inside the `except OSError` handler, so it propagates normally once raised).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/unit/test_ssh.py -v`
Expected: PASS for all tests in the file, including the three new `TestCliFallback` tests and all pre-existing ones (they don't hit the `OSError` branch, so behavior for the happy path and existing error paths is unchanged).

- [ ] **Step 5: Lint and commit**

```bash
ruff check swim/core/ssh.py tests/unit/test_ssh.py
git add swim/core/ssh.py tests/unit/test_ssh.py
git commit -m "fix(ssh): fall back to system ssh binary when paramiko is blocked

macOS Local Network Privacy silently blocks raw-socket connections
from unsigned/ad-hoc-signed Python interpreters (uv-managed venvs),
even when the host is reachable — the same issue already worked
around in swims_client.py for HTTP. paramiko raises
NoValidConnectionsError in this case; detect it and shell out to the
Apple-signed ssh binary instead. Covers SSHConnection.execute();
sftp() fallback is a separate commit."
```

---

### Task 3: CLI-backed SFTP shim

**Files:**
- Modify: `swim/core/ssh.py` (add `_SFTPStatResult`, `_CliSftpShim`, update `SSHConnection.sftp()`)
- Test: `tests/unit/test_ssh.py` (new `TestCliSftpShim` class)

**Interfaces:**
- Consumes: `SSHConnection._use_cli`, `SSHConnection._ssh_cli_base()` (Task 2). Adds `SSHConnection._scp_cli_base() -> list[str]`.
- Produces: `_CliSftpShim` exposing `.put(localpath: str, remotepath: str) -> None`, `.chmod(path: str, mode: int) -> None`, `.stat(path: str) -> _SFTPStatResult` (with `.st_mode: int`), `.close() -> None` — the same subset of paramiko's `SFTPClient` interface that `swim/commands/deploy.py:130-146` actually calls.

- [ ] **Step 1: Write the failing test**

Add to `tests/unit/test_ssh.py`:

```python
class TestCliSftpShim:
    """Tests for the scp/ssh-backed SFTP shim used under CLI fallback."""

    def _activate_cli_fallback(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ):
        import subprocess

        import paramiko

        underlying = OSError(65, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if cmd[0] == "ssh" and cmd[-1] == "true":
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            if cmd[0] == "scp":
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            if cmd[-1].startswith("stat -c"):
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"644\n", stderr=b"")
            if cmd[-1].startswith("chmod"):
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            return subprocess.CompletedProcess(cmd, returncode=1, stdout=b"", stderr=b"unexpected command")

        monkeypatch.setattr(subprocess, "run", fake_run)
        return calls

    def test_put_uses_scp(self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
        from swim.core.ssh import SSHConnection

        calls = self._activate_cli_fallback(mock_ssh, monkeypatch)
        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            with conn.sftp() as sftp:
                sftp.put("/local/wheel.whl", "/tmp/wheel.whl")

        scp_calls = [c for c in calls if c[0] == "scp"]
        assert len(scp_calls) == 1
        assert scp_calls[0][-2] == "/local/wheel.whl"
        assert scp_calls[0][-1] == "admin@192.168.1.10:/tmp/wheel.whl"

    def test_chmod_and_stat_round_trip(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from swim.core.ssh import SSHConnection

        self._activate_cli_fallback(mock_ssh, monkeypatch)
        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            with conn.sftp() as sftp:
                sftp.chmod("/tmp/wheel.whl", 0o644)
                stat_result = sftp.stat("/tmp/wheel.whl")

        assert stat_result.st_mode & 0o777 == 0o644
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/unit/test_ssh.py::TestCliSftpShim -v`
Expected: FAIL — `sftp.put` raises `AttributeError` (the real paramiko `SFTPClient` mock has no meaningful `.put`, since `_use_cli` routing doesn't exist in `sftp()` yet) or the context manager yields the wrong object entirely.

- [ ] **Step 3: Implement the shim**

Add near the top of `swim/core/ssh.py`, after `CommandResult` (after line 54):

```python
class _SFTPStatResult:
    """Minimal stand-in for paramiko's `SFTPAttributes`.

    Only `st_mode` is populated — the only field `swim/commands/deploy.py`
    reads from a `.stat()` call.
    """

    def __init__(self, st_mode: int) -> None:
        self.st_mode = st_mode


class _CliSftpShim:
    """`scp`/`ssh`-backed stand-in for paramiko's `SFTPClient`.

    Implements only the subset of the SFTP interface `swim/commands/deploy.py`
    uses: `put`, `chmod`, `stat`.
    """

    def __init__(self, conn: SSHConnection) -> None:
        self._conn = conn

    def put(self, localpath: str, remotepath: str) -> None:
        """Upload a local file via `scp`.

        Args:
            localpath: Path to the local file.
            remotepath: Destination path on the remote host.

        Raises:
            SSHError: If the `scp` invocation fails.
        """
        cmd = self._conn._scp_cli_base() + [
            localpath,
            f"{self._conn.user}@{self._conn.host}:{remotepath}",
        ]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, timeout=self._conn.timeout + 30
            )
        except subprocess.TimeoutExpired:
            raise SSHError("scp upload timed out") from None
        if proc.returncode != 0:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            raise SSHError(f"scp failed: {stderr}")

    def chmod(self, path: str, mode: int) -> None:
        """Change remote file permissions via `chmod`.

        Args:
            path: Remote file path.
            mode: Permission bits, e.g. `0o644`.

        Raises:
            SSHError: If the remote `chmod` fails.
        """
        octal = format(mode, "o")
        result = self._conn._execute_via_cli(f"chmod {octal} {shlex.quote(path)}")
        if result.exit_code != 0:
            raise SSHError(f"chmod failed: {result.stderr.strip()}")

    def stat(self, path: str) -> _SFTPStatResult:
        """Stat a remote file via `stat -c %a`.

        Args:
            path: Remote file path.

        Returns:
            `_SFTPStatResult` with `st_mode` set to the permission bits.

        Raises:
            SSHError: If the remote `stat` fails.
        """
        result = self._conn._execute_via_cli(f"stat -c %a {shlex.quote(path)}")
        if result.exit_code != 0:
            raise SSHError(f"stat failed: {result.stderr.strip()}")
        return _SFTPStatResult(st_mode=int(result.stdout.strip(), 8))

    def close(self) -> None:
        """No-op — there is no persistent connection to close."""
        pass
```

Add `_scp_cli_base` to `SSHConnection`, next to `_ssh_cli_base`:

```python
    def _scp_cli_base(self) -> list[str]:
        """Build the base system `scp` command for this connection.

        Returns:
            Argument list, missing only source and destination paths.
        """
        cmd = [
            "scp",
            "-o", "BatchMode=yes",
            "-o", f"ConnectTimeout={self.timeout}",
            "-o", "StrictHostKeyChecking=accept-new",
            "-P", str(self.port),
        ]
        if self.key_path:
            cmd += ["-i", self.key_path]
        return cmd
```

Modify `sftp()` (currently `swim/core/ssh.py:165-181`):

```python
    @contextmanager
    def sftp(self) -> Generator[SFTPClient]:
        """Open an SFTP session as a context manager.

        Yields:
            Paramiko SFTPClient for file transfer operations, or a
            `_CliSftpShim` exposing the same subset of methods if the CLI
            fallback is active.

        Raises:
            SSHError: If not connected.
        """
        if self._use_cli:
            shim = _CliSftpShim(self)
            try:
                yield shim
            finally:
                shim.close()
            return

        if self._client is None:
            raise SSHError("Not connected")
        sftp_client = self._client.open_sftp()
        try:
            yield sftp_client
        finally:
            sftp_client.close()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/unit/test_ssh.py -v`
Expected: PASS for all tests in the file.

- [ ] **Step 5: Run the full unit suite for regressions**

Run: `pytest tests/unit/ -v --no-cov`
Expected: all PASS (use `--no-cov` here just to skip the coverage gate for a quick full-suite check; the real gate runs in step 6).

- [ ] **Step 6: Lint, full test run with coverage, and commit**

```bash
ruff check .
pytest
git add swim/core/ssh.py tests/unit/test_ssh.py
git commit -m "fix(ssh): add scp/ssh-backed SFTP shim for CLI fallback mode

Completes the CLI fallback for SSHConnection: swim deploy uploads a
wheel + install script via sftp().put()/.chmod() and checks
.stat().st_mode before running the installer. _CliSftpShim backs
that same interface with scp for uploads and ssh for chmod/stat, so
swim deploy now works end-to-end on Macs where paramiko is blocked."
```

---

### Task 4: Manual verification against the live homelab servers

**Files:** none (no code changes — this is a real-infrastructure smoke test, not automatable in CI).

- [ ] **Step 1: Verify `swim health --ssh` no longer needs the raw-`ssh` workaround**

Run: `swim health strix-halo --ssh` and `swim health abraxas --ssh`
Expected: Tier 2 (Agent) checks succeed with real CPU/memory/load data, instead of the `[Errno 65] No route to host` seen before this fix. If this still fails, capture the `/tmp/swims.log`-equivalent locally (there is no server-side log for the client, so capture the raised exception message) and re-open the investigation — the fallback may need to also handle `sftp`'s own connect path or a different errno on this network.

- [ ] **Step 2: Verify `swim deploy` works end-to-end without manual scp/ssh**

Run: `swim deploy strix-halo --no-start` (use `--no-start` to avoid disturbing the currently running inference daemon during a smoke test)
Expected: wheel builds, uploads via the new CLI fallback path, install script runs, verification succeeds — no manual `scp`/`ssh` commands needed as a workaround.

- [ ] **Step 3: Verify `/health` now reports load errors if a plugin is deliberately broken**

On a disposable/test plugin directory (not `strix-halo`'s production `inference` plugin), drop in a plugin whose `PLUGIN_META["version"]` doesn't match its `.toml` sidecar, `POST /reload`, then `GET /health` and confirm `"status": "unhealthy"` and a populated `"load_errors"` array appear — this is the exact failure mode that broke silently during the strix-halo deploy.

- [ ] **Step 4: Update CLAUDE.md's stale deployment notes**

`CLAUDE.md`'s "Live Homelab Servers" section currently says both servers are "running v0.2.0, plugins loaded" as of 2026-02-26 — this was already found to be wrong (abraxas had no `swims` installed at all). After Steps 1-2 confirm the fallback works, update that section with the current, verified state of both servers (versions, which plugins are actually loaded, and that `abraxas` has no `embedding` plugin source available to restore).

```bash
git add CLAUDE.md
git commit -m "docs: correct stale homelab server status notes"
```

---

## Self-Review Notes

- **Spec coverage:** Both bugs identified in the prior session are covered — silent `/health` failure (Task 1) and paramiko/macOS Local Network Privacy breaking `execute()` (Task 2) and `sftp()` (Task 3). The `get_interactive_channel()` gap is explicitly called out as deferred, not silently dropped.
- **Placeholder scan:** No TBD/TODO markers; every step has runnable code or an exact command.
- **Type consistency:** `_execute_via_cli` returns `CommandResult` (same dataclass `execute()` already returns) in both Task 2 and Task 3's shim methods that route through it (`chmod`, `stat`). `_use_cli`, `_ssh_cli_base()`, `_scp_cli_base()` are defined once (Tasks 2/3) and consumed consistently by name in every later step. `_SFTPStatResult.st_mode` matches the attribute name (`st_mode`) that `deploy.py`'s existing asserts already read.
