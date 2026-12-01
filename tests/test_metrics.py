import pytest
from app.backtesting.metrics import performance_metrics

def test_metrics_profit_factor_and_drawdown():
    result = performance_metrics([0.1, -0.05, 0.05], [100, 110, 104.5, 109.7])
    assert result["profit_factor"] == pytest.approx(3)
    assert result["max_drawdown_pct"] == pytest.approx(5)
    assert result["win_rate_pct"] == pytest.approx(200/3)
    assert result["expectancy_pct"] == pytest.approx(100/3)

def test_metrics_rejects_invalid_equity():
    with pytest.raises(ValueError):
        performance_metrics([], [100, 0])
