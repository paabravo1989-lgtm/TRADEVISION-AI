"""Authenticated Supabase persistence for normalized research results.

Use a user's Supabase access token. Never put the service-role key in a desktop
client or expose it to the browser. The SQL RPC derives owner_id from auth.uid()
and writes a run plus its trades in one database transaction.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urljoin

import requests
from app.integrations.contracts import EngineRunResult


class SupabasePersistenceError(RuntimeError):
    """Raised when Supabase rejects a persistence request."""


class SupabaseBacktestStore:
    def __init__(
        self,
        *,
        project_url: str,
        anon_key: str,
        access_token: str,
        timeout_seconds: int = 30,
        session: requests.Session | None = None,
    ) -> None:
        if not project_url.startswith("https://"):
            raise ValueError("project_url must use HTTPS")
        if not anon_key or not access_token:
            raise ValueError("anon_key and access_token are required")
        self.project_url = project_url.rstrip("/") + "/"
        self.anon_key = anon_key
        self.access_token = access_token
        self.timeout_seconds = timeout_seconds
        self.session = session or requests.Session()

    def save_backtest_result(self, result: EngineRunResult) -> str:
        payload = result.model_dump(mode="json")
        trades = payload.pop("trades", [])
        # The database stores position direction; normalize BUY/SELL aliases.
        for trade in trades:
            if trade["side"] == "BUY":
                trade["side"] = "LONG"
            elif trade["side"] == "SELL":
                trade["side"] = "SHORT"
        run = {
            "engine_id": payload["engine_id"],
            "engine_version": payload["engine_version"],
            "strategy_id": payload["strategy_id"] if _is_uuid(payload["strategy_id"]) else None,
            "strategy_version": payload["strategy_version"],
            "dataset_id": payload["dataset_id"],
            "started_at": payload["started_at"],
            "completed_at": payload["completed_at"],
            "status": "completed",
            "currency": trades[0]["currency"] if trades else None,
            "metrics": payload["metrics"],
            "configuration": {
                **payload["configuration"],
                "external_run_id": payload["run_id"],
                "source_commit": payload.get("source_commit"),
            },
            "source_commit": payload.get("source_commit"),
        }
        body = {"p_run": run, "p_trades": trades}
        endpoint = urljoin(self.project_url, "rest/v1/rpc/persist_backtest_result")
        try:
            response = self.session.post(
                endpoint,
                json=body,
                headers={
                    "apikey": self.anon_key,
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json",
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            value: Any = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise SupabasePersistenceError(f"Supabase backtest persistence failed: {exc}") from exc

        if isinstance(value, str):
            return value
        if isinstance(value, dict) and value.get("id"):
            return str(value["id"])
        raise SupabasePersistenceError("Supabase RPC returned no persisted run ID")


def _is_uuid(value: str) -> bool:
    import uuid
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False
