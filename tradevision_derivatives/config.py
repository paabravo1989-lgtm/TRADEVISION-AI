import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("CMC_PRO_API_KEY", "")
    base_url: str = os.getenv("CMC_BASE_URL", "https://pro-api.coinmarketcap.com")
    database: str = os.getenv("DERIVATIVES_DB_PATH", "data/derivatives.sqlite3")
    timeout: float = float(os.getenv("CMC_TIMEOUT", "15"))
    cache_ttl: int = int(os.getenv("CMC_CACHE_TTL", "60"))
    symbols: tuple = tuple(s.strip().upper() for s in os.getenv("DERIVATIVES_SYMBOLS", "BTC,ETH,BNB,SOL,XRP").split(",") if s.strip())
