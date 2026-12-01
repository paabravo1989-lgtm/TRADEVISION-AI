import json
from datetime import timezone

import pytest
from pydantic import ValidationError

from app.integrations.contracts import EngineId
from app.integrations.lean_results import LeanResultError, find_latest_lean_result, parse_lean_result


def test_parse_local_lean_result_normalizes_stats_and_closed_trades(tmp_path):
    result_dir = tmp_path / "SampleEquityMomentum" / "backtests" / "2024-12-31_12-00-00"
    result_dir.mkdir(parents=True)
    path = result_dir / "123456.json"
    path.write_text(json.dumps({
        "backtestId": "123456",
        "Statistics": {
            "Total Trades": "2", "Win Rate": "50.0%", "Loss Rate": "50.0%",
            "Sharpe Ratio": "1.25", "Drawdown": "8.5%", "Net Profit": "$1250.50",
            "Total Fees": "$12.50", "Compounding Annual Return": "12.0%"
        },
        "RuntimeStatistics": {"Equity": "$101,250.50", "Fees": "$12.50"},
        "closedTrades": [{
            "symbol": "SPY", "direction": "Buy", "quantity": 10,
            "entryTime": "2024-01-02T14:30:00Z", "exitTime": "2024-01-03T14:30:00Z",
            "entryPrice": 470.0, "exitPrice": 475.0, "profitLoss": 50.0, "totalFees": 1.0
        }]
    }), encoding="utf-8")
    parsed = parse_lean_result(path, currency="USD", engine_version="2.5.0")
    assert parsed.engine_id == EngineId.LEAN
    assert parsed.run_id == "123456"
    assert parsed.metrics["total_trades"] == 2
    assert parsed.metrics["win_rate_pct"] == 50
    assert parsed.metrics["ending_equity"] == 101250.50
    assert parsed.metrics["net_profit"] == 1250.50
    assert parsed.trades[0].symbol == "SPY"
    assert parsed.trades[0].side == "LONG"
    assert parsed.trades[0].quantity == 10
    assert parsed.trades[0].currency == "USD"
    assert parsed.trades[0].entry_time.tzinfo == timezone.utc


def test_rejects_non_json_or_missing_file(tmp_path):
    with pytest.raises(LeanResultError):
        parse_lean_result(tmp_path / "missing.json")
    bad = tmp_path / "bad.txt"
    bad.write_text("{}", encoding="utf-8")
    with pytest.raises(LeanResultError):
        parse_lean_result(bad)


def test_rejects_malformed_json(tmp_path):
    path = tmp_path / "result.json"
    path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(LeanResultError, match="Could not read"):
        parse_lean_result(path)


def test_rejects_nonfinite_metric(tmp_path):
    path = tmp_path / "result.json"
    path.write_text(json.dumps({"Statistics": {"Sharpe Ratio": "NaN"}}), encoding="utf-8")
    with pytest.raises(LeanResultError, match="Non-finite"):
        parse_lean_result(path)


def test_find_latest_result_ignores_auxiliary_json(tmp_path):
    root = tmp_path / "Project"
    first = root / "backtests" / "one"
    second = root / "backtests" / "two"
    first.mkdir(parents=True)
    second.mkdir(parents=True)
    (first / "111.json").write_text(json.dumps({"Statistics": {"Total Trades": "0"}}), encoding="utf-8")
    (second / "222-order-events.json").write_text("{}", encoding="utf-8")
    latest = second / "333.json"
    latest.write_text(json.dumps({"Statistics": {"Total Trades": "0"}}), encoding="utf-8")
    assert find_latest_lean_result(root) == latest.resolve()
