"""Opt-in test for a disposable database. Never use a production URL."""
import os
from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app

@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"),reason="No disposable PostgreSQL URL")
def test_postgres_roundtrip():
    url=os.environ["TEST_POSTGRES_URL"]
    assert url.startswith("postgresql+psycopg://")
    account=dict(name="Fixture",email=f"{uuid4()}@example.com",password=uuid4().hex)
    headers={"X-SpendLens":"1"}
    sample=(Path(__file__).parents[1]/"data"/"exercise.csv").read_bytes()
    with TestClient(create_app(url),headers=headers) as client:
        assert client.post("/api/auth/signup",json=account).status_code==201
        for expected in (4,0):
            result=client.post("/api/import",files={"file":("sample.csv",sample)})
            assert result.json()["inserted"]==expected
        assert client.get("/api/summary").json()["net"]==42000
        client.post("/api/auth/logout")
        assert client.post("/api/auth/signup",json=dict(account,email=f"{uuid4()}@example.com")).status_code==201
        assert client.get("/api/summary").json()["count"]==0
    with TestClient(create_app(url),headers=headers) as client:
        assert client.post("/api/auth/login",json=account).is_success
        assert client.get("/api/summary").json()["net"]==42000
