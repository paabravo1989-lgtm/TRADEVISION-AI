from .config import Settings
from .client import CoinMarketCapClient
from .normalize import normalize
from .storage import SnapshotStore

class DerivativesService:
    def __init__(self, settings=None):
        self.settings = settings or Settings()
        self.client = CoinMarketCapClient(self.settings.api_key, self.settings.base_url, self.settings.timeout, self.settings.cache_ttl)
        self.store = SnapshotStore(self.settings.database)
    def refresh_symbol(self, symbol):
        payload = self.client.derivatives_by_coin(symbol)
        rows = normalize(payload, symbol)
        saved = self.store.save(rows)
        return {"symbol": symbol.upper(), "received": len(rows), "saved": saved, "rows": rows}
    def refresh_universe(self):
        return [self.refresh_symbol(s) for s in self.settings.symbols]
