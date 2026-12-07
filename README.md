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
| `POST` | `/analyze` | Analyze an uploaded JPEG/PNG/WEBP image and return $D$, $R^2$, Student-$t$ 95% CI (`null` when $N \le 2$), quality score, and sensitivity diagnostics |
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

**Seed vs. live Supabase gallery values:** `0002_seed_reference_data.sql` preserves the original printed B.Sc. dissertation baseline figures verbatim (Tables 5.1–5.2; 12 rows, `D` range `1.5061–1.9626`, `R²` range `0.9815–1.0000`, with empty `image_url` and `box_counts`). Do not edit applied migrations directly, as `migrate.py` enforces SHA-256 checksum immutability. In production Supabase, 11 of the 12 rows (all except `spc_coast2`, which has no image and retains `1.9141`) were subsequently backfilled via `scripts/backfill_db.py` with recomputed values from this API's pipeline (`D` range `1.3526–1.9946`, `R²` range `0.9962–1.0000`). Across those 11 specimens, the recomputed values differ from the printed dissertation by `MAE = 0.0455` (`MSD = +0.0135`, max `|ΔD| = 0.1535` on Maple; Coastline 4 `+0.1332`, Mango `+0.0889`) because the original dissertation script ran at native resolution with a single-origin grid and cropped bottom/right remainders, whereas this API resizes to max `1024 px`, pads bottom/right, and takes the minimum across `4×4 = 16` shifted grids.

Optional one-off Supabase maintenance scripts (`scripts/upload_images.py`, `scripts/backfill_db.py`) use separate dependencies (`pip install -r requirements-scripts.txt`) and take `--source-dir` (or `DISSERTATION_DIR`).

---

## Test & Lint Commands

```bash
ruff check .       # Lint check (0 errors)
pytest tests/ -v   # 81 unit/API tests (+ 1 live Postgres migration test when DATABASE_URL is set = 82 total)
```

---

## Client-Side WASM Benchmark Summary

The companion frontend includes a reproducible JS-vs-WASM box-counting benchmark (`npm run benchmark` in `fractalvision-frontend`; 10 warm-up runs, median of 30 alternating runs in Node `v24.13.0`). Using a shared `Float64Array` (`HEAPF64`) ABI (`13,114`-byte `.wasm`), C++/Emscripten WASM is `1.67×–1.90×` faster than V8 TypeScript on `1024×1024` fractal fixtures (`3.320–3.932 ms` vs `5.545–7.289 ms`) and `1.96×–2.00×` faster on small dense inputs (`128×128`, `256×256 dense`), while `128×128 (sparse)` is tied at `1.03×` (`0.052 ms` vs `0.054 ms`). See the [frontend benchmark report](https://github.com/M3hul-raj/fractalvision-frontend/blob/main/docs/BENCHMARK.md).

---

## Limitations

- **Per-container in-memory rate limiting:** `slowapi` tracks request quotas in process memory, so limits are per Cloud Run instance rather than globally shared across scaled instances. `get_remote_address` keys on `request.client.host` (verify proxy-header behavior behind reverse proxies).
- **Finite-resolution raster analysis:** Uploaded images are downscaled to max `1024 px` before box-counting; regression rejects degenerate masks with $D \notin [0.5, 2.1]$ or fewer than 2 valid scales (`422`). 95% confidence intervals use exact Student-$t$ critical values (`scipy.stats.t.ppf(0.975, N - 2)`) and return `null` (along with `standard_error: null`) when $N \le 2$.
- **Shifted-grid edge cropping (kept for gallery consistency):** On `/analyze`, `box_count_with_offsets()` evaluates a `4×4 = 16` offset grid (`0, 0.25, 0.5, 0.75` per axis) and takes the minimum box count, slicing `binary[start_y:, start_x:]` rather than zero-padding the top/left edges. For patterns touching the top/left border this drops pixels at coarse scales and biases $D$ upward — e.g., a solid filled `800×600` rectangle (true Euclidean $D = 2.0$) yields `D = 2.0523` with edge cropping vs `1.9505` with zero-padding (and across the 5 `1024×1024` fractal fixtures, MAE vs. theory is `0.0510` cropped vs `0.0353` zero-padded). This behavior is intentionally kept unchanged so `/analyze` matches the backfilled gallery dataset; `/fractals/{id}/generate` uses a single-origin grid (`offsets=None`).
- **Batch endpoint unimplemented:** `POST /api/v1/analyze/batch` is intentionally disabled, rejects without parsing multipart payloads, is rate-limited, and returns HTTP `501`.
- **Container image size vs Cloud Run / Artifact Registry free tier:** After moving test/script-only dependencies out of `requirements.txt`, the local `python:3.11-slim` + `opencv-python-headless` + `scipy` Docker image (`fractalvision-backend:local`) measures `809 MB` unpacked disk usage (`197 MB` compressed OCI content size; down from `847 MB` / `205 MB`). Artifact Registry meters compressed storage against the `0.5 GB` billing-account free tier (~`$0.10/GB-month` overage), so pruning older image revisions keeps storage within the free tier.

---

## License

MIT — see [LICENSE](LICENSE).
