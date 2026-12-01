"""Validate Supabase access tokens against the Auth user endpoint.

The API does not decode JWTs using a locally configured secret. Supabase Auth
validates the bearer token and returns the authenticated user's identity.
"""
from __future__ import annotations

from typing import Any

import requests


class SupabaseAuthError(RuntimeError):
    """Raised when a bearer token cannot be authenticated."""


def verify_access_token(
    *,
    project_url: str,
    anon_key: str,
    access_token: str,
    timeout_seconds: int = 10,
    session: requests.Session | None = None,
) -> dict[str, Any]:
    if not project_url.startswith("https://"):
        raise ValueError("Supabase URL must use HTTPS")
    if not anon_key or not access_token:
        raise SupabaseAuthError("Missing Supabase credentials or bearer token")

    client = session or requests.Session()
    try:
        response = client.get(
            f"{project_url.rstrip('/')}/auth/v1/user",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {access_token}",
            },
            timeout=timeout_seconds,
        )
    except requests.RequestException as exc:
        raise SupabaseAuthError("Supabase Auth is temporarily unavailable") from exc

    if response.status_code in (401, 403):
        raise SupabaseAuthError("Invalid or expired Supabase access token")
    try:
        response.raise_for_status()
        user = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise SupabaseAuthError("Could not verify Supabase access token") from exc

    if not isinstance(user, dict) or not user.get("id"):
        raise SupabaseAuthError("Supabase Auth returned no user identity")
    return user
