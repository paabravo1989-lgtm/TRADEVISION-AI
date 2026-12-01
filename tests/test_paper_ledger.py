from app.paper.ledger import PaperLedger

def test_ledger_records_event(tmp_path):
    ledger = PaperLedger(str(tmp_path / "ledger.json"))
    item = ledger.record({"type": "SIGNAL", "symbol": "BTC/USDT"})
    assert item["symbol"] == "BTC/USDT"
    assert len(ledger.all()) == 1
