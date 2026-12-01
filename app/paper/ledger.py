import json
from pathlib import Path
from datetime import datetime, timezone

class PaperLedger:
    """Append-only local JSON ledger for simulated events."""
    def __init__(self, path: str = "data/paper_ledger.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")

    def record(self, event: dict) -> dict:
        events = json.loads(self.path.read_text(encoding="utf-8"))
        item = {**event, "recorded_at": datetime.now(timezone.utc).isoformat()}
        events.append(item)
        self.path.write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
        return item

    def all(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8"))
