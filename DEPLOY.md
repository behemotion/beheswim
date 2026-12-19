# DEPLOY — beheswim

> Runbook: what an operator runs today. Topology in `CONNECTIONS.md`.
> beheswim is **not** a dev-3 cluster service (a deliberate divergence from CONVENTIONS §7):
> the `swims` agent has to run on the hardware it exposes, so a deploy puts it on fleet
> hosts over SSH. Dated verification logs go in `docs/history/`, not here.

## Shape

| | |
|---|---|
| Host | each fleet host (see `CONNECTIONS.md` § The fleet) |
| Delivery | `swim deploy <host or project>`: builds the wheel, uploads it over SFTP, installs |
| Runtime | `~/.local/swims/.venv` (Python 3.13, uv), `swims` symlinked into `~/.local/bin` and, with passwordless sudo, `/usr/local/bin` |
| Port | 8018 per host unless the operator config overrides it |
| Plugins | `~/.config/swim/plugins/` on the host, pushed with `swim plugin install` |

## Prerequisites

- The host is in the operator config (`swim add <alias>`) and its password is in the keyring.
- The host can reach `astral.sh` (uv is installed on first deploy) and has Python 3.13
  available to uv.
- **Set a token before exposing the agent**: `token` under `[settings.swims]` in the host's
  `~/.config/swim/config.toml`. Without it the API is unauthenticated on `0.0.0.0`
  (divergence #1).

## Deploy

```
swim deploy <alias>                 # one host (builds the wheel)
swim deploy homelab                 # every host in a project
swim deploy --no-start <alias>      # install only
swim deploy --no-build --wheel dist/beheswim-<version>-py3-none-any.whl <alias>
```

Steps it runs: `uv build` → upload wheel + install script in one SFTP session → install uv if
missing → recreate `~/.local/swims/.venv` → `uv pip install <wheel>[server]` → symlinks →
start the daemon and poll up to 10 s.

Plugins:

```
swim plugin install swim_server/plugins/examples/inference_plugin.py <alias>   # uploads + reloads
swim plugin reload <alias>
swim update <alias>                 # cache the host's command schemas locally
```

## Verify

```
swim health <alias> --ssh           # Tier 1 + 2 (Tier 2 misreads a stopped daemon, see CONNECTIONS.md)
curl -fsS http://<address>:8018/health?verbose=true     # the daemon itself
swim plugin status <alias>
```

`curl` is the check that proves the daemon is up.

## Rollback

`swim deploy --no-build --wheel <previous wheel> <alias>`; the venv is recreated on every
install, so nothing of the newer version survives.

## Manual install (debugging)

`scripts/install-swims.sh <wheel>` on the host, or place the wheel at
`/tmp/beheswim-latest.whl` first. See `docs/deployment-troubleshooting.md`.

## Configuration & secrets

| Setting | Purpose | Where the value lives |
|---|---|---|
| `[settings.swims] token` | bearer token for the host agent | host `~/.config/swim/config.toml` (never committed) |
| SSH password | operator access to the host | operator keyring |
| `[settings.swims] port` | agent port (default 8018); a server's `swims_port` overrides it on the operator side | host and operator config |
| `SWIM_CONFIG`, `SWIM_THEME` | operator config path, CLI theme | operator environment |
