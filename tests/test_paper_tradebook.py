from datetime import datetime, timedelta, timezone

import pytest

from app.paper.tradebook import PaperTradeBook


def open_trade(book, symbol="BTCUSDT", side="LONG", timeframe="15m"):
    return book.open_trade(
        symbol=symbol, asset_class="CRYPTO", timeframe=timeframe, side=side,
        entry=100, stop=95 if side == "LONG" else 105,
        target=110 if side == "LONG" else 90,
    )


def next_bar_time():
    return datetime.now(timezone.utc) + timedelta(minutes=1)


def evaluate(book, trade, *, open_price=100, high=104, low=99, close=102, at=None):
    return book.evaluate_bar(
        symbol=trade["symbol"], timeframe=trade["timeframe"],
        open_price=open_price, high_price=high, low_price=low, close_price=close,
        bar_timestamp=at or next_bar_time(), fee_rate=0, slippage=0,
    )


def test_open_trade_sizes_position_from_one_percent_risk(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3", initial_equity=10_000)
    trade = open_trade(book)
    assert trade["status"] == "OPEN"
    assert trade["quantity"] == pytest.approx(20.0)
    assert trade["risk_cash"] == pytest.approx(100.0)


def test_open_trade_rejects_invalid_levels_side_and_risk_over_one_percent(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    with pytest.raises(ValueError, match="Invalid LONG levels"):
        book.open_trade(symbol="NVDA", asset_class="STOCK", timeframe="1d",
                        side="LONG", entry=100, stop=105, target=110)
    with pytest.raises(ValueError, match="no more than 1%"):
        book.open_trade(symbol="NVDA", asset_class="STOCK", timeframe="1d",
                        side="LONG", entry=100, stop=95, target=110, risk_fraction=0.02)
    with pytest.raises(ValueError, match="Side must be LONG or SHORT"):
        book.open_trade(symbol="NVDA", asset_class="STOCK", timeframe="1d",
                        side="WAIT", entry=100, stop=95, target=110)


def test_duplicate_symbol_blocked_even_when_quote_format_differs(tmp_path):
    path = tmp_path / "paper.sqlite3"
    book = PaperTradeBook(path)
    created = open_trade(book, symbol="BTC/USDT")
    with pytest.raises(ValueError, match="already an open"):
        open_trade(book, symbol="BTCUSDT")
    restored = PaperTradeBook(path)
    assert restored.get_trade(created["id"])["status"] == "OPEN"
    assert restored.metrics()["open"] == 1


def test_manual_close_calculates_net_pnl_and_persists_reason(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3", initial_equity=10_000)
    trade = book.open_trade(symbol="AAPL", asset_class="STOCK", timeframe="1d",
                            side="LONG", entry=100, stop=95, target=110, fees=2.0)
    closed = book.close_trade(trade["id"], exit_price=110, extra_fees=1.0)
    assert closed["status"] == "CLOSED"
    assert closed["exit_reason"] == "MANUAL"
    assert closed["pnl"] == pytest.approx(37.0)
    metrics = book.metrics()
    assert metrics["closed"] == 1 and metrics["wins"] == 1
    assert metrics["win_rate_pct"] == 100.0
    assert metrics["net_pnl"] == pytest.approx(37.0)
    assert metrics["equity"] == pytest.approx(10_037.0)


def test_quote_monitor_closes_at_stop_and_keeps_reason(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    closed = book.mark_price("BTC/USDT", 94)
    assert len(closed) == 1
    assert closed[0]["id"] == trade["id"]
    assert closed[0]["exit_price"] == 95.0
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["status"] == "CLOSED"


def test_ohlc_long_stop_is_detected_and_persisted(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    closed = evaluate(book, trade, open_price=100, high=103, low=94, close=96)
    assert len(closed) == 1
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["exit_price"] == pytest.approx(95)
    assert book.get_trade(trade["id"])["exit_reason"] == "STOP"


def test_ohlc_long_target_is_detected(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    closed = evaluate(book, trade, open_price=100, high=111, low=99, close=109)
    assert closed[0]["exit_reason"] == "TARGET"
    assert closed[0]["exit_price"] == pytest.approx(110)


def test_short_ohlc_target_is_detected(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book, symbol="ETHUSDT", side="SHORT")
    closed = evaluate(book, trade, open_price=100, high=104, low=89, close=92)
    assert closed[0]["exit_reason"] == "TARGET"
    assert closed[0]["exit_price"] == pytest.approx(90)
    assert closed[0]["pnl"] > 0


def test_stop_wins_when_stop_and_target_touch_same_candle(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    closed = evaluate(book, trade, open_price=100, high=111, low=94, close=104)
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["exit_price"] == pytest.approx(95)


def test_gap_through_stop_fills_at_open_with_adverse_slippage(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    closed = book.evaluate_bar(
        symbol=trade["symbol"], timeframe=trade["timeframe"],
        open_price=93, high_price=94, low_price=92, close_price=93.5,
        bar_timestamp=next_bar_time(), fee_rate=0, slippage=0.001,
    )
    assert closed[0]["exit_reason"] == "STOP"
    assert closed[0]["exit_price"] == pytest.approx(93 * 0.999)


def test_candle_started_before_trade_is_ignored(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    opened = datetime.fromisoformat(trade["opened_at"])
    closed = evaluate(book, trade, open_price=100, high=112, low=94, close=104,
                      at=opened - timedelta(minutes=1))
    assert closed == []
    assert book.get_trade(trade["id"])["status"] == "OPEN"


def test_invalid_ohlc_is_rejected(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    with pytest.raises(ValueError, match="Invalid OHLC candle"):
        evaluate(book, trade, open_price=100, high=99, low=98, close=100)


def test_monitor_only_evaluates_matching_timeframe(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book, timeframe="15m")
    other = book.evaluate_bar(
        symbol=trade["symbol"], timeframe="1h",
        open_price=100, high_price=112, low_price=94, close_price=104,
        bar_timestamp=next_bar_time(), fee_rate=0, slippage=0,
    )
    assert other == []
    assert book.get_trade(trade["id"])["status"] == "OPEN"


def test_metrics_include_wins_losses_and_drawdown(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    first = open_trade(book, symbol="BTCUSDT")
    book.close_trade(first["id"], 110, 0, "TARGET")
    second = open_trade(book, symbol="ETHUSDT")
    book.close_trade(second["id"], 90, 0, "MANUAL")
    metrics = book.metrics()
    assert metrics["closed"] == 2
    assert metrics["wins"] == 1 and metrics["losses"] == 1
    assert metrics["max_drawdown_cash"] > 0



def test_same_candle_is_not_evaluated_twice(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = open_trade(book)
    bar_time = next_bar_time()
    first = evaluate(book, trade, open_price=100, high=103, low=99, close=102, at=bar_time)
    second = evaluate(book, trade, open_price=100, high=103, low=99, close=102, at=bar_time)
    assert first == []
    assert second == []
    assert book.get_trade(trade["id"])["last_checked_bar"] is not None
