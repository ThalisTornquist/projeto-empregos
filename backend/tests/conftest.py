"""Fixtures isoladas para a suíte automatizada da API."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Definido antes de importar a aplicação para impedir que os testes usem a
# configuração local ou de produção de quem os executa.
_isolated_db = Path(tempfile.gettempdir()) / "trampofacil-pytest-unused.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_isolated_db.as_posix()}"
os.environ["TRAMPOFACIL_AUTH_MODE"] = "supabase"
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
os.environ["SUPABASE_PUBLISHABLE_KEY"] = "test-publishable-key"

from app import main  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    """Cliente HTTP com banco em memória e identidade de teste por requisição."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    main.Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with test_session() as db:
            yield db

    async def override_current_user_id(request: Request):
        return request.headers.get("x-test-user", "user-a")

    main.app.dependency_overrides[main.get_db] = override_get_db
    main.app.dependency_overrides[main.current_user_id] = override_current_user_id
    try:
        # Não usamos o startup da aplicação, que inicializa o banco configurado
        # para o serviço real. O schema é criado somente no banco em memória.
        yield TestClient(main.app)
    finally:
        main.app.dependency_overrides.clear()
        main.Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def application_payload() -> dict[str, str]:
    return {
        "company": "Empresa de Teste",
        "role": "Estagiário Python",
        "status": "applied",
        "date": "2026-11-23",
        "link": "https://example.com/vaga/123",
    }
