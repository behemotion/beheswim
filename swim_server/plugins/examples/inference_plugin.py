"""Inference Plugin - swims plugin for inference server management.

Self-contained: reads llama-model.conf directly, no dependency on the bash swim
script. All service management is done via systemctl directly.

Commands:
    inference:status       - Current model, service states, GPU memory
    inference:list_models  - All models with descriptions from llama-model.conf
    inference:switch       - Switch model (updates conf + sudo systemctl restart)
    inference:sleep        - Stop all inference services, free VRAM
    inference:start        - Start all boot inference services
    inference:gpu_memory   - AMD GPU GTT memory usage via sysfs

Health check: llama.cpp /health + GPU metrics + current model name + description.

Deploy to: ~/.config/swim/plugins/inference.py on the inference server.
Reload: kill -HUP $(cat /tmp/swims.pid)
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "inference",
    "version": "2.3.0",
    "description": "Inference server management — reads llama-model.conf directly",
    "author": "swim",
}

# ─── Plugin config schema ──────────────────────────────────────────────────────

CONFIG_SCHEMA = {
    "llama_port": {
        "type": int,
        "default": 3340,
        "description": "llama.cpp HTTP port",
    },
    "model_conf": {
        "type": str,
        "default": "~/llama/config/llama-model.conf",
        "description": "Path to llama model config file",
    },
}

# ─── Module-level state (set by configure() / set_logger()) ───────────────────

_log: logging.Logger | None = None

# ─── Configuration ────────────────────────────────────────────────────────────

_llama_port: int = 3340  # set by configure()
LLAMA_URL: str = "http://localhost:3340"
OLLAMA_URL = "http://localhost:3330"
F5_TTS_OPENAI_URL = "http://localhost:3371"
CHATTERBOX_URL = "http://localhost:3380"

MODEL_CONF_PATH: Path = Path("~/llama/config/llama-model.conf").expanduser()

# AMD GPU GTT memory sysfs
GTT_USED_PATH = "/sys/class/drm/card0/device/mem_info_gtt_used"
GTT_TOTAL_PATH = "/sys/class/drm/card0/device/mem_info_gtt_total"

# System-level services (require sudo systemctl)
SYSTEM_SERVICES = {
    "llama": "llama-server",
    "ollama": "ollama",
    "f5_tts": "f5-tts",
    "f5_tts_openai": "f5-tts-openai",
    "chatterbox": "chatterbox",
}


def configure(config: dict) -> None:
    """Apply plugin configuration supplied by the swims registry."""
    global LLAMA_URL, MODEL_CONF_PATH, _llama_port
    port = config["llama_port"]
    _llama_port = port
    LLAMA_URL = f"http://localhost:{port}"
    MODEL_CONF_PATH = Path(config["model_conf"]).expanduser()
    _log and _log.info("inference plugin configured: port=%s model_conf=%s", port, MODEL_CONF_PATH)


def set_logger(logger: logging.Logger) -> None:
    """Receive a logger from the swims registry."""
    global _log
    _log = logger


# ─── Internal helpers ──────────────────────────────────────────────────────────


def _http_get(url: str, timeout: float = 3.0) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read())
    except Exception:
        return None


def _read_sysfs_int(path: str) -> int | None:
    try:
        return int(Path(path).read_text().strip())
    except Exception:
        return None


def _systemctl(args: list[str], user: bool = False, timeout: int = 15) -> bool:
    """Run a systemctl command. Returns True on exit code 0."""
    cmd = ["systemctl"]
    if user:
        cmd.append("--user")
    cmd.extend(args)
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout).returncode == 0
    except Exception:
        return False


def _systemctl_active(service: str, user: bool = False) -> bool:
    return _systemctl(["is-active", "--quiet", service], user=user, timeout=3)


def _service_state(service: str) -> str:
    """Return systemd ActiveState: active | activating | deactivating | inactive | failed."""
    try:
        result = subprocess.run(
            ["systemctl", "show", service, "--property=ActiveState"],
            capture_output=True, text=True, timeout=3,
        )
        return result.stdout.strip().removeprefix("ActiveState=")
    except Exception:
        return "unknown"


def _tcp_reachable(port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection(("localhost", port), timeout=timeout):
            return True
    except Exception:
        return False


def _read_conf() -> str:
    return MODEL_CONF_PATH.read_text()


def _get_current_model() -> str | None:
    try:
        m = re.search(r"^DEFAULT_MODEL=(\S+)", _read_conf(), re.MULTILINE)
        return m.group(1) if m else None
    except Exception:
        return None


def _get_available_models() -> list[str]:
    try:
        return re.findall(r"^MODEL_(\w+)_REPO=", _read_conf(), re.MULTILINE)
    except Exception:
        return []


def _get_model_desc(model_name: str) -> str:
    try:
        m = re.search(
            rf'^MODEL_{model_name}_DESC="?([^"\n]+)"?',
            _read_conf(),
            re.MULTILINE,
        )
        return m.group(1).strip() if m else model_name
    except Exception:
        return model_name


def _set_default_model(model_name: str) -> None:
    """Atomically update DEFAULT_MODEL in llama-model.conf."""
    text = _read_conf()
    new_text = re.sub(
        r"^DEFAULT_MODEL=\S+",
        f"DEFAULT_MODEL={model_name}",
        text,
        flags=re.MULTILINE,
    )
    tmp = MODEL_CONF_PATH.with_suffix(".tmp")
    tmp.write_text(new_text)
    tmp.rename(MODEL_CONF_PATH)


def _gpu_metrics() -> dict:
    used = _read_sysfs_int(GTT_USED_PATH)
    total = _read_sysfs_int(GTT_TOTAL_PATH)
    if used is None or total is None:
        return {}
    return {
        "gpu_used_gb": round(used / 1024**3, 2),
        "gpu_total_gb": round(total / 1024**3, 2),
        "gpu_pct": round(used / total * 100, 1),
    }


def _service_states() -> dict[str, str]:
    """Get state of all inference services."""
    states: dict[str, str] = {}
    for name, unit in SYSTEM_SERVICES.items():
        states[name] = "up" if _systemctl_active(unit) else "down"
    # Whisper: user service, fall back to TCP if systemctl --user unavailable
    if _systemctl_active("whisper-server", user=True):
        states["whisper"] = "up"
    else:
        states["whisper"] = "up" if _tcp_reachable(3360) else "down"
    return states


# ─── Health check ──────────────────────────────────────────────────────────────


def health_check() -> HealthCheckResult:
    """Check llama.cpp /health, GPU memory, and current model."""
    data = _http_get(f"{LLAMA_URL}/health")
    current_model = _get_current_model()
    metrics: dict = _gpu_metrics()
    if current_model:
        metrics["current_model"] = current_model

    if data is None:
        return HealthCheckResult(
            status=HealthStatus.UNHEALTHY,
            message="llama.cpp not responding on :3340",
            metrics=metrics,
        )

    llama_status = data.get("status", "unknown")
    if llama_status == "ok":
        desc = _get_model_desc(current_model) if current_model else "unknown"
        return HealthCheckResult(
            status=HealthStatus.HEALTHY,
            message=f"llama.cpp healthy | {current_model or 'unknown'} — {desc}",
            metrics=metrics,
        )

    return HealthCheckResult(
        status=HealthStatus.DEGRADED,
        message=f"llama.cpp status={llama_status}",
        metrics=metrics,
    )


# ─── Commands ─────────────────────────────────────────────────────────────────


def status_command() -> CommandResult:
    """Show current model, all service states, and GPU memory."""
    current_model = _get_current_model()
    desc = _get_model_desc(current_model) if current_model else ""
    states = _service_states()
    gpu = _gpu_metrics()

    up_count = sum(1 for s in states.values() if s == "up")
    message = f"{current_model or 'unknown'} | {up_count}/{len(states)} services up"
    if gpu.get("gpu_used_gb"):
        message += f" | GPU {gpu['gpu_used_gb']}GB/{gpu['gpu_total_gb']}GB ({gpu['gpu_pct']}%)"

    return CommandResult(
        success=True,
        message=message,
        data={
            "current_model": current_model,
            "model_desc": desc,
            "services": states,
            "gpu": gpu,
        },
    )


def list_models_command() -> CommandResult:
    """List all available models with descriptions from llama-model.conf."""
    models = _get_available_models()
    current = _get_current_model()

    model_list = [
        {"name": m, "desc": _get_model_desc(m), "active": m == current}
        for m in models
    ]

    return CommandResult(
        success=True,
        message=f"{len(models)} models available, active: {current or 'unknown'}",
        data={"models": model_list, "current": current},
    )


def switch_model_command(model: str, _cancel: threading.Event | None = None) -> CommandResult:
    """Switch the active inference model.

    Writes DEFAULT_MODEL to llama-model.conf atomically, restarts llama-server
    via sudo systemctl, then polls /health up to 90s for readiness.

    Args:
        model:   Model name from llama-model.conf (e.g. qwen3_next_coder).
        _cancel: Optional threading.Event; when set the polling loop aborts early
                 and returns exit_code=130 (analogous to SIGINT).
    """
    available = _get_available_models()
    if model not in available:
        return CommandResult(
            success=False,
            message=f"Unknown model '{model}'. Available: {', '.join(available)}",
            exit_code=1,
        )

    current = _get_current_model()
    if model == current and _http_get(f"{LLAMA_URL}/health", timeout=2):
        return CommandResult(
            success=True,
            message=f"'{model}' is already active and healthy",
            data={"current": model},
        )

    try:
        _set_default_model(model)
    except Exception as e:
        return CommandResult(
            success=False,
            message=f"Failed to update {MODEL_CONF_PATH}: {e}",
            exit_code=1,
        )

    restart = subprocess.run(
        ["sudo", "systemctl", "restart", "llama-server"],
        capture_output=True, text=True, timeout=30,
    )
    if restart.returncode != 0:
        if current:
            with contextlib.suppress(Exception):
                _set_default_model(current)
        return CommandResult(
            success=False,
            message=f"systemctl restart failed: {(restart.stderr or restart.stdout).strip()[:200]}",
            exit_code=restart.returncode,
        )

    # Poll until the service is healthy, dead, or cancelled.
    # We distinguish three conditions from a None health response:
    #   • TCP reachable → service is up but returning non-200 (loading) → keep waiting
    #   • TCP unreachable + state "activating"/"deactivating" → still starting → keep waiting
    #   • TCP unreachable + state "failed"/"inactive" for 3 consecutive checks → service died
    # This approach never times out on a slow-loading model; it only fails on genuine death.
    start = time.perf_counter()
    consecutive_dead = 0
    _POLL_INTERVAL = 3   # seconds between health checks
    _DEAD_THRESHOLD = 3  # consecutive "port down + not transitioning" before declaring failure

    while True:
        if _cancel and _cancel.is_set():
            _log and _log.warning(
                "switch cancelled during polling — restoring previous model '%s'", current
            )
            if current:
                with contextlib.suppress(Exception):
                    _set_default_model(current)
            return CommandResult(
                success=False,
                message="Model switch cancelled",
                exit_code=130,
            )

        time.sleep(_POLL_INTERVAL)
        data = _http_get(f"{LLAMA_URL}/health", timeout=2)

        if data and data.get("status") == "ok":
            elapsed = round(time.perf_counter() - start, 1)
            desc = _get_model_desc(model)
            return CommandResult(
                success=True,
                message=f"Switched '{current}' → '{model}' in {elapsed}s | {desc}",
                data={"previous": current, "current": model, "elapsed_s": elapsed},
            )

        # No healthy response — check whether service is loading or dead.
        if _tcp_reachable(_llama_port):
            # Port is bound → service is up, returning non-200 (still loading model).
            consecutive_dead = 0
        else:
            state = _service_state("llama-server")
            if state in ("activating", "deactivating", "reloading"):
                # Transitioning — port not yet bound, but service is alive.
                consecutive_dead = 0
            else:
                # inactive or failed — service not running.
                consecutive_dead += 1
                elapsed = round(time.perf_counter() - start, 1)
                _log and _log.warning(
                    "llama-server state=%s (%ds elapsed, %d/%d)",
                    state, elapsed, consecutive_dead, _DEAD_THRESHOLD,
                )
                if consecutive_dead >= _DEAD_THRESHOLD or state == "failed":
                    if current:
                        with contextlib.suppress(Exception):
                            _set_default_model(current)
                    return CommandResult(
                        success=False,
                        message=f"llama-server {state} after {elapsed}s — model switch failed",
                        exit_code=1,
                        data={"current_in_conf": model, "previous": current, "elapsed_s": elapsed},
                    )


def sleep_command() -> CommandResult:
    """Stop all inference services to free VRAM."""
    stopped, failed = [], []

    # Stop in reverse startup order; ignore already-stopped services
    for unit in ["chatterbox", "f5-tts-openai", "f5-tts", "ollama", "llama-server"]:
        if _systemctl_active(unit):
            if _systemctl(["stop", unit], timeout=15):
                stopped.append(unit)
            else:
                failed.append(unit)

    # Whisper is a user service — no sudo needed
    if _systemctl_active("whisper-server", user=True):
        if _systemctl(["stop", "whisper-server"], user=True, timeout=10):
            stopped.append("whisper-server")
        else:
            failed.append("whisper-server")

    gpu = _gpu_metrics()
    message = f"Stopped: {', '.join(stopped) or 'none (already idle)'}"
    if failed:
        message += f" | Failed: {', '.join(failed)}"
    if gpu.get("gpu_used_gb") is not None:
        message += f" | GPU now: {gpu['gpu_used_gb']}GB/{gpu['gpu_total_gb']}GB"

    return CommandResult(
        success=not failed,
        message=message,
        data={"stopped": stopped, "failed": failed, "gpu": gpu},
    )


def start_command() -> CommandResult:
    """Start all boot inference services."""
    started, failed = [], []

    # Start in dependency order
    for unit in ["ollama", "f5-tts", "f5-tts-openai"]:
        if _systemctl(["start", unit], timeout=15):
            started.append(unit)
        else:
            failed.append(unit)

    # Whisper: user service
    if _systemctl(["start", "whisper-server"], user=True, timeout=10):
        started.append("whisper-server")
    else:
        failed.append("whisper-server")

    # llama-server last — then poll for readiness
    if _systemctl(["start", "llama-server"], timeout=15):
        started.append("llama-server")
        for _ in range(30):
            time.sleep(1)
            if _http_get(f"{LLAMA_URL}/health", timeout=2):
                break
    else:
        failed.append("llama-server")

    current = _get_current_model()
    message = f"Started: {', '.join(started) or 'none'}"
    if failed:
        message += f" | Failed: {', '.join(failed)}"
    if current:
        message += f" | model: {current}"

    return CommandResult(
        success=not failed,
        message=message,
        data={"started": started, "failed": failed, "current_model": current},
    )


def gpu_memory_command() -> CommandResult:
    """Read AMD GPU GTT memory usage from sysfs."""
    used = _read_sysfs_int(GTT_USED_PATH)
    total = _read_sysfs_int(GTT_TOTAL_PATH)

    if used is None or total is None:
        return CommandResult(
            success=False,
            message=f"Cannot read sysfs at {GTT_USED_PATH}",
            exit_code=1,
        )

    used_gb = used / 1024**3
    total_gb = total / 1024**3
    pct = used / total * 100

    return CommandResult(
        success=True,
        message=f"GPU: {used_gb:.1f}GB / {total_gb:.1f}GB ({pct:.0f}% used)",
        data={
            "used_bytes": used,
            "total_bytes": total,
            "used_gb": round(used_gb, 2),
            "total_gb": round(total_gb, 2),
            "pct": round(pct, 1),
        },
    )


# ─── Command registry ──────────────────────────────────────────────────────────

COMMANDS = {
    "status": {
        "description": "Current model, all service states, GPU memory",
        "arguments": [],
        "execute": status_command,
        "timeout_override": 15,
    },
    "list_models": {
        "description": "All available models with descriptions from llama-model.conf",
        "arguments": [],
        "execute": list_models_command,
    },
    "switch": {
        "description": "Switch active model: writes conf + sudo systemctl restart llama-server",
        "arguments": [
            {
                "name": "model",
                "type": "string",
                "required": True,
                "description": "Model name from llama-model.conf (e.g. qwen3_next_coder)",
            },
        ],
        "execute": switch_model_command,
        "timeout_override": 600,  # hard backstop; loop exits on service liveness, not wall clock
    },
    "sleep": {
        "description": "Stop all inference services and free VRAM",
        "arguments": [],
        "execute": sleep_command,
        "timeout_override": 30,
    },
    "start": {
        "description": "Start all boot inference services",
        "arguments": [],
        "execute": start_command,
        "timeout_override": 60,
    },
    "gpu_memory": {
        "description": "AMD GPU GTT memory usage via sysfs",
        "arguments": [],
        "execute": gpu_memory_command,
    },
}
