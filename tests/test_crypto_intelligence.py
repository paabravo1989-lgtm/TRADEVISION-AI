from crypto_intelligence.paper import PaperBroker

def test_paper_trade_closes_at_target():
    broker=PaperBroker(equity=1000,fee=0,slippage=0)
    signal={"symbol":"BTC/USDT:USDT","side":"LONG","entry":100,"stop":95,"target1":110}
    assert broker.open(signal)
    closed=broker.mark(signal["symbol"],111)
    assert len(closed)==1
    assert closed[0]["reason"]=="TARGET"
    assert closed[0]["pnl"]>0

def test_duplicate_position_is_blocked():
    broker=PaperBroker(equity=1000)
    signal={"symbol":"ETH/USDT:USDT","side":"LONG","entry":100,"stop":95,"target1":110}
    assert broker.open(signal)
    assert not broker.open(signal)

def test_aggregate_risk_caps_second_position():
    broker=PaperBroker(equity=1000,risk=.02,aggregate=.03,slippage=0)
    one={"symbol":"BTC/USDT:USDT","side":"LONG","entry":100,"stop":90,"target1":120}
    two={"symbol":"ETH/USDT:USDT","side":"LONG","entry":100,"stop":90,"target1":120}
    assert broker.open(one)
    assert broker.open(two)
    assert sum(p.risk for p in broker.positions if p.status=="OPEN") <= 30.000001
