import json
import sqlite3
from pathlib import Path

class SnapshotStore:
    def __init__(self, path):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS derivative_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                captured_at TEXT NOT NULL, source_updated_at TEXT,
                symbol TEXT NOT NULL, exchange TEXT, market_pair TEXT, category TEXT,
                price REAL, volume_24h_usd REAL, open_interest_usd REAL,
                funding_rate REAL, funding_interval_hours REAL, raw_json TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_derivatives_symbol_time ON derivative_snapshots(symbol,captured_at)")
    def connect(self):
        return sqlite3.connect(self.path)
    def save(self, rows):
        with self.connect() as db:
            for r in rows:
                db.execute("""INSERT INTO derivative_snapshots
                (captured_at,source_updated_at,symbol,exchange,market_pair,category,price,volume_24h_usd,open_interest_usd,funding_rate,funding_interval_hours,raw_json)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (r["captured_at"],r["source_updated_at"],r["symbol"],r["exchange"],r["market_pair"],r["category"],r["price"],r["volume_24h_usd"],r["open_interest_usd"],r["funding_rate"],r["funding_interval_hours"],json.dumps(r["raw"],ensure_ascii=False)))
        return len(rows)
    def latest(self, symbol=None, limit=200):
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            if symbol:
                rows = db.execute("SELECT * FROM derivative_snapshots WHERE symbol=? ORDER BY id DESC LIMIT ?", (symbol.upper(),limit)).fetchall()
            else:
                rows = db.execute("SELECT * FROM derivative_snapshots ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]
