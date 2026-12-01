import pytest
from app.adaptive.registry import StrategyConfig, StrategyRegistry
from app.adaptive.evaluator import compare_challenger
from app.adaptive.optimizer import generate_candidates
from app.adaptive.monitor import detect_degradation

def test_registry_requires_human_approval_and_versions(tmp_path):
    registry=StrategyRegistry(tmp_path/"registry.json")
    registry.register(StrategyConfig("trend",1,{"min_adx":25}))
    with pytest.raises(PermissionError):
        registry.promote("trend",1)
    registry.promote("trend",1,approved=True)
    assert registry.champion()["version"]==1

def test_challenger_only_eligible_for_review():
    champion={"trades":100,"profit_factor":1.3,"max_drawdown_pct":5,"expectancy_pct":0.2}
    challenger={"trades":50,"profit_factor":1.8,"max_drawdown_pct":4,"expectancy_pct":0.3}
    result=compare_challenger(champion,challenger)
    assert result["eligible_for_human_review"] is True
    assert result["automatic_promotion"] is False

def test_optimizer_is_bounded_and_does_not_touch_risk():
    variants=generate_candidates({"max_risk_fraction":0.01,"max_leverage":5},4)
    assert len(variants)==4
    assert all(v["max_risk_fraction"]==0.01 and v["max_leverage"]==5 for v in variants)

def test_monitor_flags_degradation():
    result=detect_degradation([-0.02]*20)
    assert result["status"]=="DEGRADED"
    assert result["recommended_action"]=="PAUSE_STRATEGY_FOR_REVIEW"
