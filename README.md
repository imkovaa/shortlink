# 🔗 shortlink

![CI](https://github.com/<ton-pseudo>/shortlink/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

API REST de **raccourcisseur d'URL** avec alias personnalisés, expiration et statistiques de clics. FastAPI, SQLite, Docker, tests et CI.

## Fonctionnalités

- ✂️ Codes courts aléatoires (7 caractères, générés avec `secrets`)
- 🏷️ Alias personnalisés : `/mon-cv`
- ⏳ Expiration optionnelle (`410 Gone` une fois expiré)
- 📊 Compteur de clics et date du dernier clic
- 🔐 Routes de gestion protégées par clé API (`X-API-Key`)
- 📖 Documentation interactive auto-générée sur `/docs`

## Démarrage rapide

### Avec Docker

```bash
cp .env.example .env        # puis mets ta propre clé
docker compose up -d
```

### En local

```bash
python -m venv .venv
source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
SHORTLINK_API_KEY=secret uvicorn app.main:app --reload
```

Ouvre ensuite http://localhost:8000/docs.

## Exemples

```bash
# Créer un lien
curl -X POST localhost:8000/api/links \
  -H "X-API-Key: secret" -H "Content-Type: application/json" \
  -d '{"url": "https://github.com", "alias": "gh", "expires_in_days": 30}'
```

```json
{
  "code": "gh",
  "short_url": "http://localhost:8000/gh",
  "url": "https://github.com/",
  "created_at": "2026-12-04T10:12:00+00:00",
  "expires_at": "2027-01-03T10:12:00+00:00",
  "clicks": 0,
  "last_click": null
}
```

```bash
curl -i localhost:8000/gh                                  # 307 → https://github.com/
curl localhost:8000/api/links/gh -H "X-API-Key: secret"    # stats
curl -X DELETE localhost:8000/api/links/gh -H "X-API-Key: secret"
```

## Endpoints

| Méthode | Route | Auth | Description |
|---|---|---|---|
| `POST` | `/api/links` | ✅ | Crée un lien |
| `GET` | `/api/links` | ✅ | Liste paginée (`limit`, `offset`) |
| `GET` | `/api/links/{code}` | ✅ | Détails et stats |
| `DELETE` | `/api/links/{code}` | ✅ | Supprime un lien |
| `GET` | `/{code}` | | Redirige (307), compte le clic |
| `GET` | `/health` | | Healthcheck |

## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `SHORTLINK_API_KEY` | `change-me` | Clé pour les routes `/api` |
| `SHORTLINK_DB` | `shortlink.db` | Chemin du fichier SQLite |
| `SHORTLINK_BASE_URL` | `http://localhost:8000` | Préfixe des `short_url` |

## Architecture

```
app/
├── config.py       # settings depuis l'environnement
├── schemas.py      # validation Pydantic (URL, alias, durée)
├── repository.py   # tout le SQL, isolé du reste
└── main.py         # routes FastAPI + factory create_app()
```

- **Factory `create_app(settings)`** : chaque test crée une app avec sa propre base temporaire, sans état partagé.
- **Repository** : les routes ne voient jamais de SQL. Passer à PostgreSQL ne toucherait qu'un fichier.
- **Requêtes paramétrées** partout : pas d'injection SQL.

## Tests

```bash
pytest -v
```

La CI lance lint + tests, puis build l'image Docker et vérifie que `/health` répond.

## Licence

MIT
