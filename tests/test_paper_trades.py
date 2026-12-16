import pytest

from app.paper.trades import PaperTradeBook, PaperTradeError


def test_legacy_adapter_uses_canonical_book(tmp_path):
    path = tmp_path / "legacy-paper.sqlite3"
    book = PaperTradeBook(path)
    trade = book.open_position("BTC/USDT", "1h", "LONG", 100, 95, 110,
                               equity=1000, risk_fraction=.01, fee_rate=0, slippage=0)
    assert trade["quantity"] == pytest.approx(2)
    assert PaperTradeBook(path).positions("OPEN")[0]["symbol"] == "BTC/USDT"


def test_legacy_adapter_rejects_invalid_side_and_levels(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT", "1h", "WAIT", 100, 95, 110)
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT", "1h", "LONG", 100, 105, 110)


def test_legacy_adapter_rejects_duplicate_open_trade(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    book.open_position("BTC/USDT", "1h", "LONG", 100, 95, 110)
    with pytest.raises(PaperTradeError):
        book.open_position("BTC/USDT", "1h", "LONG", 100, 95, 115)


def test_legacy_close_and_metrics_use_shared_engine(tmp_path):
    book = PaperTradeBook(tmp_path / "paper.sqlite3")
    trade = book.open_position("ETH/USDT", "1h", "LONG", 100, 95, 110,
                               equity=1000, fee_rate=0, slippage=0)
    closed = book.close_manually(trade["id"], 110, fee_rate=0, slippage=0)
    assert closed["pnl"] == pytest.approx(20)
    assert closed["exit_reason"] == "MANUAL"
    assert book.metrics()["closed"] == 1
