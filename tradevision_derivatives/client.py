"""CoinMarketCap Pro HTTP client; credentials stay server-side."""
import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


class CMCError(RuntimeError):
    pass


class CoinMarketCapClient:
    def __init__(self, api_key, base_url="https://pro-api.coinmarketcap.com", timeout=60, cache_ttl=60):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self.cache = {}

    def get(self, path, params):
        if not self.api_key:
            raise CMCError("Configura CMC_PRO_API_KEY en el entorno del servidor.")
        query = urlencode({k: v for k, v in params.items() if v is not None})
        url = self.base_url + path + "?" + query
        now = time.time()
        hit = self.cache.get(url)
        if hit and now - hit[0] < self.cache_ttl:
            return hit[1]
        request = Request(
            url,
            headers={
                "X-CMC_PRO_API_KEY": self.api_key,
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            raise CMCError("CoinMarketCap HTTP {}: {}".format(exc.code, detail)) from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise CMCError("Error consultando CoinMarketCap: {}".format(exc)) from exc

        status = payload.get("status") or {}
        # CMC v5 may return error_code as the string "0"; treat it as success.
        error_code = status.get("error_code")
        if error_code not in (None, 0, "0", ""):
            raise CMCError(
                "CoinMarketCap {}: {}".format(
                    error_code, status.get("error_message") or "Error sin descripción"
                )
            )

        self.cache[url] = (now, payload)
        return payload

    def derivatives_by_coin(self, symbol, limit=100):
        return self.get(
            "/v5/cryptocurrency/derivatives/market-pairs/list/latest",
            {
                "crypto_symbol": symbol.upper(),
                "category": "perpetual",
                "convert": "USD",
                "limit": limit,
            },
        )

    def derivatives_by_exchange(self, exchange_id=None, limit=100):
        return self.get(
            "/v5/exchange/derivatives/market-pairs/list/latest",
            {"id": exchange_id, "convert": "USD", "limit": limit},
        )

    def exchanges(self, limit=100):
        return self.get("/v5/exchange/derivatives/list", {"convert": "USD", "limit": limit})
