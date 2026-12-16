"""Backward-compatible facade over the canonical paper tradebook."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.paper.tradebook import DEFAULT_DB, PaperTradeBook as _PaperTradeBook

PaperTradeError = ValueError


class PaperTradeBook(_PaperTradeBook):
    """Compatibility adapter; persistence and calculations live in tradebook.py."""

    def __init__(self, path: str | Path | None = None):
        super().__init__(
            path or os.getenv("TV_PAPER_DB", str(DEFAULT_DB)),
            initial_equity=10_000.0,
        )

    def open_position(
        self, symbol: str, timeframe: str, side: str, entry: float, stop: float,
        target: float, equity: float = 10_000.0, risk_fraction: float = 0.01,
        fee_rate: float = 0.001, slippage: float = 0.0005,
    ) -> dict[str, Any]:
        if not self.list_trades():
            self.initial_equity = self._positive(equity, "Capital")
        entry = self._positive(entry, "Entrada")
        fee_rate = self._nonnegative(fee_rate, "Comisión")
        slippage = self._nonnegative(slippage, "Slippage")
        if slippage >= 0.1:
            raise ValueError("Slippage must be less than 10%.")
        normalized_side = str(side).strip().upper()
        fill = entry * (1 + slippage if normalized_side == "LONG" else 1 - slippage)
        stop_value = self._positive(stop, "Stop")
        quantity = self.initial_equity * float(risk_fraction) / abs(entry - stop_value)
        entry_fee = fill * quantity * fee_rate
        asset_class = (
            "CRYPTO" if "/" in str(symbol) or str(symbol).upper().endswith("USDT")
            else "STOCK"
        )
        return self.open_trade(
            symbol=symbol, asset_class=asset_class, timeframe=timeframe,
            side=side, entry=fill, stop=stop, target=target,
            risk_fraction=risk_fraction, fees=entry_fee,
        )

    def close_manually(
        self, trade_id: int, exit_price: float,
        fee_rate: float = 0.001, slippage: float = 0.0005,
    ) -> dict[str, Any]:
        trade = self.get_trade(trade_id)
        exit_price = self._positive(exit_price, "Precio de cierre")
        fee_rate = self._nonnegative(fee_rate, "Comisión")
        slippage = self._nonnegative(slippage, "Slippage")
        if slippage >= 0.1:
            raise ValueError("Slippage must be less than 10%.")
        is_long = trade["side"] == "LONG"
        fill = exit_price * (1 - slippage if is_long else 1 + slippage)
        extra_fee = fill * float(trade["quantity"]) * fee_rate
        return self.close_trade(trade_id, fill, extra_fee, exit_reason="MANUAL")

    def evaluate_bar(
        self, symbol: str, high: float, low: float,
        fee_rate: float = 0.001, slippage: float = 0.0005,
    ) -> list[dict[str, Any]]:
        """Compatibility shim for older high/low callers."""
        high = self._positive(high, "Máximo de vela")
        low = self._positive(low, "Mínimo de vela")
        if high < low:
            raise ValueError("El máximo de vela no puede ser menor que el mínimo.")
        results: list[dict[str, Any]] = []
        bar_time = datetime.now(timezone.utc) + timedelta(seconds=1)
        canonical = "".join(ch for ch in symbol.upper() if ch.isalnum())
        for trade in self.list_trades("OPEN"):
            if "".join(ch for ch in trade["symbol"].upper() if ch.isalnum()) != canonical:
                continue
            opened_price = min(max(float(trade["entry"]), low), high)
            results.extend(super().evaluate_bar(
                symbol=trade["symbol"], timeframe=trade["timeframe"],
                open_price=opened_price, high_price=high, low_price=low,
                close_price=opened_price, bar_timestamp=bar_time,
                fee_rate=fee_rate, slippage=slippage,
            ))
        return results

    def positions(self, status: str | None = None) -> list[dict[str, Any]]:
        return self.list_trades(status)
