"""Read-only parser for local QuantConnect LEAN backtest result JSON files.

LEAN documents local results as <project>/backtests/<timestamp>/<algorithmId>.json,
with Statistics/RuntimeStatistics and closedTrades in the result payload.
The parser is deliberately tolerant of optional fields and never edits source files.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.integrations.contracts import EngineId, EngineRunResult, NormalizedTrade


class LeanResultError(ValueError):
    """Raised when a LEAN result file cannot be safely normalized."""


def _pick(mapping: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def _number(value: Any, *, field: str) -> float:
    if isinstance(value, bool):
        raise LeanResultError(f"Invalid numeric value for {field}")
    if isinstance(value, (int, float)):
        result = float(value)
    elif isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("$", "").replace("€", "").replace("£", "")
        if cleaned.startswith("(") and cleaned.endswith(")"):
            cleaned = "-" + cleaned[1:-1]
        if cleaned.endswith("%"):
            cleaned = cleaned[:-1].strip()
        try:
            result = float(cleaned)
        except ValueError as exc:
            raise LeanResultError(f"Cannot parse numeric value for {field}: {value!r}") from exc
    else:
        raise LeanResultError(f"Missing or invalid numeric value for {field}")
    if not math.isfinite(result):
        raise LeanResultError(f"Non-finite numeric value for {field}")
    return result


def _datetime(value: Any, *, field: str) -> datetime:
    if isinstance(value, (int, float)):
        # LEAN JSON timestamps may be Unix seconds or milliseconds.
        seconds = float(value) / 1000 if value > 10_000_000_000 else float(value)
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise LeanResultError(f"Cannot parse timestamp for {field}: {value!r}") from exc
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    raise LeanResultError(f"Missing or invalid timestamp for {field}")


def _symbol(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(_pick(value, "value", "Value", "id", "ID", "ticker", "Ticker", default=""))
    return str(value or "")


def _normalize_trade(raw: dict[str, Any], currency: str) -> NormalizedTrade:
    symbol = _symbol(_pick(raw, "symbol", "Symbol", "symbols", "Symbols"))
    if not symbol:
        raise LeanResultError("A closed trade is missing its symbol")

    direction = str(_pick(raw, "direction", "Direction", "type", "Type", default="")).lower()
    side = "LONG" if direction in {"buy", "long", "0"} else "SHORT" if direction in {"sell", "short", "1"} else ""
    if not side:
        quantity_value = _number(_pick(raw, "quantity", "Quantity"), field="trade.quantity")
        side = "LONG" if quantity_value > 0 else "SHORT"

    quantity = abs(_number(_pick(raw, "quantity", "Quantity"), field="trade.quantity"))
    entry_time = _datetime(_pick(raw, "entryTime", "EntryTime", "entry_time"), field="trade.entryTime")
    exit_time = _datetime(_pick(raw, "exitTime", "ExitTime", "exit_time"), field="trade.exitTime")
    entry_price = _number(_pick(raw, "entryPrice", "EntryPrice", "entry_price"), field="trade.entryPrice")
    exit_price = _number(_pick(raw, "exitPrice", "ExitPrice", "exit_price"), field="trade.exitPrice")
    pnl_raw = _pick(raw, "profitLoss", "ProfitLoss", "pnl", "P&L", "Pnl")
    fees_raw = _pick(raw, "totalFees", "TotalFees", "fees", "Fees", default=0)
    pnl = _number(pnl_raw, field="trade.profitLoss") if pnl_raw is not None else None
    fees = abs(_number(fees_raw, field="trade.fees"))
    return NormalizedTrade(
        symbol=symbol,
        side=side,
        quantity=quantity,
        entry_time=entry_time,
        entry_price=entry_price,
        exit_time=exit_time,
        exit_price=exit_price,
        gross_pnl=pnl,
        fees=fees,
        currency=currency.upper(),
    )


def parse_lean_result(
    result_path: str | Path,
    *,
    run_id: str | None = None,
    strategy_id: str | None = None,
    currency: str = "USD",
    engine_version: str = "unknown",
    strategy_version: str = "unknown",
    dataset_id: str = "local-lean-data",
    source_commit: str | None = None,
) -> EngineRunResult:
    """Parse one local LEAN <backtestId>.json result into TRADEVISION's common contract."""
    path = Path(result_path).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".json":
        raise LeanResultError(f"LEAN result must be an existing .json file: {path}")
    if len(currency) != 3 or not currency.isalpha():
        raise LeanResultError("currency must be a three-letter ISO currency code")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LeanResultError(f"Could not read LEAN result JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise LeanResultError("LEAN result JSON root must be an object")

    statistics = _pick(payload, "Statistics", "statistics", default={})
    runtime = _pick(payload, "RuntimeStatistics", "runtimeStatistics", default={})
    if not isinstance(statistics, dict) or not isinstance(runtime, dict):
        raise LeanResultError("LEAN Statistics and RuntimeStatistics must be JSON objects")

    metrics: dict[str, float] = {}
    for source_name, target_name in (
        ("Total Trades", "total_trades"),
        ("Win Rate", "win_rate_pct"),
        ("Loss Rate", "loss_rate_pct"),
        ("Profit-Loss Ratio", "profit_loss_ratio"),
        ("Sharpe Ratio", "sharpe_ratio"),
        ("Drawdown", "drawdown_pct"),
        ("Net Profit", "net_profit"),
        ("Total Fees", "total_fees"),
        ("Compounding Annual Return", "cagr_pct"),
        ("Return", "return_pct"),
    ):
        value = _pick(statistics, source_name, source_name.lower())
        if value is not None:
            metrics[target_name] = _number(value, field=f"Statistics.{source_name}")
    for source_name, target_name in (
        ("Equity", "ending_equity"),
        ("Fees", "runtime_fees"),
        ("Net Profit", "runtime_net_profit"),
        ("Return", "runtime_return_pct"),
    ):
        value = _pick(runtime, source_name, source_name.lower())
        if value is not None:
            metrics[target_name] = _number(value, field=f"RuntimeStatistics.{source_name}")

    raw_trades = _pick(payload, "closedTrades", "ClosedTrades", "closed_trades", default=[])
    if raw_trades is None:
        raw_trades = []
    if not isinstance(raw_trades, list):
        raise LeanResultError("LEAN closedTrades must be an array")
    trades = [_normalize_trade(item, currency) for item in raw_trades if isinstance(item, dict)]

    modified_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    result_id = run_id or str(_pick(payload, "backtestId", "BacktestId", "id", default=path.stem))
    config = _pick(payload, "AlgorithmConfiguration", "algorithmConfiguration", "Configuration", "configuration", default={})
    if not isinstance(config, dict):
        config = {"raw_configuration": config}

    # Keep source labels and raw values to avoid losing LEAN's original units/format.
    config = {
        **config,
        "lean_result_file": path.name,
        "lean_statistics_raw": statistics,
        "lean_runtime_statistics_raw": runtime,
    }
    return EngineRunResult(
        run_id=result_id,
        engine_id=EngineId.LEAN,
        engine_version=engine_version,
        strategy_id=strategy_id or path.parent.parent.parent.name,
        strategy_version=strategy_version,
        dataset_id=dataset_id,
        started_at=modified_at,
        completed_at=modified_at,
        trades=trades,
        metrics=metrics,
        configuration=config,
        source_commit=source_commit,
    )


def find_latest_lean_result(project_path: str | Path) -> Path:
    """Find the newest LEAN algorithm result JSON under project/backtests."""
    root = Path(project_path).expanduser().resolve()
    backtests = root / "backtests"
    if not backtests.is_dir():
        raise LeanResultError(f"LEAN backtests directory not found: {backtests}")
    candidates: list[Path] = []
    for path in backtests.rglob("*.json"):
        if path.name == "config.json" or path.name.endswith(("-order-events.json", "-alpha-results.json")):
            continue
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(payload, dict) and any(key in payload for key in ("Statistics", "statistics", "closedTrades", "ClosedTrades")):
            candidates.append(path)
    if not candidates:
        raise LeanResultError(f"No LEAN result JSON files found under {backtests}")
    return max(candidates, key=lambda item: item.stat().st_mtime)
