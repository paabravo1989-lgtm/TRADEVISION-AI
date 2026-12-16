import pytest

from app.paper.tradebook import PaperTradeBook


def test_open_trade_sizes_quantity_from_risk_and_persists(tmp_path):
    path = tmp_path / "paper.sqlite3"
    book = PaperTradeBook(path=path, initial_equity=10_000)
    trade = book.open_trade(
        symbol="BTCUSDT", asset_class="CRYPTO", timeframe="1h",
        side="LONG", entry=100, stop=95, target=110, risk_fraction=0.01,
    )
    assert trade["status"] == "OPEN"
    assert trade["quantity"] == pytest.approx(20.0)
    restored = PaperTradeBook(path=path, initial_equity=10_000)
    assert restored.list_trades("OPEN")[0]["id"] == trade["id"]


def test_wait_is_never_a_valid_paper_position(tmp_path):
    book = PaperTradeBook(path=tmp_path / "paper.sqlite3")
    with pytest.raises(ValueError, match="LONG or SHORT"):
        book.open_trade(
            symbol="BTCUSDT", asset_class="CRYPTO", timeframe="1h",
            side="WAIT", entry=100, stop=95, target=110,
        )


def test_position_levels_must_match_direction(tmp_path):
    book = PaperTradeBook(path=tmp_path / "paper.sqlite3")
    with pytest.raises(ValueError, match="Invalid LONG"):
        book.open_trade(
            symbol="BTCUSDT", asset_class="CRYPTO", timeframe="1h",
            side="LONG", entry=100, stop=105, target=110,
        )


def test_close_calculates_net_pnl_after_both_side_fees(tmp_path):
    book = PaperTradeBook(path=tmp_path / "paper.sqlite3")
    trade = book.open_trade(
        symbol="ETHUSDT", asset_class="CRYPTO", timeframe="1h",
        side="LONG", entry=100, stop=90, target=120, fees=2,
    )
    closed = book.close_trade(trade["id"], exit_price=110, extra_fees=1)
    assert closed["status"] == "CLOSED"
    assert closed["pnl"] == pytest.approx(17.0)
    metrics = book.metrics()
    assert metrics["closed"] == 1
    assert metrics["wins"] == 1
    assert metrics["net_pnl"] == pytest.approx(17.0)


def test_price_monitor_closes_at_stop_or_target(tmp_path):
    book = PaperTradeBook(path=tmp_path / "paper.sqlite3")
    trade = book.open_trade(
        symbol="SOLUSDT", asset_class="CRYPTO", timeframe="15m",
        side="SHORT", entry=100, stop=110, target=80,
    )
    closed = book.mark_price("SOLUSDT", 79)
    assert len(closed) == 1
    assert closed[0]["id"] == trade["id"]
    assert closed[0]["exit_reason"] == "TARGET"
    assert closed[0]["exit_price"] == pytest.approx(80.0)
    assert book.list_trades("OPEN") == []
