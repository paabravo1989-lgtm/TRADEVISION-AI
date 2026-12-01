from __future__ import annotations
import math
import pandas as pd

def backtest_futures_signals(
    frame: pd.DataFrame,
    initial_equity: float = 10_000.0,
    risk_fraction: float = 0.01,
    leverage: float = 2.0,
    max_leverage: float = 5.0,
    fee_rate: float = 0.0005,
    slippage: float = 0.0003,
    stop_atr: float = 1.5,
    target_atr: float = 2.5,
    maintenance_margin_rate: float = 0.005,
) -> dict:
    """Conservative single-position linear-perpetual simulation.

    Required columns: open, high, low, close, atr, signal (LONG/SHORT/WAIT).
    Signal at bar close is executed at the next bar open. If stop and target
    are both touched in one candle, stop is assumed first. A nonzero
    funding_rate column is charged at that bar close (provide rates only at
    actual funding timestamps). Liquidation is a simplified maintenance
    margin proxy, not an exchange liquidation engine.
    """
    required = {"open", "high", "low", "close", "atr", "signal"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing futures backtest columns: {sorted(missing)}")
    if initial_equity <= 0 or not 0 < risk_fraction <= 0.01:
        raise ValueError("Risk must be positive and no more than 1% per trade")
    if not 1 <= leverage <= max_leverage or max_leverage > 5:
        raise ValueError("Leverage must be between 1x and 5x")
    if min(fee_rate, slippage, maintenance_margin_rate) < 0 or stop_atr <= 0 or target_atr <= 0:
        raise ValueError("Invalid costs or ATR multipliers")
    df = frame.copy().sort_index()
    if "funding_rate" not in df:
        df["funding_rate"] = 0.0
    equity = float(initial_equity)
    position = None
    trades, equity_curve, events = [], [equity], []
    pending_signal = "WAIT"

    def close_position(exit_price: float, reason: str, timestamp):
        nonlocal equity, position
        if position is None:
            return
        direction = position["direction"]
        qty = position["qty"]
        exit_fill = exit_price * (1 - slippage if direction == 1 else 1 + slippage)
        gross = direction * qty * (exit_fill - position["entry"])
        exit_fee = abs(qty * exit_fill) * fee_rate
        net = gross - exit_fee - position["entry_fee"] - position["funding"]
        equity += gross - exit_fee
        # Entry fee and funding were debited as they occurred; avoid double charge.
        trade_net = net
        trades.append({
            "side": "LONG" if direction == 1 else "SHORT",
            "entry_time": str(position["entry_time"]), "exit_time": str(timestamp),
            "entry": position["entry"], "exit": exit_fill, "qty": qty,
            "gross_pnl": gross, "fees": position["entry_fee"] + exit_fee,
            "funding": position["funding"], "net_pnl": trade_net,
            "return_on_equity_pct": trade_net / position["equity_at_entry"] * 100,
            "exit_reason": reason,
        })
        position = None

    for i in range(1, len(df)):
        row = df.iloc[i]
        ts = df.index[i]
        # Execute prior candle's close signal at this candle's open.
        if position is not None:
            desired = pending_signal
            if desired in ("LONG", "SHORT") and desired != ("LONG" if position["direction"] == 1 else "SHORT"):
                close_position(float(row.open), "SIGNAL_REVERSAL", ts)
        if position is None and pending_signal in ("LONG", "SHORT"):
            direction = 1 if pending_signal == "LONG" else -1
            raw_entry = float(row.open)
            entry = raw_entry * (1 + slippage if direction == 1 else 1 - slippage)
            atr = float(df.iloc[i-1].atr)
            if not math.isfinite(atr) or atr <= 0 or entry <= 0:
                pending_signal = str(row.signal).upper()
                continue
            stop_distance = atr * stop_atr
            risk_cash = equity * risk_fraction
            qty_risk = risk_cash / stop_distance
            qty_leverage = equity * leverage / entry
            qty = min(qty_risk, qty_leverage)
            if qty <= 0:
                pending_signal = str(row.signal).upper()
                continue
            entry_fee = qty * entry * fee_rate
            if entry_fee >= equity:
                pending_signal = str(row.signal).upper()
                continue
            equity -= entry_fee
            position = {
                "direction": direction, "qty": qty, "entry": entry,
                "entry_time": ts, "entry_fee": entry_fee, "funding": 0.0,
                "equity_at_entry": equity + entry_fee,
                "stop": entry - direction * stop_distance,
                "target": entry + direction * atr * target_atr,
                "margin": qty * entry / leverage,
            }
        pending_signal = str(row.signal).upper()
        if pending_signal not in ("LONG", "SHORT"):
            pending_signal = "WAIT"

        if position is not None:
            direction = position["direction"]
            high, low = float(row.high), float(row.low)
            stop_hit = low <= position["stop"] if direction == 1 else high >= position["stop"]
            target_hit = high >= position["target"] if direction == 1 else low <= position["target"]
            # Conservative ordering: stop wins when both levels are touched.
            if stop_hit:
                close_position(position["stop"], "STOP", ts)
            elif target_hit:
                close_position(position["target"], "TARGET", ts)
            else:
                funding = float(row.funding_rate)
                if funding:
                    mark = float(row.close)
                    payment = position["direction"] * position["qty"] * mark * funding
                    equity -= payment
                    position["funding"] += payment
                unrealized = direction * position["qty"] * (float(row.close) - position["entry"])
                maintenance = position["qty"] * float(row.close) * maintenance_margin_rate
                if position["margin"] + unrealized <= maintenance:
                    # Approximate liquidation at close; actual exchange rules differ.
                    close_position(float(row.close), "LIQUIDATION_PROXY", ts)
        equity_curve.append(equity + (position["direction"] * position["qty"] * (float(row.close)-position["entry"]) if position else 0.0))
    if position is not None:
        close_position(float(df.close.iloc[-1]), "END_OF_TEST", df.index[-1])
        equity_curve.append(equity)
    return {"initial_equity": initial_equity, "final_equity": equity,
            "net_return_pct": (equity / initial_equity - 1) * 100,
            "trades": trades, "trade_count": len(trades),
            "equity_curve": equity_curve,
            "warning": "Research simulator only. Liquidation is a proxy; funding timestamps, contract specs, margin tiers and exchange fees must be modeled per venue."}
