"""Process Health Check base class for plugins.

Provides a reusable base class for plugins that check running processes.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Any

from swim_server.plugins.base import HealthCheckResult, HealthStatus


@dataclass
class ProcessHealthCheck:
    """Base class for process health check plugins.

    Subclass this to create a plugin that checks if a process is running.

    Example:
        class NginxPlugin(ProcessHealthCheck):
            process_name = "nginx"
            name = "nginx"
            version = "1.0.0"
            description = "Checks if nginx is running"
    """

    # Override these in subclass or set in __post_init__
    process_name: str = ""
    name: str = "process_check"
    version: str = "1.0.0"
    description: str = "Process health check"

    # Configuration
    min_instances: int = 1
    check_command: str | None = None
    expected_exit_code: int = 0

    def health_check(self) -> HealthCheckResult:
        """Perform process health check.

        Returns:
            HealthCheckResult with status and optional metrics.
        """
        if not self.process_name and not self.check_command:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message="No process name or check command configured",
            )

        # Use custom check command if provided
        if self.check_command:
            return self._run_check_command()

        # Use pgrep to find process
        return self._check_with_pgrep()

    def _run_check_command(self) -> HealthCheckResult:
        """Run a custom check command.

        Returns:
            HealthCheckResult based on command exit code.
        """
        try:
            result = subprocess.run(
                self.check_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=10.0,
            )

            if result.returncode == self.expected_exit_code:
                return HealthCheckResult(
                    status=HealthStatus.HEALTHY,
                    message="Check command succeeded",
                    metrics={
                        "exit_code": result.returncode,
                        "stdout_lines": len(result.stdout.splitlines()),
                    },
                )
            else:
                return HealthCheckResult(
                    status=HealthStatus.UNHEALTHY,
                    message=f"Check command exited with code {result.returncode}",
                    metrics={"exit_code": result.returncode},
                )

        except subprocess.TimeoutExpired:
            return HealthCheckResult(
                status=HealthStatus.TIMEOUT,
                message="Check command timed out",
            )
        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"Check command error: {e}",
            )

    def _check_with_pgrep(self) -> HealthCheckResult:
        """Check process using pgrep.

        Returns:
            HealthCheckResult with process count.
        """
        try:
            result = subprocess.run(
                ["pgrep", "-f", self.process_name],
                capture_output=True,
                text=True,
                timeout=5.0,
            )

            if result.returncode == 0:
                # Count processes
                pids = [p for p in result.stdout.strip().split("\n") if p]
                process_count = len(pids)

                if process_count >= self.min_instances:
                    return HealthCheckResult(
                        status=HealthStatus.HEALTHY,
                        message=f"Process '{self.process_name}' is running ({process_count} instance(s))",
                        metrics={"process_count": process_count, "pids": pids[:5]},
                    )
                else:
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message=f"Process '{self.process_name}' has only {process_count} instance(s), expected {self.min_instances}",
                        metrics={"process_count": process_count},
                    )
            else:
                return HealthCheckResult(
                    status=HealthStatus.UNHEALTHY,
                    message=f"Process '{self.process_name}' is not running",
                    metrics={"process_count": 0},
                )

        except subprocess.TimeoutExpired:
            return HealthCheckResult(
                status=HealthStatus.TIMEOUT,
                message="Process check timed out",
            )
        except FileNotFoundError:
            # pgrep not available, try ps
            return self._check_with_ps()
        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"Process check error: {e}",
            )

    def _check_with_ps(self) -> HealthCheckResult:
        """Fallback: check process using ps.

        Returns:
            HealthCheckResult with process count.
        """
        try:
            result = subprocess.run(
                ["ps", "aux"],
                capture_output=True,
                text=True,
                timeout=5.0,
            )

            if result.returncode == 0:
                # Count matching lines
                lines = [
                    line for line in result.stdout.splitlines()
                    if self.process_name in line and "grep" not in line
                ]
                process_count = len(lines)

                if process_count >= self.min_instances:
                    return HealthCheckResult(
                        status=HealthStatus.HEALTHY,
                        message=f"Process '{self.process_name}' is running ({process_count} instance(s))",
                        metrics={"process_count": process_count},
                    )
                else:
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message=f"Process '{self.process_name}' not found or has only {process_count} instance(s)",
                        metrics={"process_count": process_count},
                    )
            else:
                return HealthCheckResult(
                    status=HealthStatus.ERROR,
                    message="Failed to list processes",
                )

        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"Process check error: {e}",
            )

    def get_plugin_meta(self) -> dict[str, Any]:
        """Get plugin metadata.

        Returns:
            Dictionary with plugin metadata.
        """
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
        }
