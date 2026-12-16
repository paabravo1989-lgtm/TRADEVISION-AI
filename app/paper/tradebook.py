"""Persistent paper-trading ledger for TradeVision AI.

This module never connects to a broker. It records simulated positions in SQLite.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_DB = Path(os.getenv("TV_PAPER_DB_PATH", "data/tradevision_paper.sqlite3"))


class PaperTradeBook:
    def __init__(self, path: str | Path | None = None, initial_equity: float = 10_000.0):
        self.path = Path(path) if path else DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initial_equity = float(initial_equity)
        if self.initial_equity <= 0:
            raise ValueError("Initial equity must be positive.")
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    asset_class TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('LONG','SHORT')),
                    quantity REAL NOT NULL CHECK(quantity > 0),
                    entry REAL NOT NULL CHECK(entry > 0),
                    stop REAL NOT NULL CHECK(stop > 0),
                    target REAL NOT NULL CHECK(target > 0),
                    risk_cash REAL NOT NULL,
                    fees REAL NOT NULL DEFAULT 0,
                    exit_price REAL,
                    pnl REAL,
                    status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN','CLOSED')),
                    opened_at TEXT NOT NULL,
                    closed_at TEXT,
                    notes TEXT NOT NULL DEFAULT ''
                )
                """
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_paper_status ON paper_positions(status)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_paper_symbol ON paper_positions(symbol)")

    def _connect(self):
        return sqlite3.connect(self.path)

    def _realized_pnl(self, db) -> float:
        row = db.execute(
            "SELECT COALESCE(SUM(pnl), 0) FROM paper_positions WHERE status='CLOSED'"
        ).fetchone()
        return float(row[0] or 0.0)

    def equity(self) -> float:
        with self._connect() as db:
            return self.initial_equity + self._realized_pnl(db)

    def open_trade(
        self,
        *,
        symbol: str,
        asset_class: str,
        timeframe: str,
        side: str,
        entry: float,
        stop: float,
        target: float,
        risk_fraction: float = 0.01,
        fees: float = 0.0,
        notes: str = "",
    ) -> dict[str, Any]:
        symbol = symbol.strip().upper()
        side = side.strip().upper()
        asset_class = asset_class.strip().upper()
        if not symbol:
            raise ValueError("Symbol is required.")
        if side not in {"LONG", "SHORT"}:
            raise ValueError("Side must be LONG or SHORT.")
        if entry <= 0 or stop <= 0 or target <= 0:
            raise ValueError("Entry, stop and target must be positive.")
        if fees < 0:
            raise ValueError("Fees cannot be negative.")
        if not 0 < risk_fraction <= 0.01:
            raise ValueError("Risk per trade must be greater than 0 and no more than 1%.")
        valid = stop < entry < target if side == "LONG" else target < entry < stop
        if not valid:
            raise ValueError(f"Invalid {side} levels: check entry, stop and target ordering.")
        distance = abs(entry - stop)
        with self._connect() as db:
            open_count = db.execute(
                "SELECT COUNT(*) FROM paper_positions WHERE status='OPEN'"
            ).fetchone()[0]
            if open_count >= 5:
                raise ValueError("Maximum of 5 simultaneous paper positions reached.")
            if db.execute(
                "SELECT 1 FROM paper_positions WHERE symbol=? AND status='OPEN'",
                (symbol,),
            ).fetchone():
                raise ValueError(f"There is already an open paper position for {symbol}.")
            equity = self.initial_equity + self._realized_pnl(db)
            risk_cash = equity * risk_fraction
            quantity = risk_cash / distance
            opened = datetime.now(timezone.utc).isoformat()
            cursor = db.execute(
                """
                INSERT INTO paper_positions
                (symbol,asset_class,timeframe,side,quantity,entry,stop,target,risk_cash,fees,status,opened_at,notes)
                VALUES (?,?,?,?,?,?,?,?,?,?, 'OPEN', ?,?)
                """,
                (
                    symbol, asset_class, timeframe, side, quantity,
                    float(entry), float(stop), float(target), risk_cash,
                    float(fees), opened, notes.strip(),
                ),
            )
            trade_id = cursor.lastrowid
        return self.get_trade(int(trade_id))

    def get_trade(self, trade_id: int) -> dict[str, Any]:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM paper_positions WHERE id=?", (trade_id,)).fetchone()
            if row is None:
                raise ValueError("Paper position not found.")
            return dict(row)

    def close_trade(self, trade_id: int, exit_price: float, extra_fees: float = 0.0) -> dict[str, Any]:
        if exit_price <= 0 or extra_fees < 0:
            raise ValueError("Exit price must be positive and fees cannot be negative.")
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM paper_positions WHERE id=? AND status='OPEN'", (trade_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Open paper position not found.")
            direction = 1.0 if row["side"] == "LONG" else -1.0
            gross = (float(exit_price) - row["entry"]) * row["quantity"] * direction
            net = gross - row["fees"] - float(extra_fees)
            closed = datetime.now(timezone.utc).isoformat()
            db.execute(
                """
                UPDATE paper_positions
                SET exit_price=?, pnl=?, fees=fees+?, status='CLOSED', closed_at=?
                WHERE id=? AND status='OPEN'
                """,
                (float(exit_price), net, float(extra_fees), closed, trade_id),
            )
        return self.get_trade(trade_id)

    def mark_price(self, symbol: str, price: float) -> list[dict[str, Any]]:
        """Close paper positions when the latest observed quote reaches stop or target."""
        canonical = symbol.strip().upper().replace("/", "").replace("-", "")
        if not canonical or price <= 0:
            return []
        closed_ids = []
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT * FROM paper_positions WHERE REPLACE(REPLACE(UPPER(symbol), '/', ''), '-', '')=? AND status='OPEN'",
                (canonical,),
            ).fetchall()
            for row in rows:
                stop_hit = price <= row["stop"] if row["side"] == "LONG" else price >= row["stop"]
                target_hit = price >= row["target"] if row["side"] == "LONG" else price <= row["target"]
                if stop_hit or target_hit:
                    # Conservative assumption: stop wins when both levels are crossed.
                    stop_first = stop_hit
                    exit_price = row["stop"] if stop_first else row["target"]
                    direction = 1.0 if row["side"] == "LONG" else -1.0
                    gross = (float(exit_price) - row["entry"]) * row["quantity"] * direction
                    net = gross - row["fees"]
                    db.execute(
                        """UPDATE paper_positions
                           SET exit_price=?, pnl=?, status='CLOSED', closed_at=?
                           WHERE id=? AND status='OPEN'""",
                        (float(exit_price), net, datetime.now(timezone.utc).isoformat(), row["id"]),
                    )
                    closed_ids.append(int(row["id"]))
        return [self.get_trade(trade_id) for trade_id in closed_ids]

    def list_trades(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            if status:
                rows = db.execute(
                    "SELECT * FROM paper_positions WHERE status=? ORDER BY id DESC",
                    (status.upper(),),
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM paper_positions ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def metrics(self) -> dict[str, Any]:
        trades = self.list_trades("CLOSED")
        pnls = [float(row["pnl"] or 0.0) for row in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        equity = self.initial_equity
        peak = equity
        max_drawdown = 0.0
        # Replay chronologically to measure realized-equity drawdown.
        for row in sorted(trades, key=lambda x: (x["closed_at"] or "", x["id"])):
            equity += float(row["pnl"] or 0.0)
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
        return {
            "initial_equity": self.initial_equity,
            "equity": self.equity(),
            "open": len(self.list_trades("OPEN")),
            "closed": len(trades),
            "wins": len(wins),
            "losses": len(losses),
            "win_rate_pct": (len(wins) / len(trades) * 100.0) if trades else None,
            "profit_factor": (gross_profit / gross_loss) if gross_loss else (float("inf") if gross_profit else None),
            "net_pnl": sum(pnls),
            "max_drawdown_cash": max_drawdown,
        }
