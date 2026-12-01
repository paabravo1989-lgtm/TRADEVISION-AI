import subprocess
from pathlib import Path

import pytest

from app.integrations.lean import LeanAdapter, LeanAdapterError


def test_lean_cli_not_available(tmp_path, monkeypatch):
    adapter = LeanAdapter(tmp_path)
    monkeypatch.setattr(adapter, "is_available", lambda: False)
    (tmp_path / "sample").mkdir()
    with pytest.raises(LeanAdapterError, match="not found"):
        adapter.backtest("sample")


def test_backtest_runs_only_cli_backtest_command(tmp_path, monkeypatch):
    (tmp_path / "sample").mkdir()
    adapter = LeanAdapter(tmp_path)
    monkeypatch.setattr(adapter, "is_available", lambda: True)
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured.update(kwargs)
        return subprocess.CompletedProcess(command, 0, "Backtest completed", "")

    monkeypatch.setattr("app.integrations.lean.subprocess.run", fake_run)
    result = adapter.backtest("sample")

    assert result.returncode == 0
    assert result.stdout == "Backtest completed"
    assert captured["command"] == ["lean", "backtest", "sample"]
    assert captured["shell"] is False
    assert captured["cwd"] == tmp_path.resolve()


def test_rejects_path_traversal(tmp_path):
    adapter = LeanAdapter(tmp_path)
    with pytest.raises(LeanAdapterError):
        adapter.backtest("../outside")


def test_requires_existing_project(tmp_path, monkeypatch):
    adapter = LeanAdapter(tmp_path)
    monkeypatch.setattr(adapter, "is_available", lambda: True)
    with pytest.raises(LeanAdapterError, match="does not exist"):
        adapter.backtest("missing")


def test_timeout_is_reported(tmp_path, monkeypatch):
    (tmp_path / "sample").mkdir()
    adapter = LeanAdapter(tmp_path, timeout_seconds=1)
    monkeypatch.setattr(adapter, "is_available", lambda: True)

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=1)

    monkeypatch.setattr("app.integrations.lean.subprocess.run", fake_run)
    with pytest.raises(LeanAdapterError, match="timeout"):
        adapter.backtest("sample")


def test_read_latest_result_imports_only_local_json(tmp_path):
    import json

    project = tmp_path / "Sample"
    result_dir = project / "backtests" / "2024-12-31"
    result_dir.mkdir(parents=True)
    (result_dir / "42.json").write_text(
        json.dumps({"Statistics": {"Total Trades": "0"}, "closedTrades": []}),
        encoding="utf-8",
    )
    adapter = LeanAdapter(tmp_path)
    result = adapter.read_latest_result("Sample", currency="USD")
    assert result.run_id == "42"
    assert result.strategy_id == "Sample"
    assert result.engine_id.value == "lean"
