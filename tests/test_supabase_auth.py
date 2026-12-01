import requests
import pytest

from app.persistence.supabase_auth import SupabaseAuthError, verify_access_token


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self.payload = payload or {"id": "user-123", "email": "trader@example.com"}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.response


def test_validates_token_with_supabase_auth_and_returns_user():
    session = FakeSession(FakeResponse())
    user = verify_access_token(
        project_url="https://project.supabase.co",
        anon_key="public-key",
        access_token="valid-user-jwt",
        session=session,
    )
    assert user["id"] == "user-123"
    args, kwargs = session.calls[0]
    assert args[0] == "https://project.supabase.co/auth/v1/user"
    assert kwargs["headers"]["apikey"] == "public-key"
    assert kwargs["headers"]["Authorization"] == "Bearer valid-user-jwt"


def test_rejects_invalid_or_expired_token():
    session = FakeSession(FakeResponse(status_code=401, payload={"message": "invalid"}))
    with pytest.raises(SupabaseAuthError, match="Invalid or expired"):
        verify_access_token(
            project_url="https://project.supabase.co",
            anon_key="public-key",
            access_token="expired-token",
            session=session,
        )


def test_requires_https_and_user_identity():
    with pytest.raises(ValueError, match="HTTPS"):
        verify_access_token(
            project_url="http://project.supabase.co",
            anon_key="public-key",
            access_token="token",
        )
    session = FakeSession(FakeResponse(payload={"email": "missing-id@example.com"}))
    with pytest.raises(SupabaseAuthError, match="no user identity"):
        verify_access_token(
            project_url="https://project.supabase.co",
            anon_key="public-key",
            access_token="token",
            session=session,
        )
