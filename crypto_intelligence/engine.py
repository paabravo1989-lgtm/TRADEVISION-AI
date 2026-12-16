"""Async Binance USD-M scanner. Public market data and simulated paper execution only."""
import asyncio, datetime
import pandas as pd
import ccxt.async_support as ccxt
from .config import Config
from .strategy import signal
from .paper import PaperBroker

class CryptoEngine:
    def __init__(self,cfg=None):
        self.cfg=cfg or Config(); self.exchange=None; self.universe=[]; self.signals=[]; self.errors=[]; self.last_scan=None; self.running=False; self.task=None
        self.broker=PaperBroker(self.cfg.paper_equity,self.cfg.risk_per_trade,self.cfg.max_positions,self.cfg.max_aggregate_risk,self.cfg.max_daily_loss)
    async def connect(self):
        if self.exchange: return
        cls=getattr(ccxt,self.cfg.exchange_id)
        self.exchange=cls({"enableRateLimit":True,"options":{"defaultType":"future"}})
        await self.exchange.load_markets()
    async def close(self):
        self.stop()
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()
            try: await self.task
            except asyncio.CancelledError: pass
        self.task=None
        if self.exchange:
            await self.exchange.close()
            self.exchange=None
    def start(self):
        if self.task and not self.task.done(): return False
        self.task=asyncio.create_task(self.run()); return True
    async def select_universe(self):
        tickers=await self.exchange.fetch_tickers(); ranked=[]
        for sym,t in tickers.items():
            m=self.exchange.markets.get(sym,{})
            if m.get("active") and m.get("contract") and m.get("linear") is True and m.get("quote")==self.cfg.quote and (t.get("quoteVolume") or 0)>=self.cfg.min_quote_volume:
                ranked.append((sym,float(t["quoteVolume"])))
        self.universe=[s for s,v in sorted(ranked,key=lambda z:z[1],reverse=True)[:self.cfg.universe_size]]
        return self.universe
    async def _frames(self,sym):
        out={}
        for tf in ("15m","1h","4h"):
            raw=await self.exchange.fetch_ohlcv(sym,timeframe=tf,limit=260)
            out[tf]=pd.DataFrame(raw,columns=["timestamp","open","high","low","close","volume"]).iloc[:-1]
        return out
    async def scan_once(self):
        if not self.exchange: await self.connect()
        if not self.universe: await self.select_universe()
        held=[p.symbol for p in self.broker.positions if p.status=="OPEN"]
        symbols=list(dict.fromkeys(self.universe+held))
        sem=asyncio.Semaphore(5); found=[]; errors=[]
        async def inspect(sym):
            async with sem:
                try:
                    fs=await self._frames(sym)
                    if not fs["15m"].empty: self.broker.mark(sym,float(fs["15m"].close.iloc[-1]))
                    s=signal(sym,fs)
                    if s: found.append(s)
                except Exception as e: errors.append({"symbol":sym,"error":str(e)})
        await asyncio.gather(*(inspect(s) for s in symbols))
        self.signals=sorted(found,key=lambda x:x["score"],reverse=True); self.errors=errors
        for s in self.signals: self.broker.open(s)
        self.last_scan=datetime.datetime.now(datetime.timezone.utc).isoformat()
        return self.status()
    async def run(self):
        self.running=True
        try:
            while self.running:
                try: await self.scan_once()
                except Exception as e: self.errors=[{"error":str(e)}]
                if self.running: await asyncio.sleep(self.cfg.scan_seconds)
        finally: self.running=False
    def stop(self): self.running=False
    def status(self):
        return {"exchange":self.cfg.exchange_id,"market":"USD-M linear perpetual","running":self.running,
          "universe_count":len(self.universe),"universe":self.universe,"last_scan":self.last_scan,
          "signals":self.signals,"paper":self.broker.snapshot(),"errors":self.errors}
