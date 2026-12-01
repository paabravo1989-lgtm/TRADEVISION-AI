"""Safe, isolated wrapper for invoking LEAN CLI backtests.

This adapter does not install LEAN, create brokerage connections, or place orders.
It invokes only the local LEAN CLI's backtest command with shell=False.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LeanExecution:
    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


class LeanAdapterError(RuntimeError):
    """Raised when LEAN cannot be safely invoked."""


class LeanAdapter:
    def __init__(
        self,
        workspace_root: str | Path,
        executable: str = "lean",
        timeout_seconds: int = 1800,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.workspace_root = Path(workspace_root).expanduser().resolve()
        self.executable = executable
        self.timeout_seconds = timeout_seconds

    def is_available(self) -> bool:
        return shutil.which(self.executable) is not None

    def backtest(self, project_name: str) -> LeanExecution:
        """Run one local LEAN backtest project; never invokes live trading."""
        if not project_name or project_name in {".", ".."}:
            raise LeanAdapterError("A valid project name is required")
        if Path(project_name).name != project_name or "/" in project_name or "\\" in project_name:
            raise LeanAdapterError("project_name must be a single directory name")

        project_path = (self.workspace_root / project_name).resolve()
        if project_path.parent != self.workspace_root:
            raise LeanAdapterError("Project path must remain inside the LEAN workspace")
        if not project_path.is_dir():
            raise LeanAdapterError(f"LEAN project does not exist: {project_path}")
        if not self.is_available():
            raise LeanAdapterError(
                f"LEAN CLI '{self.executable}' was not found. Install/configure LEAN CLI separately."
            )

        command = (self.executable, "backtest", project_name)
        try:
            completed = subprocess.run(
                list(command),
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
                shell=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise LeanAdapterError(
                f"LEAN backtest exceeded timeout ({self.timeout_seconds}s)"
            ) from exc
        except OSError as exc:
            raise LeanAdapterError(f"Could not start LEAN CLI: {exc}") from exc

        return LeanExecution(
            command=command,
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    def read_latest_result(
        self,
        project_name: str,
        *,
        currency: str = "USD",
        engine_version: str = "unknown",
        strategy_version: str = "unknown",
        dataset_id: str = "local-lean-data",
        source_commit: str | None = None,
    ):
        """Read and normalize the newest local result JSON; does not alter LEAN files."""
        if not project_name or Path(project_name).name != project_name or project_name in {".", ".."}:
            raise LeanAdapterError("project_name must be a single directory name")
        project_path = (self.workspace_root / project_name).resolve()
        if project_path.parent != self.workspace_root or not project_path.is_dir():
            raise LeanAdapterError("LEAN project must exist directly inside the configured workspace")
        from app.integrations.lean_results import find_latest_lean_result, parse_lean_result

        try:
            result_path = find_latest_lean_result(project_path)
            return parse_lean_result(
                result_path,
                strategy_id=project_name,
                currency=currency,
                engine_version=engine_version,
                strategy_version=strategy_version,
                dataset_id=dataset_id,
                source_commit=source_commit,
            )
        except ValueError as exc:
            raise LeanAdapterError(f"Could not import LEAN backtest result: {exc}") from exc
