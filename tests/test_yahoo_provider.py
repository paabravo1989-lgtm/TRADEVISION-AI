import pandas as pd
import pytest

from app.market_data import providers


def test_yahoo_provider_parses_chart_response(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None
        def json(self):
            return {"chart": {"error": None, "result": [{
                "timestamp": [1735689600, 1735693200],
                "indicators": {"quote": [{
                    "open": [100, 101], "high": [102, 103], "low": [99, 100],
                    "close": [101, 102], "volume": [1000, 1200]
                }]}
            }]}}

    def fake_get(url, params, headers, timeout):
        assert url.endswith("/AAPL")
        assert params["interval"] == "1d"
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    result = providers.fetch_stock_data("AAPL", "2y", "1d")
    assert list(result.columns) == ["open", "high", "low", "close", "volume"]
    assert len(result) == 2
    assert float(result.iloc[-1]["close"]) == 102.0



def test_yahoo_provider_supports_15m_and_excludes_in_progress_bar(monkeypatch):
    now = pd.Timestamp.now(tz="UTC").floor("s")
    monkeypatch.setattr(providers.time, "time", lambda: int(now.timestamp()))
    timestamps = [
        int((now - pd.Timedelta(minutes=30)).timestamp()),
        int((now - pd.Timedelta(minutes=10)).timestamp()),
    ]
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"chart": {"error": None, "result": [{
                "timestamp": timestamps,
                "indicators": {"quote": [{
                    "open": [100, 101], "high": [102, 103], "low": [99, 100],
                    "close": [101, 102], "volume": [1000, 1200]
                }]}
            }]}}

    def fake_get(url, params, headers, timeout):
        captured.update(params)
        return FakeResponse()

    monkeypatch.setattr(providers.requests, "get", fake_get)
    result = providers.fetch_stock_data("AAPL", period="60d", interval="15m")

    assert captured["interval"] == "15m"
    assert result.index.tolist() == [pd.Timestamp(timestamps[0], unit="s", tz="UTC")]
    assert float(result.iloc[-1]["close"]) == 101.0


def test_yahoo_provider_requires_60_day_window_for_15m():
    with pytest.raises(ValueError, match="requires period=60d"):
        providers.fetch_stock_data("AAPL", period="1y", interval="15m")


def test_yahoo_provider_monitor_accepts_empty_15m_refresh(monkeypatch):
    now = pd.Timestamp.now(tz="UTC").floor("s")
    monkeypatch.setattr(providers.time, "time", lambda: int(now.timestamp()))

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"chart": {"error": None, "result": [{
                "timestamp": [int((now - pd.Timedelta(minutes=5)).timestamp())],
                "indicators": {"quote": [{
                    "open": [100], "high": [102], "low": [99],
                    "close": [101], "volume": [1000]
                }]}
            }]}}

    monkeypatch.setattr(providers.requests, "get", lambda *args, **kwargs: FakeResponse())
    result = providers.fetch_stock_data(
        "AAPL", period="60d", interval="15m",
        start_time=now - pd.Timedelta(minutes=20), allow_empty=True,
    )
    assert result.empty
