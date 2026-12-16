import pytest

from app.paper.tradebook import PaperTradeBook


def test_open_trade_sizes_position_from_one_percent_risk(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3", initial_equity=10_000)
    trade = book.open_trade(
        symbol="BTCUSDT", asset_class="CRYPTO", timeframe="1h",
        side="LONG", entry=100, stop=95, target=110, risk_fraction=0.01,
    )
    assert trade["status"] == "OPEN"
    assert trade["quantity"] == pytest.approx(20.0)
    assert trade["risk_cash"] == pytest.approx(100.0)


def test_open_trade_rejects_invalid_levels_and_risk_over_one_percent(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    with pytest.raises(ValueError, match="Invalid LONG levels"):
        book.open_trade(
            symbol="NVDA", asset_class="STOCK", timeframe="1d",
            side="LONG", entry=100, stop=105, target=110,
        )
    with pytest.raises(ValueError, match="no more than 1%"):
        book.open_trade(
            symbol="NVDA", asset_class="STOCK", timeframe="1d",
            side="LONG", entry=100, stop=95, target=110, risk_fraction=0.02,
        )
    with pytest.raises(ValueError, match="Only LONG or SHORT"):
        book.open_trade(
            symbol="NVDA", asset_class="STOCK", timeframe="1d",
            side="WAIT", entry=100, stop=95, target=110,
        )


def test_duplicate_symbol_blocked_and_position_persists(tmp_path):
    path = tmp_path / "paper.sqlite3"
    book = PaperTradeBook(path)
    created = book.open_trade(
        symbol="ETHUSDT", asset_class="CRYPTO", timeframe="1h",
        side="SHORT", entry=100, stop=105, target=90,
    )
    with pytest.raises(ValueError, match="already an open"):
        book.open_trade(
            symbol="ETHUSDT", asset_class="CRYPTO", timeframe="1h",
            side="SHORT", entry=100, stop=105, target=90,
        )
    restored = PaperTradeBook(path)
    assert restored.get_trade(created["id"])["status"] == "OPEN"
    assert restored.metrics()["open"] == 1


def test_manual_close_calculates_net_pnl_and_metrics(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3", initial_equity=10_000)
    trade = book.open_trade(
        symbol="AAPL", asset_class="STOCK", timeframe="1d",
        side="LONG", entry=100, stop=95, target=110, fees=2.0,
    )
    closed = book.close_trade(trade["id"], exit_price=110, extra_fees=1.0)
    assert closed["status"] == "CLOSED"
    assert closed["pnl"] == pytest.approx(37.0)
    metrics = book.metrics()
    assert metrics["closed"] == 1
    assert metrics["wins"] == 1
    assert metrics["win_rate_pct"] == 100.0
    assert metrics["net_pnl"] == pytest.approx(37.0)
    assert metrics["equity"] == pytest.approx(10_037.0)


def test_price_monitor_closes_at_stop_and_uses_conservative_fill(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3", initial_equity=10_000)
    trade = book.open_trade(
        symbol="BTCUSDT", asset_class="CRYPTO", timeframe="15m",
        side="LONG", entry=100, stop=95, target=110,
    )
    closed = book.mark_price("BTCUSDT", 94)
    assert len(closed) == 1
    assert closed[0]["id"] == trade["id"]
    assert closed[0]["exit_price"] == 95.0
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["status"] == "CLOSED"


def test_short_position_closes_at_target(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = book.open_trade(
        symbol="ETHUSDT", asset_class="CRYPTO", timeframe="1h",
        side="SHORT", entry=100, stop=105, target=90,
    )
    closed = book.mark_price("ETHUSDT", 89)
    assert closed[0]["id"] == trade["id"]
    assert closed[0]["exit_price"] == 90.0
    assert closed[0]["exit_reason"] == "TARGET"
    assert closed[0]["pnl"] > 0
