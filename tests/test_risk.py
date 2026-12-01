import pytest
from app.risk import position_size, daily_loss_limit_hit

def test_position_size_uses_cash_risk():
    assert position_size(10000, 0.01, 100, 95) == pytest.approx(20)

def test_rejects_risk_above_one_percent():
    with pytest.raises(ValueError):
        position_size(10000, 0.02, 100, 95)

def test_daily_loss_limit():
    assert daily_loss_limit_hit(10000, 9800)
