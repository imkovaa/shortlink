from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY = {"X-API-Key": "test-key"}


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings(database_path=str(tmp_path / "test.db"), api_key="test-key", base_url="http://sho.rt")
    return TestClient(create_app(settings), follow_redirects=False)


def create(client: TestClient, **body) -> dict:
    response = client.post("/api/links", json={"url": "https://example.com/page", **body}, headers=KEY)
    assert response.status_code == 201, response.text
    return response.json()


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_create_requires_api_key(client: TestClient) -> None:
    assert client.post("/api/links", json={"url": "https://example.com"}).status_code == 401
    bad = client.post("/api/links", json={"url": "https://example.com"}, headers={"X-API-Key": "nope"})
    assert bad.status_code == 401


def test_create_and_redirect_counts_clicks(client: TestClient) -> None:
    link = create(client)
    assert len(link["code"]) == 7
    assert link["short_url"] == f"http://sho.rt/{link['code']}"

    for _ in range(3):
        response = client.get(f"/{link['code']}")
        assert response.status_code == 307
        assert response.headers["location"] == "https://example.com/page"

    stats = client.get(f"/api/links/{link['code']}", headers=KEY).json()
    assert stats["clicks"] == 3
    assert stats["last_click"] is not None


def test_custom_alias_and_conflict(client: TestClient) -> None:
    assert create(client, alias="mon-cv")["code"] == "mon-cv"
    duplicate = client.post("/api/links", json={"url": "https://x.com", "alias": "mon-cv"}, headers=KEY)
    assert duplicate.status_code == 409


@pytest.mark.parametrize("alias", ["api", "docs", "a b", "x"])
def test_invalid_or_reserved_alias(client: TestClient, alias: str) -> None:
    response = client.post("/api/links", json={"url": "https://x.com", "alias": alias}, headers=KEY)
    assert response.status_code in (400, 422)


def test_invalid_url_rejected(client: TestClient) -> None:
    response = client.post("/api/links", json={"url": "pas une url"}, headers=KEY)
    assert response.status_code == 422


def test_expiration(client: TestClient) -> None:
    link = create(client, expires_in_days=7)
    expires_at = datetime.fromisoformat(link["expires_at"])
    assert timedelta(days=6) < expires_at - datetime.now(UTC) <= timedelta(days=7)

    # On force l'expiration directement en base pour tester le 410.
    import sqlite3

    db_path = client.app.state.settings.database_path
    with sqlite3.connect(db_path) as db:
        past = "2000-01-01T00:00:00+00:00"
        db.execute("UPDATE links SET expires_at = ? WHERE code = ?", (past, link["code"]))
    assert client.get(f"/{link['code']}").status_code == 410


def test_list_and_delete(client: TestClient) -> None:
    codes = {create(client)["code"] for _ in range(3)}
    listed = client.get("/api/links", headers=KEY).json()
    assert {item["code"] for item in listed} == codes

    target = codes.pop()
    assert client.delete(f"/api/links/{target}", headers=KEY).status_code == 204
    assert client.get(f"/{target}").status_code == 404
    assert client.delete(f"/api/links/{target}", headers=KEY).status_code == 404


def test_unknown_code(client: TestClient) -> None:
    assert client.get("/inconnu").status_code == 404
