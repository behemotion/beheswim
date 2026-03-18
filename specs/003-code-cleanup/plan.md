# 003 — Code Cleanup Plan

Audit-driven cleanup. No behavior changes — only internal consistency,
deduplication, and correctness fixes.

---

## 1. Deduplicate status constants in health.py

**Files:** `swim/commands/health.py`

`STATUS_COLORS` and `STATUS_ICONS` are defined at module level (lines 21–28)
and then re-defined as local dicts inside `_display_swims_health()` (lines 272–279).
The local copies are identical to the module-level ones.

**Fix:** Delete the local re-definitions; use the module-level constants directly.

---

## 2. Consolidate target resolution

**Files:** `swim/commands/health.py`, `swim/commands/execute.py`,
`swim/commands/deploy.py`, `swim/commands/update.py`, `swim/core/resolver.py`

Each command file re-implements "resolve target string → list of (project_name, Server)"
with slightly different behavior and different edge cases handled:

- `health.py:227–246` — handles ambiguous project/server names with fallback logic
- `execute.py:94–99` — simple `find_server()` call, no project expansion
- `deploy.py:231–244` — project expansion inline, no shared helper
- `update.py:26–74` — `_parse_target_string()` custom implementation returning
  3-tuples `(alias, address, swims_port)` — incompatible with the others

**Fix:** Add `resolve_targets(target: str, config: Config) -> list[tuple[str, Server]]`
to `swim/core/resolver.py`. Replace the four inline variants with calls to it.
The function should handle both single-server and project-expansion cases.

---

## 3. Standardize Click exit pattern

**Files:** `swim/commands/execute.py`, `swim/commands/deploy.py`,
`swim/commands/update.py`

Three commands raise `SystemExit(1)` directly. Three others (`connect.py`,
`add.py`, `remove.py`) use Click's `ctx.exit()`. The Click-idiomatic approach
is `raise click.exceptions.Exit(1)` or simply `sys.exit(1)` — but since we're
in Click commands already receiving `ctx`, using Click's own mechanism is cleaner.

Simplest consistent fix: replace `raise SystemExit(1)` with
`raise click.exceptions.Exit(code=1)`. This keeps error messages visible and
integrates with Click's error handling.

---

## 4. Fix ThreadPoolExecutor lifetime in PluginRegistry

**File:** `swim_server/plugins/registry.py`

`PluginRegistry.__post_init__` creates a `ThreadPoolExecutor` but never calls
`.shutdown()`. On daemon shutdown, threads may linger.

**Fix:** Add a `shutdown()` method that calls `self._executor.shutdown(wait=True)`
and call it from `SwimsHTTPServer.shutdown()` in `swim_server/api/server.py`.

---

## 5. Fix deploy.py temp file leak

**File:** `swim/commands/deploy.py`

`tempfile.NamedTemporaryFile(delete=False)` creates a local install script at
line 123. If any exception occurs between creation and cleanup (line 181), the
temp file is left on disk.

**Fix:** Wrap the work between creation and cleanup in `try/finally`:

```python
local_script = tempfile.mktemp(suffix=".sh")
try:
    Path(local_script).write_text(INSTALL_SCRIPT)
    # ... rest of deploy ...
finally:
    Path(local_script).unlink(missing_ok=True)
```

---

## 6. Remove redundant prompt wrapper in add.py

**File:** `swim/commands/add.py`

`prompt_password()` at line 65–73 is a wrapper that imports and calls
`ui_prompt_password` from `swim.ui`. It adds no logic. The wrapper was
likely created to avoid an import at the top level.

**Fix:** Remove `prompt_password()`, import `prompt_password as prompt_password`
from `swim.ui` at the top of `add.py`, use it directly.

---

## 7. Clarify remove_server() return semantics

**File:** `swim/commands/remove.py`

`remove_server()` returns `True` for three distinct outcomes:
- Server successfully removed
- User cancelled (line 61: `return True  # Not an error, user cancelled`)
- Multiple servers found and user selected one

This makes call-site code (`succeeded += 1` in remove_cmd) count
user-cancellations as successes.

**Fix:** Return `False` on user cancellation, `True` only on actual removal.
The "not an error" comment is misleading — caller should distinguish cancel from success.

---

## 8. Fix unused variable in execute.py

**File:** `swim/commands/execute.py:101`

```python
project, server = result  # project is never used after this line
```

Pyright flags this. `project` is only needed if we want to print
"project/server" in an error message.

**Fix:** Either use `project` in the error output, or unpack with `_, server = result`.

---

## 9. Centralize swims client error handling

**Files:** `swim/commands/execute.py:126–128`,
`swim/commands/health.py:399–400`, `swim/commands/update.py:98–100`

All three catch `SwimsClientError` and convert it to a display call, but with
different wording and logging behavior. Some warn, some error, some silently pass.

**Fix:** Add `handle_swims_error(e: SwimsClientError, context: str) -> None`
to `swim/ui.py` (or keep in `swims_client.py`). Call it from all three sites
with appropriate context strings. Consistent: always logs at warning level,
always shows the server it was talking to.

---

## 10. Remove inline timeout magic number in execute.py

**File:** `swim/commands/execute.py:122`

`timeout=150.0` is hardcoded inline. Should reference the constant that already
exists in `swim/core/config.py` (or add one there if missing):

```python
EXEC_COMMAND_TIMEOUT = 150.0  # covers inference:switch up to 120s + margin
```

---

## Scope and ordering

These are independent fixes — any can be done in isolation. Suggested order:

| # | Item | Risk | Effort |
|---|------|------|--------|
| 1 | Deduplicate STATUS_COLORS | None | Tiny |
| 8 | Fix unused variable | None | Tiny |
| 5 | Fix temp file leak | Low | Small |
| 6 | Remove prompt wrapper | Low | Small |
| 10 | Centralize timeout constant | None | Small |
| 7 | Fix remove_server return | Low | Small |
| 3 | Standardize exit pattern | Low | Medium |
| 9 | Centralize swims error handling | Low | Medium |
| 4 | Fix ThreadPoolExecutor shutdown | Low | Medium |
| 2 | Consolidate target resolution | Medium | Large |

Item 2 (target resolution) is the most impactful and most risky — touches
4 commands and their tests. Do it last, with tests running green before and after.
