# FractalVision Lab — Backend API

[![Live API](https://img.shields.io/badge/API-Live-brightgreen?logo=googlecloud&logoColor=white)](https://fractalvision-backend-43382945646.us-central1.run.app/api/v1/health)
[![Python CI](https://github.com/M3hul-raj/fractalvision-backend/actions/workflows/tests.yml/badge.svg)](https://github.com/M3hul-raj/fractalvision-backend/actions/workflows/tests.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-3776AB?logo=python&logoColor=ffdd54)](https://www.python.org/)

Stateless FastAPI + OpenCV scientific compute API for box-counting (Minkowski–Bouligand) fractal dimension analysis, statistical reliability diagnostics, and mathematical fractal generation. Built to turn an academic dissertation comparing leaf venation and coastline complexity into a reproducible, hardened web service.

- **Live API:** [https://fractalvision-backend-43382945646.us-central1.run.app](https://fractalvision-backend-43382945646.us-central1.run.app)
- **OpenAPI Docs:** [https://fractalvision-backend-43382945646.us-central1.run.app/docs](https://fractalvision-backend-43382945646.us-central1.run.app/docs)
- **Frontend:** [M3hul-raj/fractalvision-frontend](https://github.com/M3hul-raj/fractalvision-frontend) ([Live Demo](https://fractalvision-frontend.vercel.app))

---

## Architecture

```mermaid
flowchart LR
    FE["Next.js Frontend\n(Vercel)"] -->|"HTTPS + Strict CORS\nMultipart / JSON"| API["FastAPI App (Cloud Run)\napp/main.py"]
    API -->|"Streamed read + Magic bytes\n+ Pre-decode header bounds"| VAL["app/utils/image_validation.py"]
    VAL -->|"anyio.to_thread + wait_for timeout"| CORE["OpenCV + NumPy + SciPy\nbox_counting · regression · sensitivity"]
    MIG["scripts/migrate.py\n(migrations/*.sql)"] -->|"Local Dev / CI"| PG["PostgreSQL 16\n(Docker Compose / CI)"]
    FE -.->|"Direct read-only queries"| SUP["Supabase Postgres + Storage\n(Production Gallery)"]
```

---

## API Endpoints & Upload Hardening

All endpoints are served under `/api/v1`:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check with uptime |
| `POST` | `/analyze` | Analyze an uploaded JPEG/PNG/WEBP image and return $D$, $R^2$, CI, quality score, and sensitivity diagnostics |
| `GET` | `/fractals` | List the 5 standard mathematical fractals |
| `POST` | `/fractals/{id}/generate` | Generate a mathematical fractal at $N$ iterations and compute its empirical $D$ |
| `POST` | `/analyze/batch` | Unimplemented stub (returns HTTP `501`) |

### Untrusted Upload & Security Controls

- **Bounded upload read (`413`):** `read_upload_limited()` reads the parsed `UploadFile` in 64 KiB chunks and aborts past `MAX_UPLOAD_SIZE_MB` (default `10 MB`) before decoding. Because FastAPI/Starlette parses and spools multipart form bodies via `python-multipart` prior to invoking route handlers, oversized HTTP bodies are still buffered up to the host transport limit (e.g., Cloud Run's HTTP/1.1 request cap) unless rejected earlier by ASGI middleware or a reverse proxy.
- **Format verified by bytes, not extension/MIME (`415` / `400`):** Magic bytes (`PNG`, `JPEG`, `WEBP`) are verified and decoded via `cv2.imdecode`; disguised SVG/HTML/BMP/text payloads or corrupt images fail with clean 4xx responses (`415`/`400`), never `500`.
- **Decompression bomb protection (`413`):** PNG (`IHDR`), JPEG (`SOF`), and WEBP (`VP8`/`VP8L`/`VP8X`) headers are parsed *before* `cv2.imdecode()` to enforce `MAX_IMAGE_DIMENSION` (default `4096 px`) and `MAX_IMAGE_PIXELS` (default `16,777,216 px`).
- **Non-blocking execution & timeouts (`408` / `504`):** CPU-bound OpenCV/SciPy work runs in a worker thread via `anyio.to_thread.run_sync` wrapped in `asyncio.wait_for` (`UPLOAD_READ_TIMEOUT_SECONDS=10s`, `ANALYSIS_TIMEOUT_SECONDS=15s`). Note that `wait_for` cancels awaiting the task and returns `504` promptly, though Python/OpenCV worker threads run to completion.
- **Strict CORS:** Restricted to `ALLOWED_ORIGINS` (production Vercel frontend + localhost dev), `allow_credentials=False`, `GET`/`POST`/`OPTIONS` only, and wildcard `*` rejected at config validation.
- **Configurable rate limiting (`429`):** Compute endpoints (`/analyze`, `/fractals/{id}/generate`, `/analyze/batch`) enforce `ANALYSIS_RATE_LIMIT_PER_MINUTE` (default `10/minute`) per instance via `slowapi`.
- **Validated custom scales (`422`):** `POST /api/v1/fractals/{id}/generate` rejects non-positive, duplicate, out-of-bounds (`> image_size`), or excessive (`> 32`) custom `box_sizes` before box-counting.

### Quick `curl` Example

```bash
curl -s http://localhost:8000/api/v1/health
# {"status":"healthy","version":"1.0.0","uptime_seconds":12.34}

curl -s -X POST http://localhost:8000/api/v1/fractals/koch_curve/generate \
  -H "Content-Type: application/json" \
  -d '{"iterations": 4, "image_size": 512}'
```

---

## How to Run Locally

The FastAPI application itself is **stateless** and does not require a database to run `/analyze` or `/fractals`. PostgreSQL and `migrations/` exist to keep the reference gallery schema (served directly by Supabase to the frontend in production) version-controlled and verifiable in local dev and CI.

### Option 1: Docker Compose (Recommended — Backend + Postgres + Migrations)

```bash
git clone https://github.com/M3hul-raj/fractalvision-backend.git
cd fractalvision-backend
docker compose up --build
# API:      http://localhost:8000/api/v1/health
# Postgres: postgresql://fractalvision:fractalvision@localhost:5432/fractalvision
```

`docker compose up --build` starts PostgreSQL 16, waits for `pg_isready`, runs transactional SQL migrations (`scripts/migrate.py`), and boots Uvicorn with the same startup command used on Cloud Run.

### Option 2: Local Python Virtual Environment

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### Database Migrations & Maintenance Scripts (Local / CI PostgreSQL)

Ordered SQL migrations live in `migrations/` (`0001_initial_schema.sql`, `0002_seed_reference_data.sql`) and are tracked with SHA-256 checksums in `schema_migrations`:

```bash
DATABASE_URL=postgresql://fractalvision:fractalvision@localhost:5432/fractalvision python scripts/migrate.py
```

Optional one-off Supabase maintenance scripts (`scripts/upload_images.py`, `scripts/backfill_db.py`) use separate dependencies (`pip install -r requirements-scripts.txt`) and take `--source-dir` (or `DISSERTATION_DIR`).

---

## Test & Lint Commands

```bash
ruff check .       # Lint check (0 errors)
pytest tests/ -v   # 77 unit/API tests (+ 1 live Postgres migration test when DATABASE_URL is set = 78 total)
```

---

## Client-Side WASM Benchmark Summary

The companion frontend includes a reproducible JS-vs-WASM box-counting benchmark (`npm run benchmark` in `fractalvision-frontend`; 10 warm-up runs, median of 30 alternating runs in Node `v24.13.0`). Using a shared `Float64Array` (`HEAPF64`) ABI (`13,114`-byte `.wasm`), C++/Emscripten WASM is `1.67×–1.90×` faster than V8 TypeScript on `1024×1024` fractal fixtures (`3.320–3.932 ms` vs `5.545–7.289 ms`) and `1.96×–2.00×` faster on small dense inputs (`128×128`, `256×256 dense`), while `128×128 (sparse)` is tied at `1.03×` (`0.052 ms` vs `0.054 ms`). See the [frontend benchmark report](https://github.com/M3hul-raj/fractalvision-frontend/blob/main/docs/BENCHMARK.md).

---

## Limitations

- **Per-container in-memory rate limiting:** `slowapi` tracks request quotas in process memory, so limits are per Cloud Run instance rather than globally shared across scaled instances. `get_remote_address` keys on `request.client.host` (verify proxy-header behavior behind reverse proxies).
- **Finite-resolution raster analysis:** Uploaded images are downscaled to max `1024 px` before box-counting; regression rejects degenerate masks with $D \notin [0.5, 2.1]$ or fewer than 2 valid scales (`422`).
- **Batch endpoint unimplemented:** `POST /api/v1/analyze/batch` is intentionally disabled, rejects without parsing multipart payloads, is rate-limited, and returns HTTP `501`.
- **Container image size vs Cloud Run / Artifact Registry free tier:** A prior local `python:3.11-slim` + `opencv-python-headless` + `scipy` Docker image measured `847 MB`, which exceeds Google Artifact Registry's `0.5 GB` billing-account free storage tier unless older revisions are pruned or a paid tier covers storage (~`$0.10/GB-month`). Re-measure after removing script/test-only dependencies from `requirements.txt`.

---

## License

MIT — see [LICENSE](LICENSE).
