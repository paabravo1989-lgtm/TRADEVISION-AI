"""Versioned strategy registry. Risk constraints are not strategy-tunable."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

IMMUTABLE_RISK = {
    "max_risk_fraction": 0.01,
    "max_leverage": 5.0,
    "live_trading_enabled": False,
}

@dataclass
class StrategyConfig:
    strategy_id: str
    version: int
    params: dict[str, Any]
    status: str = "challenger"
    created_at: str = ""

    def __post_init__(self):
        if self.version < 1:
            raise ValueError("Strategy version must be positive")
        if not self.strategy_id.strip():
            raise ValueError("strategy_id is required")
        self.created_at = self.created_at or datetime.now(timezone.utc).isoformat()

    def to_dict(self):
        return asdict(self)

class StrategyRegistry:
    """JSON-backed immutable-version registry with explicit champion pointer."""
    def __init__(self, path="data/strategy_registry.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"champion": None, "strategies": [], "history": []})

    def _read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, data):
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        temp.replace(self.path)

    def register(self, config: StrategyConfig):
        data = self._read()
        if any(s["strategy_id"] == config.strategy_id and s["version"] == config.version
               for s in data["strategies"]):
            raise ValueError("Strategy version already exists")
        data["strategies"].append(config.to_dict())
        data["history"].append({"event":"REGISTERED","strategy_id":config.strategy_id,
                                "version":config.version,"at":datetime.now(timezone.utc).isoformat()})
        self._write(data)
        return config.to_dict()

    def get(self, strategy_id, version):
        data = self._read()
        for item in data["strategies"]:
            if item["strategy_id"] == strategy_id and item["version"] == version:
                return item
        raise KeyError(f"Unknown strategy {strategy_id}@{version}")

    def champion(self):
        data = self._read()
        ref = data["champion"]
        if ref is None:
            return None
        return self.get(ref["strategy_id"], ref["version"])

    def promote(self, strategy_id, version, approved=False):
        if not approved:
            raise PermissionError("Promotion requires explicit human approval")
        data = self._read()
        candidate = self.get(strategy_id, version)
        previous = data["champion"]
        for item in data["strategies"]:
            if item["status"] == "champion":
                item["status"] = "archived"
        for item in data["strategies"]:
            if item["strategy_id"] == strategy_id and item["version"] == version:
                item["status"] = "champion"
        data["champion"] = {"strategy_id":strategy_id,"version":version}
        data["history"].append({"event":"PROMOTED","from":previous,"to":data["champion"],
                                "at":datetime.now(timezone.utc).isoformat()})
        self._write(data)
        return candidate
