import pytest
from app.paper.trades import PaperTradeBook, PaperTradeError

def test_open_position_sizes_at_one_percent_and_persists(tmp_path):
    path=tmp_path/"paper.sqlite3"
    book=PaperTradeBook(path)
    trade=book.open_position("BTC/USDT","1h","LONG",100,95,110,equity=1000,risk_fraction=.01,fee_rate=0,slippage=0)
    assert trade["quantity"] == pytest.approx(2)
    assert PaperTradeBook(path).positions("OPEN")[0]["symbol"] == "BTC/USDT"

def test_wait_and_invalid_long_are_rejected(tmp_path):
    book=PaperTradeBook(tmp_path/"paper.sqlite3")
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT","1h","WAIT",100,95,110)
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT","1h","LONG",100,105,110)

def test_duplicate_open_trade_is_rejected(tmp_path):
    book=PaperTradeBook(tmp_path/"paper.sqlite3")
    book.open_position("BTC/USDT","1h","LONG",100,95,110)
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT","1h","LONG",100,95,115)

def test_close_manual_and_metrics(tmp_path):
    book=PaperTradeBook(tmp_path/"paper.sqlite3")
    trade=book.open_position("ETH/USDT","1h","LONG",100,95,110,equity=1000,fee_rate=0,slippage=0)
    closed=book.close_manually(trade["id"],110,fee_rate=0,slippage=0)
    assert closed["pnl"] == pytest.approx(20)
    metrics=book.metrics()
    assert metrics["closed"] == 1 and metrics["win_rate_pct"] == 100
