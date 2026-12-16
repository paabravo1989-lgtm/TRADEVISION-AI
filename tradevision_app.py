from __future__ import annotations
import os, sqlite3, math
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional
import numpy as np
import pandas as pd
import yfinance as yf
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent
DB=Path(os.getenv("TRADEVISION_DB_PATH", ROOT/"data"/"tradevision_paper.sqlite3"))
DB.parent.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="TradeVision AI",version="1.0.0")
app.mount("/static",StaticFiles(directory=str(ROOT/"static")),name="static")

def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row; return con

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS paper_trades(
        id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, asset_class TEXT NOT NULL,
        side TEXT NOT NULL, quantity REAL NOT NULL, entry REAL NOT NULL, stop REAL NOT NULL,
        target REAL NOT NULL, status TEXT NOT NULL DEFAULT 'OPEN', exit_price REAL,
        opened_at TEXT NOT NULL, closed_at TEXT, fees REAL NOT NULL DEFAULT 0,
        notes TEXT DEFAULT '')""")
init_db()

UNIVERSE=[
 {"symbol":"SPY","name":"S&P 500 ETF","class":"ETF"},
 {"symbol":"QQQ","name":"Nasdaq 100 ETF","class":"ETF"},
 {"symbol":"DIA","name":"Dow Jones ETF","class":"ETF"},
 {"symbol":"IWM","name":"Russell 2000 ETF","class":"ETF"},
 {"symbol":"NVDA","name":"NVIDIA","class":"STOCK"},
 {"symbol":"MSFT","name":"Microsoft","class":"STOCK"},
 {"symbol":"AAPL","name":"Apple","class":"STOCK"},
 {"symbol":"AMZN","name":"Amazon","class":"STOCK"},
 {"symbol":"META","name":"Meta Platforms","class":"STOCK"},
 {"symbol":"GOOGL","name":"Alphabet","class":"STOCK"},
 {"symbol":"TSLA","name":"Tesla","class":"STOCK"},
 {"symbol":"AMD","name":"AMD","class":"STOCK"},
 {"symbol":"BTC-USD","name":"Bitcoin","class":"CRYPTO"},
 {"symbol":"ETH-USD","name":"Ethereum","class":"CRYPTO"},
 {"symbol":"SOL-USD","name":"Solana","class":"CRYPTO"},
 {"symbol":"BNB-USD","name":"BNB","class":"CRYPTO"},
 {"symbol":"XRP-USD","name":"XRP","class":"CRYPTO"},
]
def history(symbol,period="1y",interval="1d"):
    try:
        d=yf.download(symbol,period=period,interval=interval,auto_adjust=True,progress=False,threads=False)
        if d is None or d.empty: raise ValueError("El proveedor no devolvió histórico.")
        if isinstance(d.columns,pd.MultiIndex): d.columns=d.columns.get_level_values(0)
        d=d.dropna()
        if len(d)<60: raise ValueError("Histórico insuficiente para EMA 50/200.")
        return d
    except Exception as e: raise HTTPException(502,f"Datos de mercado no disponibles para {symbol}: {e}")

def analyze(symbol):
    d=history(symbol)
    close=d["Close"].astype(float); volume=d["Volume"].astype(float) if "Volume" in d else pd.Series(index=d.index,dtype=float)
    ema20=close.ewm(span=20,adjust=False).mean(); ema50=close.ewm(span=50,adjust=False).mean(); ema200=close.ewm(span=200,adjust=False).mean()
    delta=close.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rs=gain/loss.replace(0,np.nan); rsi=100-(100/(1+rs))
    tr=pd.concat([(d["High"]-d["Low"]).abs(),(d["High"]-d["Close"].shift()).abs(),(d["Low"]-d["Close"].shift()).abs()],axis=1).max(axis=1)
    atr=tr.rolling(14).mean()
    last=float(close.iloc[-1]); e20=float(ema20.iloc[-1]); e50=float(ema50.iloc[-1]); e200=float(ema200.iloc[-1])
    rv=float(volume.iloc[-1]/volume.rolling(20).mean().iloc[-1]) if len(volume.dropna())>=20 and volume.rolling(20).mean().iloc[-1] else None
    r=float(rsi.iloc[-1]) if pd.notna(rsi.iloc[-1]) else 50.0
    a=float(atr.iloc[-1]) if pd.notna(atr.iloc[-1]) else last*.02
    trend="ALCISTA" if e50>e200 else "BAJISTA"
    points=0; reasons=[]
    if e50>e200: points+=35; reasons.append("EMA 50 por encima de EMA 200")
    else: points-=35; reasons.append("EMA 50 por debajo de EMA 200")
    if last>e20: points+=15; reasons.append("Precio por encima de EMA 20")
    else: points-=15; reasons.append("Precio por debajo de EMA 20")
    if 50<=r<=68: points+=20; reasons.append("RSI con momentum positivo sin sobrecompra extrema")
    elif r<35: points+=5; reasons.append("RSI bajo: posible rebote, requiere confirmación")
    elif r>70: points-=10; reasons.append("RSI elevado: riesgo de extensión")
    if rv is not None and rv>=1.5: points+=15; reasons.append("Volumen relativo superior a 1.5x")
    signal="LONG" if points>=55 else ("SHORT" if points<=-55 else "WAIT")
    stop=last-2*a if signal=="LONG" else last+2*a
    target=last+3*a if signal=="LONG" else last-3*a
    return {"symbol":symbol,"price":last,"change_pct":float((close.iloc[-1]/close.iloc[-2]-1)*100),
      "signal":signal,"score":int(max(0,min(100,50+points/2))),"trend":trend,"rsi":r,
      "ema20":e20,"ema50":e50,"ema200":e200,"atr":a,"relative_volume":rv,
      "suggested_entry":last,"suggested_stop":stop,"suggested_target":target,
      "risk_reward":1.5,"reasons":reasons,"bars":len(d),
      "updated_at":datetime.now(timezone.utc).isoformat(),
      "warning":"Señal técnica experimental en datos diarios; no es una predicción ni recomendación."}

class OpenTrade(BaseModel):
    symbol:str; asset_class:str="STOCK"; side:str="LONG"
    quantity:float=Field(gt=0); entry:float=Field(gt=0); stop:float=Field(gt=0); target:float=Field(gt=0)
    fees:float=Field(default=0,ge=0); notes:str=""
class CloseTrade(BaseModel):
    exit_price:float=Field(gt=0)

@app.get("/",response_class=HTMLResponse)
def home(): return (ROOT/"static"/"index.html").read_text(encoding="utf-8")
@app.get("/api/health")
def health(): return {"status":"ok","paper_trading":True,"database":str(DB)}
@app.get("/api/universe")
def universe(): return UNIVERSE
@app.get("/api/analyze/{symbol}")
def api_analyze(symbol:str): return analyze(symbol.upper())
@app.get("/api/market")
def market():
    out=[]
    for item in UNIVERSE:
        try:
            a=analyze(item["symbol"]); out.append({**item,**a})
        except Exception as e: out.append({**item,"signal":"NO_DATA","error":str(e)})
    return out
@app.post("/api/trades")
def open_trade(t:OpenTrade):
    if t.side not in ("LONG","SHORT"): raise HTTPException(400,"Side debe ser LONG o SHORT")
    if t.side=="LONG" and not (t.stop<t.entry<t.target): raise HTTPException(400,"LONG requiere Stop < Entrada < Objetivo")
    if t.side=="SHORT" and not (t.target<t.entry<t.stop): raise HTTPException(400,"SHORT requiere Objetivo < Entrada < Stop")
    with db() as c:
        cur=c.execute("""INSERT INTO paper_trades(symbol,asset_class,side,quantity,entry,stop,target,opened_at,fees,notes)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",(t.symbol.upper(),t.asset_class,t.side,t.quantity,t.entry,t.stop,t.target,datetime.now(timezone.utc).isoformat(),t.fees,t.notes))
        tid=cur.lastrowid
    return {"id":tid,"status":"OPEN"}
@app.post("/api/trades/{trade_id}/close")
def close_trade(trade_id:int,t:CloseTrade):
    with db() as c:
        row=c.execute("SELECT * FROM paper_trades WHERE id=? AND status='OPEN'",(trade_id,)).fetchone()
        if not row: raise HTTPException(404,"Operación abierta no encontrada")
        c.execute("UPDATE paper_trades SET status='CLOSED',exit_price=?,closed_at=? WHERE id=?",
                  (t.exit_price,datetime.now(timezone.utc).isoformat(),trade_id))
    return {"id":trade_id,"status":"CLOSED"}
@app.get("/api/trades")
def trades():
    with db() as c: rows=[dict(x) for x in c.execute("SELECT * FROM paper_trades ORDER BY id DESC").fetchall()]
    for r in rows:
        if r["status"]=="CLOSED":
            gross=(r["exit_price"]-r["entry"])*r["quantity"]*(1 if r["side"]=="LONG" else -1)
            r["pnl"]=gross-r["fees"]
        else: r["pnl"]=None
    return rows
@app.get("/api/metrics")
def metrics():
    ts=trades(); closed=[x for x in ts if x["status"]=="CLOSED"]; pnls=[x["pnl"] for x in closed]
    wins=[x for x in pnls if x>0]; losses=[x for x in pnls if x<0]
    gross_win=sum(wins); gross_loss=abs(sum(losses))
    equity=0; peak=0; maxdd=0
    for p in pnls:
        equity+=p; peak=max(peak,equity); maxdd=max(maxdd,peak-equity)
    return {"closed":len(closed),"open":sum(x["status"]=="OPEN" for x in ts),
      "win_rate":(len(wins)/len(closed)*100) if closed else None,
      "profit_factor":(gross_win/gross_loss) if gross_loss else (None if not wins else "∞"),
      "net_pnl":sum(pnls),"max_drawdown":maxdd,"wins":len(wins),"losses":len(losses)}


# Crypto Intelligence API: public Binance USD-M data and paper execution only.
from crypto_intelligence.api import build_crypto_router
crypto_router, crypto_engine = build_crypto_router()
app.include_router(crypto_router)


# Start the crypto scanner automatically in paper mode when the app starts.
import asyncio
@app.on_event("startup")
async def _start_crypto_paper_scanner():
    app.state.crypto_scanner_task = asyncio.create_task(crypto_engine.run())

@app.on_event("shutdown")
async def _stop_crypto_paper_scanner():
    crypto_engine.stop()
    await crypto_engine.close()
    task = getattr(app.state, "crypto_scanner_task", None)
    if task:
        task.cancel()
