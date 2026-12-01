import requests

from app.integrations.contracts import EngineId, EngineRunResult, NormalizedTrade
from app.persistence.supabase_store import SupabaseBacktestStore
from datetime import datetime, timezone


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return "d35e6b66-9c2e-4f83-aee5-512e04f01111"


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return FakeResponse()


def test_store_sends_user_jwt_and_persists_result_transactionally():
    session = FakeSession()
    store = SupabaseBacktestStore(
        project_url="https://example.supabase.co",
        anon_key="public-anon-key",
        access_token="user-access-token",
        session=session,
    )
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = EngineRunResult(
        run_id="lean-backtest-123",
        engine_id=EngineId.LEAN,
        engine_version="2.5",
        strategy_id="SampleSPY",
        strategy_version="v1",
        dataset_id="spy-daily",
        started_at=now,
        completed_at=now,
        trades=[NormalizedTrade(
            symbol="SPY", side="LONG", quantity=1, entry_time=now,
            entry_price=500, exit_time=now, exit_price=505, gross_pnl=5,
            fees=0.5, currency="USD"
        )],
        metrics={"sharpe_ratio": 1.2},
        configuration={"source": "lean"},
    )
    persisted_id = store.save_backtest_result(result)
    assert persisted_id == "d35e6b66-9c2e-4f83-aee5-512e04f01111"
    args, kwargs = session.calls[0]
    assert args[0].endswith("/rest/v1/rpc/persist_backtest_result")
    assert kwargs["headers"]["Authorization"] == "Bearer user-access-token"
    assert kwargs["json"]["p_run"]["engine_id"] == "lean"
    assert kwargs["json"]["p_run"]["configuration"]["external_run_id"] == "lean-backtest-123"
    assert kwargs["json"]["p_trades"][0]["symbol"] == "SPY"


def test_store_requires_https_and_tokens():
    import pytest
    with pytest.raises(ValueError):
        SupabaseBacktestStore(project_url="http://example.supabase.co", anon_key="a", access_token="b")
    with pytest.raises(ValueError):
        SupabaseBacktestStore(project_url="https://example.supabase.co", anon_key="", access_token="b")


def test_store_normalizes_buy_sell_aliases_to_position_directions():
    session = FakeSession()
    store = SupabaseBacktestStore(
        project_url="https://example.supabase.co",
        anon_key="public-anon-key",
        access_token="user-access-token",
        session=session,
    )
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = EngineRunResult(
        run_id="trade-alias-test",
        engine_id=EngineId.LEAN,
        engine_version="2.5",
        strategy_id="SampleSPY",
        strategy_version="v1",
        dataset_id="spy-daily",
        started_at=now,
        completed_at=now,
        trades=[
            NormalizedTrade(
                symbol="SPY", side="BUY", quantity=1, entry_time=now,
                entry_price=500, exit_time=now, exit_price=505,
                gross_pnl=5, fees=0.5, currency="USD"
            ),
            NormalizedTrade(
                symbol="QQQ", side="SELL", quantity=1, entry_time=now,
                entry_price=400, exit_time=now, exit_price=395,
                gross_pnl=5, fees=0.5, currency="USD"
            ),
        ],
        metrics={},
        configuration={},
    )
    store.save_backtest_result(result)
    trades = session.calls[0][1]["json"]["p_trades"]
    assert [trade["side"] for trade in trades] == ["LONG", "SHORT"]
