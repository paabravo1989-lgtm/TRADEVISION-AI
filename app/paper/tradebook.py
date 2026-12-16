"""Persistent, auditable paper-trading ledger. No broker or live orders are used."""
from __future__ import annotations

import math
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(os.getenv("TV_PAPER_DB_PATH", "data/tradevision_paper.sqlite3"))


def _canonical_symbol(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value).upper())


def _utc_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif hasattr(value, "to_pydatetime"):
        result = value.to_pydatetime()
    else:
        raw = str(value).strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        result = datetime.fromisoformat(raw)
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


class PaperTradeBook:
    """SQLite ledger for simulated positions with auditable exit reasons."""

    def __init__(self, path: str | Path | None = None, initial_equity: float = 10_000.0):
        self.path = Path(path) if path else DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initial_equity = self._positive(initial_equity, "Initial equity")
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
                    notes TEXT NOT NULL DEFAULT '',
                    exit_reason TEXT,
                    last_checked_bar TEXT
                )
                """
            )
            # Migrate databases created by previous TradeVision versions.
            columns = {row[1] for row in db.execute("PRAGMA table_info(paper_positions)")}
            # Upgrade tables created by both previous local paper-book implementations.
            if "asset_class" not in columns:
                db.execute(
                    "ALTER TABLE paper_positions ADD COLUMN asset_class TEXT NOT NULL DEFAULT 'CRYPTO'"
                )
                db.execute(
                    """
                    UPDATE paper_positions
                    SET asset_class = CASE
                        WHEN upper(symbol) LIKE '%USDT' OR symbol LIKE '%/%' THEN 'CRYPTO'
                        ELSE 'STOCK'
                    END
                    """
                )
            if "risk_cash" not in columns:
                db.execute("ALTER TABLE paper_positions ADD COLUMN risk_cash REAL NOT NULL DEFAULT 0")
            if "notes" not in columns:
                db.execute("ALTER TABLE paper_positions ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
            if "exit_reason" not in columns:
                db.execute("ALTER TABLE paper_positions ADD COLUMN exit_reason TEXT")
                if "close_reason" in columns:
                    db.execute(
                        """
                        UPDATE paper_positions
                        SET exit_reason = CASE
                            WHEN close_reason IN ('STOP','TARGET','MANUAL') THEN close_reason
                            ELSE NULL
                        END
                        """
                    )
            if "last_checked_bar" not in columns:
                db.execute("ALTER TABLE paper_positions ADD COLUMN last_checked_bar TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_paper_status ON paper_positions(status)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_paper_symbol ON paper_positions(symbol)")

    def _connect(self):
        return sqlite3.connect(self.path, timeout=30)

    @staticmethod
    def _positive(value: Any, name: str) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be numeric.") from exc
        if not math.isfinite(number) or number <= 0:
            raise ValueError(f"{name} must be finite and greater than zero.")
        return number

    @staticmethod
    def _nonnegative(value: Any, name: str) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be numeric.") from exc
        if not math.isfinite(number) or number < 0:
            raise ValueError(f"{name} must be finite and cannot be negative.")
        return number

    @staticmethod
    def _realized_pnl(db) -> float:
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
        symbol = str(symbol).strip().upper()
        asset_class = str(asset_class).strip().upper()
        timeframe = str(timeframe).strip().lower()
        side = str(side).strip().upper()
        if not symbol or not _canonical_symbol(symbol):
            raise ValueError("Symbol is required.")
        if not asset_class or not timeframe:
            raise ValueError("Asset class and timeframe are required.")
        if side not in {"LONG", "SHORT"}:
            raise ValueError("Side must be LONG or SHORT.")
        entry = self._positive(entry, "Entry")
        stop = self._positive(stop, "Stop")
        target = self._positive(target, "Target")
        fees = self._nonnegative(fees, "Fees")
        try:
            risk_fraction = float(risk_fraction)
        except (TypeError, ValueError) as exc:
            raise ValueError("Risk fraction must be numeric.") from exc
        if not math.isfinite(risk_fraction) or not 0 < risk_fraction <= 0.01:
            raise ValueError("Risk per trade must be greater than 0 and no more than 1%.")
        valid = stop < entry < target if side == "LONG" else target < entry < stop
        if not valid:
            raise ValueError(f"Invalid {side} levels: check entry, stop and target ordering.")

        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            open_count = db.execute(
                "SELECT COUNT(*) FROM paper_positions WHERE status='OPEN'"
            ).fetchone()[0]
            if open_count >= 5:
                raise ValueError("Maximum of 5 simultaneous paper positions reached.")
            rows = db.execute(
                "SELECT symbol FROM paper_positions WHERE status='OPEN'"
            ).fetchall()
            if any(_canonical_symbol(row[0]) == _canonical_symbol(symbol) for row in rows):
                raise ValueError(f"There is already an open paper position for {symbol}.")
            equity = self.initial_equity + self._realized_pnl(db)
            risk_cash = equity * risk_fraction
            quantity = risk_cash / abs(entry - stop)
            opened = datetime.now(timezone.utc).isoformat()
            cursor = db.execute(
                """
                INSERT INTO paper_positions
                (symbol,asset_class,timeframe,side,quantity,entry,stop,target,
                 risk_cash,fees,status,opened_at,notes)
                VALUES (?,?,?,?,?,?,?,?,?,?, 'OPEN', ?,?)
                """,
                (
                    symbol, asset_class, timeframe, side, quantity, entry, stop,
                    target, risk_cash, fees, opened, str(notes or "").strip(),
                ),
            )
            trade_id = int(cursor.lastrowid)
        return self.get_trade(trade_id)

    def get_trade(self, trade_id: int) -> dict[str, Any]:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM paper_positions WHERE id=?", (int(trade_id),)
            ).fetchone()
            if row is None:
                raise ValueError("Paper position not found.")
            return dict(row)

    def close_trade(
        self,
        trade_id: int,
        exit_price: float,
        extra_fees: float = 0.0,
        exit_reason: str = "MANUAL",
    ) -> dict[str, Any]:
        exit_price = self._positive(exit_price, "Exit price")
        extra_fees = self._nonnegative(extra_fees, "Extra fees")
        exit_reason = str(exit_reason).strip().upper()
        if exit_reason not in {"STOP", "TARGET", "MANUAL"}:
            raise ValueError("Exit reason must be STOP, TARGET or MANUAL.")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM paper_positions WHERE id=? AND status='OPEN'",
                (int(trade_id),),
            ).fetchone()
            if row is None:
                raise ValueError("Open paper position not found.")
            direction = 1.0 if row["side"] == "LONG" else -1.0
            total_fees = float(row["fees"]) + extra_fees
            net = (exit_price - float(row["entry"])) * float(row["quantity"]) * direction - total_fees
            closed = datetime.now(timezone.utc).isoformat()
            db.execute(
                """
                UPDATE paper_positions
                SET exit_price=?, pnl=?, fees=?, status='CLOSED', closed_at=?, exit_reason=?
                WHERE id=? AND status='OPEN'
                """,
                (exit_price, net, total_fees, closed, exit_reason, int(trade_id)),
            )
        return self.get_trade(int(trade_id))

    def mark_price(
        self,
        symbol: str,
        price: float,
        extra_exit_fee_rate: float = 0.0,
    ) -> list[dict[str, Any]]:
        """Compatibility quote monitor; OHLC evaluation is preferred."""
        canonical = _canonical_symbol(symbol)
        if not canonical:
            return []
        price = self._positive(price, "Observed price")
        fee_rate = self._nonnegative(extra_exit_fee_rate, "Exit fee rate")
        closed: list[dict[str, Any]] = []
        for row in self.list_trades("OPEN"):
            if _canonical_symbol(row["symbol"]) != canonical:
                continue
            is_long = row["side"] == "LONG"
            stop_hit = price <= row["stop"] if is_long else price >= row["stop"]
            target_hit = price >= row["target"] if is_long else price <= row["target"]
            if not stop_hit and not target_hit:
                continue
            reason = "STOP" if stop_hit else "TARGET"
            trigger = float(row["stop"] if stop_hit else row["target"])
            exit_fee = trigger * float(row["quantity"]) * fee_rate
            closed.append(self.close_trade(row["id"], trigger, exit_fee, reason))
        return closed

    def evaluate_bar(
        self,
        *,
        symbol: str,
        timeframe: str,
        open_price: float,
        high_price: float,
        low_price: float,
        close_price: float,
        bar_timestamp: Any,
        fee_rate: float = 0.001,
        slippage: float = 0.0005,
    ) -> list[dict[str, Any]]:
        """Evaluate one live OHLC candle; stop wins ambiguous same-candle touches.

        Opening gaps are filled at the opening price (plus adverse slippage), not
        optimistically at the requested stop/target. Candles that started before
        a trade was opened are ignored to avoid using pre-entry price extremes.
        """
        symbol = str(symbol).strip().upper()
        timeframe = str(timeframe).strip().lower()
        if not symbol or not timeframe:
            raise ValueError("Symbol and timeframe are required.")
        op = self._positive(open_price, "Bar open")
        hi = self._positive(high_price, "Bar high")
        lo = self._positive(low_price, "Bar low")
        cl = self._positive(close_price, "Bar close")
        if hi < max(op, cl) or lo > min(op, cl) or hi < lo:
            raise ValueError("Invalid OHLC candle: high/low do not contain open and close.")
        fee_rate = self._nonnegative(fee_rate, "Fee rate")
        slippage = self._nonnegative(slippage, "Slippage")
        if slippage >= 0.1:
            raise ValueError("Slippage must be less than 10%.")
        bar_time = _utc_datetime(bar_timestamp)
        bar_iso = bar_time.isoformat()
        canonical = _canonical_symbol(symbol)
        closed: list[dict[str, Any]] = []
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT * FROM paper_positions WHERE status='OPEN' AND lower(timeframe)=?",
                (timeframe,),
            ).fetchall()
            for row in rows:
                if _canonical_symbol(row["symbol"]) != canonical:
                    continue
                opened_at = _utc_datetime(row["opened_at"])
                if bar_time <= opened_at:
                    continue
                last_checked = row["last_checked_bar"]
                if last_checked and bar_time <= _utc_datetime(last_checked):
                    continue
                is_long = row["side"] == "LONG"
                stop_hit = lo <= float(row["stop"]) if is_long else hi >= float(row["stop"])
                target_hit = hi >= float(row["target"]) if is_long else lo <= float(row["target"])
                db.execute(
                    "UPDATE paper_positions SET last_checked_bar=? WHERE id=? AND status='OPEN'",
                    (bar_iso, row["id"]),
                )
                if not stop_hit and not target_hit:
                    continue

                reason = "STOP" if stop_hit else "TARGET"
                level = float(row["stop"] if stop_hit else row["target"])
                if reason == "STOP":
                    raw_fill = min(op, level) if is_long else max(op, level)
                else:
                    raw_fill = max(op, level) if is_long else min(op, level)
                fill = raw_fill * (1 - slippage if is_long else 1 + slippage)
                exit_fee = fill * float(row["quantity"]) * fee_rate
                total_fees = float(row["fees"]) + exit_fee
                direction = 1.0 if is_long else -1.0
                pnl = direction * (fill - float(row["entry"])) * float(row["quantity"]) - total_fees
                closed_at = datetime.now(timezone.utc).isoformat()
                db.execute(
                    """
                    UPDATE paper_positions
                    SET exit_price=?, pnl=?, fees=?, status='CLOSED',
                        closed_at=?, exit_reason=?
                    WHERE id=? AND status='OPEN'
                    """,
                    (fill, pnl, total_fees, closed_at, reason, row["id"]),
                )
                saved = db.execute(
                    "SELECT * FROM paper_positions WHERE id=?", (row["id"],)
                ).fetchone()
                closed.append(dict(saved))
        return closed

    def list_trades(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            if status:
                rows = db.execute(
                    "SELECT * FROM paper_positions WHERE status=? ORDER BY id DESC",
                    (status.upper(),),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM paper_positions ORDER BY id DESC"
                ).fetchall()
            return [dict(row) for row in rows]

    def metrics(self) -> dict[str, Any]:
        trades = self.list_trades("CLOSED")
        pnls = [float(row["pnl"] or 0.0) for row in trades]
        wins = [value for value in pnls if value > 0]
        losses = [value for value in pnls if value < 0]
        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        equity = self.initial_equity
        peak = equity
        max_drawdown = 0.0
        for row in sorted(trades, key=lambda item: (item["closed_at"] or "", item["id"])):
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
            "win_rate_pct": len(wins) / len(trades) * 100.0 if trades else None,
            "profit_factor": (
                gross_profit / gross_loss
                if gross_loss
                else (float("inf") if gross_profit else None)
            ),
            "net_pnl": sum(pnls),
            "max_drawdown_cash": max_drawdown,
        }
