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
