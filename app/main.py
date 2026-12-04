"""Application FastAPI : routes HTTP."""

# Pas de `from __future__ import annotations` ici : FastAPI doit pouvoir évaluer
# l'alias local `Repo` (Annotated[..., Depends]) pour reconnaître la dépendance.

import secrets
import sqlite3
import string
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import RedirectResponse

from .config import Settings
from .repository import Link, LinkRepository
from .schemas import LinkCreate, LinkOut

ALPHABET = string.ascii_letters + string.digits
RESERVED = {"api", "docs", "redoc", "health", "openapi.json"}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="Shortlink",
        description="Raccourcisseur d'URL avec statistiques de clics.",
        version="1.0.0",
    )
    app.state.settings = settings

    def get_repo() -> Iterator[LinkRepository]:
        connection = sqlite3.connect(settings.database_path)
        try:
            yield LinkRepository(connection)
        finally:
            connection.close()

    def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
        # compare_digest évite les attaques par mesure du temps de réponse.
        if x_api_key is None or not secrets.compare_digest(x_api_key, settings.api_key):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clé API invalide ou manquante")

    Repo = Annotated[LinkRepository, Depends(get_repo)]
    auth = [Depends(require_api_key)]

    def to_out(link: Link) -> LinkOut:
        return LinkOut(short_url=f"{settings.base_url}/{link.code}", **link.__dict__)

    def new_code(repo: LinkRepository) -> str:
        while True:
            code = "".join(secrets.choice(ALPHABET) for _ in range(settings.code_length))
            if not repo.exists(code):
                return code

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/links", status_code=201, dependencies=auth, tags=["links"])
    def create_link(payload: LinkCreate, repo: Repo) -> LinkOut:
        if payload.alias:
            if payload.alias.lower() in RESERVED:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cet alias est réservé")
            if repo.exists(payload.alias):
                raise HTTPException(status.HTTP_409_CONFLICT, "Cet alias est déjà pris")
        code = payload.alias or new_code(repo)
        expires_at = (
            datetime.now(UTC) + timedelta(days=payload.expires_in_days)
            if payload.expires_in_days
            else None
        )
        return to_out(repo.create(code, str(payload.url), expires_at))

    @app.get("/api/links", dependencies=auth, tags=["links"])
    def list_links(
        repo: Repo,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[LinkOut]:
        return [to_out(link) for link in repo.list_all(limit, offset)]

    @app.get("/api/links/{code}", dependencies=auth, tags=["links"])
    def get_link(code: str, repo: Repo) -> LinkOut:
        link = repo.get(code)
        if link is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Lien introuvable")
        return to_out(link)

    @app.delete("/api/links/{code}", status_code=204, dependencies=auth, tags=["links"])
    def delete_link(code: str, repo: Repo) -> None:
        if not repo.delete(code):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Lien introuvable")

    @app.get("/{code}", tags=["redirect"], response_class=RedirectResponse, status_code=307)
    def follow(code: str, repo: Repo) -> RedirectResponse:
        link = repo.get(code)
        if link is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Lien introuvable")
        if link.is_expired:
            raise HTTPException(status.HTTP_410_GONE, "Ce lien a expiré")
        repo.register_click(code)
        return RedirectResponse(link.url, status_code=307)

    return app


app = create_app()
