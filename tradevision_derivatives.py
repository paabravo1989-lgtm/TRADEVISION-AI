"""TradeVision AI Derivatives Intelligence: isolated read-only MVP."""
from __future__ import annotations
import argparse, json, os, sqlite3, time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

class CMCError(RuntimeError):
    pass

@dataclass
class Market:
    symbol: str
    exchange: str = ""
    market_pair: str = ""
    category: str = ""
    price: float | None = None
    volume_24h_usd: float | None = None
    open_interest_usd: float | None = None
    funding_rate: float | None = None
    funding_interval_hours: float | None = None
    source_updated_at: str | None = None
    captured_at: str | None = None
    raw_json: str = "{}"

class CoinMarketCapClient:
    def __init__(self):
        self.key = os.getenv("CMC_PRO_API_KEY", "")
        self.base = os.getenv("CMC_BASE_URL", "https://pro-api.coinmarketcap.com").rstrip("/")
        self.timeout = float(os.getenv("CMC_TIMEOUT", "15"))
        self.ttl = int(os.getenv("CMC_CACHE_TTL", "60"))
        self.cache = {}
    def get(self, path: str, params: dict) -> dict:
        if not self.key:
            raise CMCError("Configura CMC_PRO_API_KEY en las variables de entorno.")
        query = urlencode({k:v for k,v in params.items() if v is not None})
        url = f"{self.base}{path}?{query}"
        now = time.time()
        if url in self.cache and now-self.cache[url][0] < self.ttl:
            return self.cache[url][1]
        req = Request(url, headers={"X-CMC_PRO_API_KEY":self.key,"Accept":"application/json","User-Agent":"TradeVision-Derivatives/0.1"})
        try:
            with urlopen(req, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as e:
            detail=e.read().decode("utf-8","replace")[:500]
            raise CMCError(f"CoinMarketCap HTTP {e.code}: {detail}") from e
        except (URLError, TimeoutError, json.JSONDecodeError) as e:
            raise CMCError(f"Error consultando CoinMarketCap: {e}") from e
        status=payload.get("status",{})
        if status.get("error_code",0):
            raise CMCError(f"CMC {status.get('error_code')}: {status.get('error_message')}")
        self.cache[url]=(now,payload)
        return payload
    def derivatives_by_coin(self,symbol):
        return self.get("/v5/cryptocurrency/derivatives/market-pairs/list/latest",{"crypto_symbol":symbol,"category":"perpetual","convert":"USD","limit":100})

def number(obj,*keys):
    for key in keys:
        try:
            if obj.get(key) is not None: return float(obj[key])
        except (TypeError,ValueError): pass
    return None

def normalize(payload,symbol):
    data=payload.get("data") or []
    if isinstance(data,dict): data=data.get("market_pairs") or data.get("data") or []
    result=[]
    for item in data if isinstance(data,list) else []:
        if not isinstance(item,dict): continue
        exchange=item.get("exchange") or {}
        exchange=exchange if isinstance(exchange,dict) else {"name":str(exchange)}
        quote=item.get("quote") or {}
        if isinstance(quote,dict) and isinstance(quote.get("USD"),dict): quote=quote["USD"]
        result.append(Market(
            symbol=symbol.upper(), exchange=exchange.get("name",""),
            market_pair=str(item.get("market_pair") or item.get("symbol") or ""),
            category=str(item.get("category") or ""),
            price=number(item,"price") if number(item,"price") is not None else number(quote,"price"),
            volume_24h_usd=number(item,"volume_24h") if number(item,"volume_24h") is not None else number(quote,"volume_24h"),
            open_interest_usd=number(item,"open_interest","open_interest_usd"),
            funding_rate=number(item,"funding_rate"),
            funding_interval_hours=number(item,"funding_interval_hours"),
            source_updated_at=item.get("last_updated") or item.get("updated_at"),
            captured_at=datetime.now(timezone.utc).isoformat(),
            raw_json=json.dumps(item,ensure_ascii=False)))
    return result

class Store:
    def __init__(self,path=None):
        self.path=path or os.getenv("DERIVATIVES_DB_PATH","data/derivatives.sqlite3")
        Path(self.path).parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS snapshots(
            id INTEGER PRIMARY KEY, captured_at TEXT NOT NULL, source_updated_at TEXT,
            symbol TEXT NOT NULL, exchange TEXT, market_pair TEXT, category TEXT,
            price REAL, volume_24h_usd REAL, open_interest_usd REAL, funding_rate REAL,
            funding_interval_hours REAL, raw_json TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_snap_symbol_time ON snapshots(symbol,captured_at)")
    def save(self,rows):
        with sqlite3.connect(self.path) as db:
            db.executemany("""INSERT INTO snapshots(captured_at,source_updated_at,symbol,exchange,market_pair,category,price,volume_24h_usd,open_interest_usd,funding_rate,funding_interval_hours,raw_json)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",[(r.captured_at,r.source_updated_at,r.symbol,r.exchange,r.market_pair,r.category,r.price,r.volume_24h_usd,r.open_interest_usd,r.funding_rate,r.funding_interval_hours,r.raw_json) for r in rows])
        return len(rows)
    def latest(self,symbol=None,limit=100):
        with sqlite3.connect(self.path) as db:
            db.row_factory=sqlite3.Row
            if symbol: rows=db.execute("SELECT * FROM snapshots WHERE symbol=? ORDER BY id DESC LIMIT ?",(symbol.upper(),limit))
            else: rows=db.execute("SELECT * FROM snapshots ORDER BY id DESC LIMIT ?",(limit,))
            return [dict(x) for x in rows]

def analyze(symbol,rows):
    if not rows: return {"symbol":symbol,"bias":"NEUTRAL","score":None,"coverage":0,"observations":[],"warnings":["No hay contratos disponibles."]}
    oi=[r.open_interest_usd for r in rows if r.open_interest_usd is not None]
    fr=[r.funding_rate for r in rows if r.funding_rate is not None]
    vol=[r.volume_24h_usd for r in rows if r.volume_24h_usd is not None]
    obs=[]; warn=[]
    if oi: obs.append(f"Open Interest reportado: ${sum(oi):,.0f} USD (solo campos disponibles).")
    else: warn.append("Open Interest no disponible.")
    if fr:
        avg=sum(fr)/len(fr)
        obs.append(f"Funding medio simple: {avg:.8f}; no ponderado y sujeto a convencion/unidad del proveedor.")
    else: warn.append("Funding Rate no disponible.")
    if vol: obs.append(f"Volumen 24h reportado: ${sum(vol):,.0f} USD.")
    else: warn.append("Volumen 24h no disponible.")
    coverage=sum(bool(x) for x in (oi,fr,vol))/3
    warn.append("Snapshot puntual: no permite inferir variaciones, divergencias ni una señal direccional.")
    return {"symbol":symbol,"bias":"NEUTRAL","score":None,"coverage":coverage,"observations":obs,"warnings":warn}

def refresh(symbol):
    client=CoinMarketCapClient()
    payload=client.derivatives_by_coin(symbol.upper())
    rows=normalize(payload,symbol)
    saved=Store().save(rows)
    return {"symbol":symbol.upper(),"received":len(rows),"saved":saved,"analysis":analyze(symbol.upper(),rows)}

def main():
    parser=argparse.ArgumentParser(description="TradeVision AI Derivatives Intelligence")
    parser.add_argument("--symbol",default="BTC")
    parser.add_argument("--universe",action="store_true")
    args=parser.parse_args()
    symbols=[x.strip().upper() for x in os.getenv("DERIVATIVES_SYMBOLS","BTC,ETH,BNB,SOL,XRP").split(",") if x.strip()] if args.universe else [args.symbol.upper()]
    try:
        result=[refresh(s) for s in symbols]
        print(json.dumps(result if args.universe else result[0],indent=2,ensure_ascii=False))
    except CMCError as e:
        raise SystemExit(str(e))

if __name__=="__main__": main()
