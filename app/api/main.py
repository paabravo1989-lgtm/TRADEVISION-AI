from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pandas as pd
from app.engine.signals import generate_signal

app = FastAPI(title="TRADEVISION AI", version="0.1.0")

class CandleRequest(BaseModel):
    symbol: str
    timeframe: str = "1h"
    candles: list[dict]

@app.get("/health")
def health():
    return {"status": "ok", "mode": "paper_only"}

@app.post("/signal")
def signal(request: CandleRequest):
    try:
        frame = pd.DataFrame(request.candles)
        result = generate_signal(frame, request.symbol, request.timeframe)
        return result.model_dump()
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
