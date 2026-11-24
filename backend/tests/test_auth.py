from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request

from app import main


def make_request() -> Request:
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/applications",
        "headers": [],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "scheme": "http",
        "query_string": b"",
    })


def credentials(token: str = "token-de-teste") -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def mock_supabase(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            self.client = real_async_client(transport=transport)

        async def __aenter__(self):
            return self.client

        async def __aexit__(self, *args):
            await self.client.aclose()

    monkeypatch.setattr(main.httpx, "AsyncClient", MockAsyncClient)


def test_missing_credentials_returns_401(monkeypatch):
    monkeypatch.setattr(main, "AUTH_MODE", "supabase")

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.current_user_id(make_request(), None))

    assert error.value.status_code == 401
    assert "Entre na sua conta" in error.value.detail


def test_protected_api_route_rejects_request_without_bearer_token(client):
    main.app.dependency_overrides.pop(main.current_user_id, None)

    response = client.get("/applications")

    assert response.status_code == 401
    assert "Entre na sua conta" in response.json()["detail"]


def test_supabase_validates_token_and_returns_user_id(monkeypatch):
    monkeypatch.setattr(main, "AUTH_MODE", "supabase")
    mock_supabase(monkeypatch, lambda request: httpx.Response(200, json={"id": "user-123"}))

    user_id = asyncio.run(main.current_user_id(make_request(), credentials()))

    assert user_id == "user-123"


def test_supabase_rejects_invalid_token(monkeypatch):
    monkeypatch.setattr(main, "AUTH_MODE", "supabase")
    mock_supabase(monkeypatch, lambda request: httpx.Response(401, json={"message": "invalid token"}))

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.current_user_id(make_request(), credentials("token-invalido")))

    assert error.value.status_code == 401
    assert "Sessão inválida" in error.value.detail


def test_supabase_network_error_returns_safe_401(monkeypatch):
    monkeypatch.setattr(main, "AUTH_MODE", "supabase")

    def fail_request(request):
        raise httpx.ConnectError("simulated network failure", request=request)

    mock_supabase(monkeypatch, fail_request)

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.current_user_id(make_request(), credentials()))

    assert error.value.status_code == 401
    assert "Sessão inválida" in error.value.detail


def test_unconfigured_supabase_returns_503(monkeypatch):
    monkeypatch.setattr(main, "AUTH_MODE", "supabase")
    monkeypatch.setattr(main, "SUPABASE_URL", "")

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.current_user_id(make_request(), credentials()))

    assert error.value.status_code == 503
    assert "não configurada" in error.value.detail
