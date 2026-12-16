from crypto_intelligence.paper import PaperBroker

def sample(symbol="BTC/USDT:USDT"):
    return {"symbol":symbol,"side":"LONG","entry":100,"stop":95,"target1":110}

def test_paper_trade_closes_at_target(tmp_path):
    broker=PaperBroker(equity=1000,fee=0,slippage=0,state_path=tmp_path/"paper.json")
    signal=sample()
    assert broker.open(signal)
    closed=broker.mark(signal["symbol"],111)
    assert len(closed)==1
    assert closed[0]["reason"]=="TARGET"
    assert closed[0]["pnl"]>0

def test_duplicate_position_is_blocked(tmp_path):
    broker=PaperBroker(equity=1000,state_path=tmp_path/"paper.json")
    signal=sample("ETH/USDT:USDT")
    assert broker.open(signal)
    assert not broker.open(signal)

def test_aggregate_risk_caps_second_position(tmp_path):
    broker=PaperBroker(equity=1000,risk=.02,aggregate=.03,slippage=0,state_path=tmp_path/"paper.json")
    one=sample("BTC/USDT:USDT"); one["stop"]=90; one["target1"]=120
    two=sample("ETH/USDT:USDT"); two["stop"]=90; two["target1"]=120
    assert broker.open(one)
    assert broker.open(two)
    assert sum(p.risk for p in broker.positions if p.status=="OPEN") <= 30.000001

def test_paper_ledger_survives_restart(tmp_path):
    path=tmp_path/"paper.json"
    broker=PaperBroker(equity=1000,fee=0,slippage=0,state_path=path)
    signal=sample("SOL/USDT:USDT")
    assert broker.open(signal)
    closed=broker.mark(signal["symbol"],111)
    assert len(closed)==1
    restored=PaperBroker(equity=1000,state_path=path)
    snapshot=restored.snapshot()
    assert snapshot["trades"]==1
    assert snapshot["closed"][0]["symbol"]=="SOL/USDT:USDT"
    assert snapshot["equity"]==broker.equity
