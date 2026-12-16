import pandas as pd

def enrich(df):
    d=df.copy(); c=d.close.astype(float)
    for n in (20,50,200): d[f"ema{n}"]=c.ewm(span=n,adjust=False).mean()
    delta=c.diff(); up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); down=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    d["rsi"]=100-100/(1+up/down.replace(0,float("nan")))
    tr=pd.concat([(d.high-d.low).abs(),(d.high-c.shift()).abs(),(d.low-c.shift()).abs()],axis=1).max(axis=1)
    d["atr"]=tr.rolling(14).mean(); d["vol_ratio"]=d.volume/d.volume.rolling(20).mean()
    return d.dropna()

def signal(symbol,frames):
    if any(tf not in frames or len(frames[tf])<210 for tf in ("15m","1h","4h")): return None
    d={tf:enrich(frames[tf]) for tf in ("15m","1h","4h")}
    if any(x.empty for x in d.values()): return None
    x,y,z=(d[t].iloc[-1] for t in ("15m","1h","4h")); long=short=0; reasons=[]
    for tf,row in zip(("15m","1h","4h"),(x,y,z)):
        if row.ema50>row.ema200: long+=15; reasons.append(f"{tf}: EMA50 > EMA200")
        elif row.ema50<row.ema200: short+=15; reasons.append(f"{tf}: EMA50 < EMA200")
    if 50<=y.rsi<=68: long+=15; reasons.append("RSI 1h con momentum alcista")
    if 32<=y.rsi<=50: short+=15; reasons.append("RSI 1h con momentum bajista")
    if x.vol_ratio>=1.3: long+=10; short+=10; reasons.append("Volumen relativo >= 1.3x")
    if x.close>x.ema20: long+=10
    if x.close<x.ema20: short+=10
    side="LONG" if long>short else "SHORT"; score=max(long,short); price=float(x.close); atr=float(x.atr)
    if score<70 or long==short or atr<=0: return None
    stop=price-1.6*atr if side=="LONG" else price+1.6*atr; risk=abs(price-stop)
    return {"symbol":symbol,"side":side,"score":score,"entry":price,"stop":stop,
      "target1":price+(2*risk if side=="LONG" else -2*risk),
      "target2":price+(3*risk if side=="LONG" else -3*risk),
      "reasons":reasons,"timeframes":"15m/1h/4h"}
