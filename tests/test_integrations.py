from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.integrations.contracts import AssetClass, EngineId, EngineRunRequest
from app.integrations.registry import get_engine, list_engines


def test_catalog_lists_requested_engines_without_claiming_availability():
    catalog = list_engines()
    ids = {item.engine_id for item in catalog}
    assert {EngineId.LEAN, EngineId.JESSE, EngineId.FREQTRADE, EngineId.HUMMINGBOT, EngineId.TENSORTRADE, EngineId.FINRL}.issubset(ids)
    assert all(item.status.value == "planned" for item in catalog)


def test_get_engine_returns_metadata_only():
    engine = get_engine(EngineId.FREQTRADE)
    assert engine is not None
    assert "GPL-3.0" in engine.notes


def test_run_request_validates_positive_capital_and_nonempty_universe():
    request = EngineRunRequest(
        run_id="test-001",
        strategy_id="baseline",
        asset_class=AssetClass.CRYPTO,
        symbols=["BTC/USDT"],
        timeframe="1h",
        start=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end=datetime(2025, 2, 1, tzinfo=timezone.utc),
        initial_cash=10000,
        currency="USD",
        fee_rate=0.001,
        slippage_rate=0.0005,
    )
    assert request.initial_cash == 10000
    with pytest.raises(ValidationError):
        EngineRunRequest(
            run_id="test-002", strategy_id="bad", asset_class=AssetClass.EQUITY,
            symbols=[], timeframe="1d", start=datetime(2025, 1, 1, tzinfo=timezone.utc),
            end=datetime(2025, 2, 1, tzinfo=timezone.utc), initial_cash=0, currency="USD",
            fee_rate=0, slippage_rate=0,
        )
