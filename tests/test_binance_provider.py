import pandas as pd
import pytest

from app.market_data import providers


def test_binance_provider_normalizes_public_klines(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[
                1735689600000, "95000.0", "96000.0", "94000.0", "95500.0", "12.5",
                1735693199999, "0", 100, "0", "0", "0"
            ]]

    def fake_get(url, params, timeout):
        assert url == providers.BINANCE_KLINES_URL
        assert params["symbol"] == "BTCUSDT"
        assert params["interval"] == "1h"
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    result = providers.fetch_crypto_data("BTC/USDT", "1h", 10)

    assert list(result.columns) == ["open", "high", "low", "close", "volume"]
    assert len(result) == 1
    assert float(result.iloc[-1]["close"]) == 95500.0


@pytest.mark.parametrize("timeframe,expected", [("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "1d")])
def test_binance_provider_supports_configured_timeframes(monkeypatch, timeframe, expected):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[
                1735689600000, "1", "2", "0.5", "1.5", "10",
                1735693199999, "0", 1, "0", "0", "0"
            ]]

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    result = providers.fetch_crypto_data("ETH/USDT", timeframe, 100)
    assert captured["interval"] == expected
    assert len(result) == 1


def test_binance_provider_rejects_unsupported_timeframe():
    with pytest.raises(ValueError, match="Unsupported Binance timeframe"):
        providers.fetch_crypto_data("BTC/USDT", "2m", 100)


def test_binance_provider_caps_limit_to_exchange_max(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[
                1735689600000, "1", "2", "0.5", "1.5", "10",
                1735693199999, "0", 1, "0", "0", "0"
            ]]

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    providers.fetch_crypto_data("ETH/USDT", "4h", 5000)
    assert captured["limit"] == 1000


def test_binance_provider_supports_15m_timeframe(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[
                1735689600000, "1", "2", "0.5", "1.5", "10",
                1735690499999, "0", 1, "0", "0", "0"
            ]]

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    frame = providers.fetch_crypto_data("BTC/USDT", "15m", 50)
    assert captured["interval"] == "15m"
    assert len(frame) == 1



def test_binance_provider_discards_in_progress_candle(monkeypatch):
    import time

    future_close = int(time.time() * 1000) + 60_000
    completed_close = future_close - 120_000

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                [1735689600000, "1", "2", "0.5", "1.5", "10",
                 completed_close, "0", 1, "0", "0", "0"],
                [1735690500000, "1", "2", "0.5", "1.5", "10",
                 future_close, "0", 1, "0", "0", "0"],
            ]

    monkeypatch.setattr(providers.requests, "get", lambda *args, **kwargs: FakeResponse())
    frame = providers.fetch_crypto_data("BTC/USDT", "15m", 10)
    assert len(frame) == 1



def test_binance_provider_applies_start_time_and_can_return_no_new_completed_bars(monkeypatch):
    import time

    captured = {}
    future_close = int(time.time() * 1000) + 60_000

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [[
                1735689600000, "1", "2", "0.5", "1.5", "10",
                future_close, "0", 1, "0", "0", "0"
            ]]

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    result = providers.fetch_crypto_data(
        "BTC/USDT", "15m", 10, start_time="2026-12-16T12:00:00+00:00",
        allow_empty=True,
    )
    assert captured["startTime"] == 1797422400000
    assert result.empty
    assert list(result.columns) == ["open", "high", "low", "close", "volume"]
