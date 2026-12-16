"""Normalize CoinMarketCap v5 derivatives market-pairs responses.

Missing source values remain None; raw source records are retained for audit.
"""
from datetime import datetime, timezone


def number(obj, *keys):
    if not isinstance(obj, dict):
        return None
    for key in keys:
        value = obj.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None


def _first_dict(value):
    if isinstance(value, list):
        return next((item for item in value if isinstance(item, dict)), {})
    return value if isinstance(value, dict) else {}


def normalize(payload, symbol):
    data = payload.get("data") or []
    if isinstance(data, dict):
        data = data.get("market_pairs") or data.get("data") or []
    if not isinstance(data, list):
        return []

    captured = datetime.now(timezone.utc).isoformat()
    result = []
    for item in data:
        if not isinstance(item, dict):
            continue

        exchange = item.get("exchange") or {}
        if isinstance(exchange, dict):
            exchange_name = exchange.get("exchange_name") or exchange.get("name") or ""
        elif isinstance(exchange, str):
            exchange_name = exchange
        else:
            exchange_name = ""

        reported_quote = _first_dict(item.get("exchange_reported_quotes"))
        quote = _first_dict(item.get("quotes"))
        if not quote:
            quote = _first_dict(item.get("quote"))
        if isinstance(quote.get("USD"), dict):
            quote = quote["USD"]

        price = number(quote, "price")
        if price is None:
            price = number(reported_quote, "price")
        if price is None:
            price = number(item, "price")

        volume = number(quote, "volume_24h", "volume_24h_usd")
        if volume is None:
            volume = number(reported_quote, "volume_24h_quote", "volume_24h")
        if volume is None:
            volume = number(item, "volume_24h", "volume_24h_usd")

        open_interest = number(quote, "open_interest", "open_interest_usd")
        if open_interest is None:
            open_interest = number(reported_quote, "open_interest")
        if open_interest is None:
            open_interest = number(item, "open_interest", "open_interest_usd")

        funding_rate = number(reported_quote, "funding_rate")
        if funding_rate is None:
            funding_rate = number(item, "funding_rate")

        updated_at = (
            quote.get("last_updated")
            or reported_quote.get("last_updated")
            or item.get("last_updated")
            or item.get("updated_at")
        )

        result.append({
            "symbol": symbol.upper(),
            "exchange": exchange_name,
            "market_pair": str(
                item.get("market_pair_symbol")
                or item.get("market_pair")
                or item.get("symbol")
                or ""
            ),
            "category": str(item.get("category") or ""),
            "price": price,
            "volume_24h_usd": volume,
            "open_interest_usd": open_interest,
            "funding_rate": funding_rate,
            "funding_interval_hours": number(item, "funding_interval_hours"),
            "source_updated_at": updated_at,
            "captured_at": captured,
            "raw": item,
        })
    return result
