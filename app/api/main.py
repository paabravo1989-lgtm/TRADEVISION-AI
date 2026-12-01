from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.ai.ollama import explain_with_ollama
from app.config import settings
from app.engine.signals import generate_signal
from app.integrations.contracts import EngineRunResult
from app.persistence.supabase_auth import SupabaseAuthError, verify_access_token
from app.persistence.supabase_store import SupabaseBacktestStore, SupabasePersistenceError

app = FastAPI(title="TRADEVISION AI", version="0.2.0")
bearer_scheme = HTTPBearer(auto_error=False)


class CandleRequest(BaseModel):
    symbol: str
    timeframe: str = "1h"
    candles: list[dict]


class PersistBacktestRequest(BaseModel):
    result: EngineRunResult


def authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required")
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured")
    try:
        return verify_access_token(
            project_url=settings.supabase_url,
            anon_key=settings.supabase_anon_key,
            access_token=credentials.credentials,
            timeout_seconds=settings.supabase_auth_timeout_seconds,
        )
    except SupabaseAuthError as exc:
        message = str(exc)
        status = 401 if "token" in message.lower() else 502
        raise HTTPException(status_code=status, detail=message) from exc


@app.get("/health")
def health():
    return {"status": "ok", "mode": "paper_only", "version": app.version}


@app.get("/auth/me")
def auth_me(user: dict[str, Any] = Depends(authenticated_user)):
    return {"id": user["id"], "email": user.get("email")}


@app.post("/signal")
def signal(request: CandleRequest):
    try:
        frame = pd.DataFrame(request.candles)
        result = generate_signal(frame, request.symbol, request.timeframe)
        return result.model_dump()
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/backtests/persist")
def persist_backtest(
    request: PersistBacktestRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user: dict[str, Any] = Depends(authenticated_user),
):
    # Authentication dependency validates this exact bearer token against Supabase.
    assert credentials is not None
    try:
        store = SupabaseBacktestStore(
            project_url=settings.supabase_url,
            anon_key=settings.supabase_anon_key,
            access_token=credentials.credentials,
            timeout_seconds=settings.supabase_persistence_timeout_seconds,
        )
        database_run_id = store.save_backtest_result(request.result)
    except (ValueError, SupabasePersistenceError) as exc:
        raise HTTPException(status_code=502, detail="Could not persist backtest result") from exc
    return {"id": database_run_id, "owner_id": user["id"], "status": "persisted"}


@app.post("/signal/explain")
def explain_signal(payload: dict[str, Any], user: dict[str, Any] = Depends(authenticated_user)):
    try:
        explanation = explain_with_ollama(
            payload,
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
        )
        return {"provider": "ollama", "model": settings.ollama_model, "explanation": explanation}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Local Ollama explanation unavailable") from exc
