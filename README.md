# IDX Stock Backend

Backend REST API untuk platform **IDX Stock**. Bertanggung jawab melayani data intelijen pasar modal: analisis jejaring kepemilikan saham (*network analysis*), feed berita keuangan & analisis sentimen emiten, autentikasi pengguna, serta pelacakan traffic analitik.

---

## API Documentation

- **Swagger UI (Interactive)**: [https://api-idx-stock.rianabd.art/swagger](https://api-idx-stock.rianabd.art/swagger)
- **ReDoc**: [https://api-idx-stock.rianabd.art/docs](https://api-idx-stock.rianabd.art/docs)
- **OpenAPI JSON**: [https://api-idx-stock.rianabd.art/openapi.json](https://api-idx-stock.rianabd.art/openapi.json)

---

## Tech Stack

- **Framework**: Python 3.13 + FastAPI + Uvicorn
- **Database & Migration**: PostgreSQL 18 + Alembic
- **Driver & Auth**: `psycopg 3`, `argon2-cffi`, `pyjwt`
- **Package Manager**: `uv`
---

## Struktur Folder

```text
app/
  main.py                 # Inisialisasi FastAPI, CORS, & routing
  core/
    config.py             # Konfigurasi env, DB URL, & CORS origins
    db.py                 # Connection pool PostgreSQL
    security.py           # argon2 & verifikasi JWT
    cache.py              # In-memory caching layer & TTL headers
  repositories/
    network_repository.py # Query graph node, edge, & PageRank
    news_repository.py    # Query artikel berita, filter emiten, & sentimen
    user_repository.py    # Query & operasi data pengguna
    analytics_repository.py
  routers/
    network.py            # Endpoint /network-analysis
    news.py               # Endpoint /news/articles
    auth.py               # Endpoint /auth (login, register, me, logout)
    analytics.py          # Endpoint /analytics/source
migrations/               # Alembic database migrations
scripts/                  # Utilitas ingest CSV IDX & graph generator
```

---

## Environment & Instalasi

Buat file `.env` di root backend:

```env
DATABASE_URL=postgresql://user:password@host:port/db_name
```

Instalasi dependensi menggunakan `uv`:

```bash
uv sync
```

---

## Database Migration (Alembic)

Backend satu-satunya pemilik skema database. Jalankan migrasi ke versi terbaru:

```bash
uv run alembic upgrade head
```

---

## Menjalankan Backend Lokal

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Akses lokal:
- **Swagger**: `http://localhost:8000/swagger`
- **ReDoc**: `http://localhost:8000/docs`

---

