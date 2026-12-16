"""Auditable local paper-trading book. Never sends orders to a broker."""
from __future__ import annotations

import math
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class PaperTradeError(ValueError):
    pass


class PaperTradeBook:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.getenv("TV_PAPER_DB", "data/paper_trades.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS paper_positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('LONG','SHORT')),
                    quantity REAL NOT NULL,
                    entry REAL NOT NULL,
                    stop REAL NOT NULL,
                    target REAL NOT NULL,
                    opened_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    exit_price REAL,
                    pnl REAL,
                    fees REAL NOT NULL DEFAULT 0,
                    close_reason TEXT,
                    closed_at TEXT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_paper_symbol_status ON paper_positions(symbol,status)")

    def _connect(self):
        return sqlite3.connect(self.path)

    @staticmethod
    def _positive(value, name):
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise PaperTradeError(f"{name} debe ser numérico.") from exc
        if not math.isfinite(number) or number <= 0:
            raise PaperTradeError(f"{name} debe ser un número positivo y finito.")
        return number

    def open_position(
        self, symbol: str, timeframe: str, side: str, entry: float, stop: float,
        target: float, equity: float = 10_000.0, risk_fraction: float = 0.01,
        fee_rate: float = 0.001, slippage: float = 0.0005
    ) -> dict:
        symbol, timeframe, side = str(symbol).strip().upper(), str(timeframe).strip(), str(side).upper()
        if not symbol or not timeframe:
            raise PaperTradeError("Activo y temporalidad son obligatorios.")
        if side not in ("LONG", "SHORT"):
            raise PaperTradeError("La dirección debe ser LONG o SHORT.")
        entry, stop, target = (self._positive(v, n) for v, n in (
            (entry, "Entrada"), (stop, "Stop"), (target, "Objetivo")
        ))
        equity = self._positive(equity, "Capital")
        risk_fraction, fee_rate, slippage = float(risk_fraction), float(fee_rate), float(slippage)
        if not math.isfinite(risk_fraction) or not 0 < risk_fraction <= 0.01:
            raise PaperTradeError("El riesgo por operación debe estar entre 0 y 1%.")
        if not math.isfinite(fee_rate) or fee_rate < 0 or not math.isfinite(slippage) or not 0 <= slippage < 0.1:
            raise PaperTradeError("Comisión o slippage inválidos.")
        if side == "LONG" and not stop < entry < target:
            raise PaperTradeError("LONG requiere Stop < Entrada < Objetivo.")
        if side == "SHORT" and not target < entry < stop:
            raise PaperTradeError("SHORT requiere Objetivo < Entrada < Stop.")

        fill = entry * (1 + slippage if side == "LONG" else 1 - slippage)
        quantity = equity * risk_fraction / abs(entry - stop)
        entry_fee = fill * quantity * fee_rate
        with self._connect() as db:
            exists = db.execute(
                "SELECT 1 FROM paper_positions WHERE symbol=? AND timeframe=? AND status='OPEN'",
                (symbol, timeframe)
            ).fetchone()
            if exists:
                raise PaperTradeError("Ya existe una operación abierta para ese activo y temporalidad.")
            cur = db.execute("""
                INSERT INTO paper_positions
                (symbol,timeframe,side,quantity,entry,stop,target,opened_at,fees)
                VALUES(?,?,?,?,?,?,?,?,?)
            """, (symbol,timeframe,side,quantity,fill,stop,target,datetime.now(timezone.utc).isoformat(),entry_fee))
            trade_id = cur.lastrowid
        return {"id":trade_id,"symbol":symbol,"side":side,"quantity":quantity,
                "entry":fill,"stop":stop,"target":target,"risk_cash":equity*risk_fraction,
                "entry_fee":entry_fee,"status":"OPEN"}

    def close_manually(self, trade_id: int, exit_price: float, fee_rate: float = 0.001,
                       slippage: float = 0.0005) -> dict:
        exit_price = self._positive(exit_price, "Precio de cierre")
        fee_rate, slippage = float(fee_rate), float(slippage)
        if not math.isfinite(fee_rate) or fee_rate < 0 or not math.isfinite(slippage) or not 0 <= slippage < 0.1:
            raise PaperTradeError("Comisión o slippage inválidos.")
        with self._connect() as db:
            row = db.execute("SELECT * FROM paper_positions WHERE id=? AND status='OPEN'", (trade_id,)).fetchone()
            if not row:
                raise PaperTradeError("No se encontró una operación abierta con ese ID.")
            cols = [x[1] for x in db.execute("PRAGMA table_info(paper_positions)").fetchall()]
            p = dict(zip(cols,row))
            long_side = p["side"] == "LONG"
            fill = exit_price * (1 - slippage if long_side else 1 + slippage)
            direction = 1 if long_side else -1
            exit_fee = fill * p["quantity"] * fee_rate
            fees = p["fees"] + exit_fee
            pnl = direction * p["quantity"] * (fill-p["entry"]) - fees
            closed_at = datetime.now(timezone.utc).isoformat()
            db.execute("""
                UPDATE paper_positions SET status='CLOSED',exit_price=?,pnl=?,fees=?,
                close_reason='MANUAL',closed_at=? WHERE id=?
            """, (fill,pnl,fees,closed_at,trade_id))
        return {"id":trade_id,"exit_price":fill,"pnl":pnl,"fees":fees,"status":"CLOSED"}

    def positions(self, status: str | None = None) -> list[dict]:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            if status:
                rows = db.execute(
                    "SELECT * FROM paper_positions WHERE status=? ORDER BY id DESC",(status.upper(),)
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM paper_positions ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def metrics(self) -> dict:
        closed = self.positions("CLOSED")
        pnls = [float(p["pnl"] or 0) for p in sorted(closed,key=lambda x:x["id"])]
        wins, losses = [p for p in pnls if p > 0], [p for p in pnls if p < 0]
        equity = peak = drawdown = 0.0
        for pnl in pnls:
            equity += pnl
            peak = max(peak,equity)
            drawdown = max(drawdown,peak-equity)
        gross_loss = abs(sum(losses))
        return {
            "closed":len(closed),"open":len(self.positions("OPEN")),
            "win_rate_pct":len(wins)/len(closed)*100 if closed else None,
            "profit_factor":sum(wins)/gross_loss if gross_loss else (float("inf") if wins else None),
            "net_pnl":sum(pnls),"max_drawdown_cash":drawdown,
            "wins":len(wins),"losses":len(losses)
        }
