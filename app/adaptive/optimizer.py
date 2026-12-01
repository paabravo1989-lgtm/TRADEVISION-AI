"""Bounded parameter experiments. Does not change risk controls or promote strategies."""
from copy import deepcopy
from itertools import product
from app.adaptive.registry import StrategyConfig, StrategyRegistry

ALLOWED_PARAMETERS = {
    "min_adx": [20.0, 25.0, 30.0],
    "min_relative_volume": [1.2, 1.5, 1.8],
    "rsi_long_min": [50.0, 55.0],
    "rsi_long_max": [65.0, 70.0],
}

def generate_candidates(base: dict, max_candidates: int = 12) -> list[dict]:
    if max_candidates < 1:
        raise ValueError("max_candidates must be positive")
    keys=list(ALLOWED_PARAMETERS)
    variants=[]
    for values in product(*(ALLOWED_PARAMETERS[k] for k in keys)):
        params=deepcopy(base)
        params.update(dict(zip(keys,values)))
        variants.append(params)
        if len(variants)>=max_candidates:
            break
    return variants

def register_candidates(registry: StrategyRegistry, strategy_id: str,
                        base_version: int, max_candidates: int = 12) -> list[dict]:
    base=registry.get(strategy_id,base_version)
    existing=[s["version"] for s in registry._read()["strategies"] if s["strategy_id"]==strategy_id]
    next_version=max(existing,default=0)+1
    created=[]
    for offset,params in enumerate(generate_candidates(base["params"],max_candidates)):
        config=StrategyConfig(strategy_id=strategy_id,version=next_version+offset,
                              params=params,status="challenger")
        created.append(registry.register(config))
    return created
