"""Defensive parser: missing source fields remain None, never fabricated as zero."""
from datetime import datetime, timezone

def number(obj, *keys):
    for key in keys:
        value = obj.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None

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
        exchange_name = exchange if isinstance(exchange, str) else exchange.get("name", "")
        quote = item.get("quote") or {}
        if isinstance(quote, dict) and isinstance(quote.get("USD"), dict):
            quote = quote["USD"]
        result.append({
            "symbol": symbol.upper(),
            "exchange": exchange_name,
            "market_pair": str(item.get("market_pair") or item.get("symbol") or ""),
            "category": str(item.get("category") or ""),
            "price": number(item, "price") if number(item, "price") is not None else number(quote, "price"),
            "volume_24h_usd": number(item, "volume_24h", "volume_24h_usd") if number(item, "volume_24h", "volume_24h_usd") is not None else number(quote, "volume_24h"),
            "open_interest_usd": number(item, "open_interest", "open_interest_usd"),
            "funding_rate": number(item, "funding_rate"),
            "funding_interval_hours": number(item, "funding_interval_hours"),
            "source_updated_at": item.get("last_updated") or item.get("updated_at"),
            "captured_at": captured,
            "raw": item
        })
    return result
