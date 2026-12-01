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
    assert float(result.iloc[0]["close"]) == 95500.0


def test_binance_provider_rejects_unsupported_timeframe():
    with pytest.raises(ValueError, match="Unsupported Binance timeframe"):
        providers.fetch_crypto_data("BTC/USDT", "15m", 100)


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
