# DocChat

**Chat with your documents and trust every answer.** Upload PDFs, Word files and notes, ask questions in plain language, and get streamed AI answers that cite the exact page they came from. Click a citation and the document opens at that page with the passage highlighted. If the documents don't contain the answer, DocChat says so instead of guessing.

> **Live demo:** _add your Vercel URL here_. Click **Try the demo**: no sign-up, a private sandbox with two sample documents, ready in about a second.

![Landing page](docs/screenshots/landing.png)

| Collection & upload                                  | Chat with citations + viewer                          |
| ---------------------------------------------------- | ----------------------------------------------------- |
| ![Collection page](docs/screenshots/collection.png) | ![Chat with the cited page open](docs/screenshots/chat.png) |

---

## Features

- **Answers with clickable citations** `[1]`, `[2]`. Each one opens the source at the right page with the passage highlighted (PDFs in an in-browser viewer, DOCX/TXT/MD as text).
- **No guessing:** answers come only from your documents. Irrelevant passages are filtered out before the model sees them, and the prompt makes "I couldn't find that" the required answer.
- **Hybrid retrieval:** vector search (pgvector) + PostgreSQL full-text search, merged with Reciprocal Rank Fusion, then re-ranked by a cross-encoder.
- **Streaming** answers token by token over Server-Sent Events.
- **Collections** of documents; chat with a whole collection or a selected subset.
- **Background processing** with live status: queued → reading → indexing → ready / failed.
- **Chat history:** saved per collection; rename, delete, continue later.
- **Auth:** email + password (bcrypt), Google sign-in, JWT access + refresh tokens in httpOnly cookies, logout everywhere.
- **Usage limits** per user per day, rate limiting on auth and questions, clear messages when reached.
- **Demo mode:** each visitor gets an isolated copy of the sample collection, deleted after 24 h.
- **Friendly first use:** a three-step guide, ask straight from a collection, drop files anywhere on the page, a toast when a file is ready, and Retry for failed files.
- **Notes and summaries:** "take notes" or "summarize" uses passages from across your documents, not just the closest match.
- **Free to host:** one free Render service can run everything (`BACKGROUND_MODE=inline`), with a "starting the server" notice while it wakes up.
- Dark mode, responsive layout with a mobile menu, loading skeletons, empty states, toasts.

## Tech stack

| Layer     | Technology                                                                                  |
| --------- | ------------------------------------------------------------------------------------------- |
| Frontend  | Next.js 15 (App Router), TypeScript, Tailwind CSS v4, shadcn/ui (Radix), TanStack Query v5, react-pdf |
| Backend   | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2                           |
| Database  | PostgreSQL 16 + pgvector (HNSW index) + full-text search (GIN index)                        |
| Jobs      | Celery + Redis                                                                               |
| Storage   | S3-compatible: MinIO locally; Cloudflare R2 or AWS S3 in production                         |
| AI        | Answers: Anthropic Claude, OpenAI, or any OpenAI-compatible API such as Groq (configurable). Embeddings + re-ranking: local ONNX models via fastembed (no API key) |
| Testing   | pytest (100 tests), Vitest + Testing Library (35), Playwright (desktop + mobile)              |
| CI        | GitHub Actions: lint, type-check, tests, migrations, and a full Docker stack boot            |

## Architecture

```mermaid
flowchart LR
    U([Browser]) -->|"pages + /api/*"| FE["Next.js frontend<br/>(Vercel)"]
    FE -->|"proxy /api/* →"| API["FastAPI API<br/>(Railway / Render)"]
    API -->|SQL + vector search| DB[("PostgreSQL 16<br/>+ pgvector")]
    API -->|enqueue jobs,<br/>rate limits| R[("Redis")]
    API -->|upload / stream files| S3[("S3 / R2 / MinIO")]
    API -->|"stream answer (SSE)"| LLM["LLM<br/>Claude or OpenAI"]
    R --> W["Celery worker"]
    W -->|download| S3
    W -->|"chunks + embeddings"| DB
    subgraph local["Runs locally in API + worker (no API key)"]
      EMB["Embedder<br/>bge-small-en-v1.5"]
      RR["Re-ranker<br/>ms-marco MiniLM"]
    end
    API -.-> EMB & RR
    W -.-> EMB
```

**Request flow for a question:** the browser POSTs to `/api/conversations/{id}/ask`. The API checks auth, rate limit and daily limit, saves the question, then streams Server-Sent Events: first the numbered `sources`, then `token` events as the model writes, then `done` with the saved message.

**Why the `/api` proxy?** The browser only ever talks to the frontend's own domain, and Next.js forwards `/api/*` to the backend. Auth cookies are therefore first-party, which matters because Safari and other browsers block third-party cookies, and no CORS setup is needed.

**Backend layout:** routers (HTTP) → services (business logic) → repositories (database queries).

```
backend/
  app/api/routers/      auth, collections, documents, conversations, usage, health
  app/services/         auth, ingestion, processing, embeddings, retrieval, llm, chat, demo…
  app/repositories/     SQL queries per table
  app/models/           SQLAlchemy models (users, collections, documents, chunks,
                        conversations, messages, usage_logs)
  app/workers/          Celery app + tasks
  alembic/              migrations
  scripts/              bootstrap (migrate + bucket + demo seed), seed_demo, sample PDFs
frontend/
  src/app/              pages: landing, login/register, dashboard, collections/[id], chat/[id], settings
  src/components/       ui (shadcn), chat, viewer, documents, collections, auth, layout
  src/hooks/            TanStack Query hooks + the streaming chat hook
  src/lib/              API client (auto-refresh), SSE parser, upload with progress
```

## How RAG works here

RAG (retrieval-augmented generation) means the model answers from passages we retrieve from your documents, not from its memory.

1. **Extract:** text is pulled out page by page (PDF pages keep their real numbers; DOCX/TXT/MD are split into ~1-page sections).
2. **Chunk:** each page is split into overlapping chunks of ~450 tokens (60 overlap), so a sentence on a boundary is still found whole. Chunks never cross pages, so every citation has one exact page.
3. **Embed:** each chunk becomes a 384-number vector (`bge-small-en-v1.5`) stored in pgvector. Postgres also keeps a full-text index of the same text automatically.
4. **Retrieve (hybrid):** for a question, we run **vector search** (finds the same *meaning* with different words) and **keyword search** (nails exact names, numbers and terms), 20 candidates each.
5. **Fuse:** Reciprocal Rank Fusion merges both rankings. It rewards chunks that rank well in both, without comparing their incompatible scores.
6. **Re-rank:** a cross-encoder reads each (question, chunk) pair together and scores relevance much more precisely. The top 6 go to the model, and clearly irrelevant ones are dropped. If none remain, DocChat answers "I couldn't find the answer…" without calling the LLM.
7. **Generate:** the model gets the numbered passages and strict rules (cite every claim, never use outside knowledge, say when the answer isn't there) and streams its answer. Only the citations it actually used are saved with the message.

> **Why 450-token chunks instead of 800?** The embedding model reads at most 512 tokens, so 800-token chunks would be silently cut off and their second half never searchable. 450 (+ overlap) fits. Change `CHUNK_SIZE_TOKENS` if you switch to a longer-context model.

## Run it locally

**Requirements:** Docker Desktop (Compose v2.24+). Give Docker at least 4 GB of RAM and ~10 GB of disk.

1. Clone and enter the repo:
   ```bash
   git clone <your-repo-url> docchat && cd docchat
   ```
2. Add an AI key (optional; everything except answers works without it):
   ```bash
   cp backend/.env.example backend/.env
   # edit backend/.env → ANTHROPIC_API_KEY=sk-ant-...
   ```
   **No paid credit?** Use Groq's free tier (no credit card): create a key at console.groq.com and set
   `LLM_PROVIDER=openai`, `OPENAI_API_KEY=gsk_...`, `OPENAI_BASE_URL=https://api.groq.com/openai/v1`,
   `OPENAI_MODEL=llama-3.3-70b-versatile`.
3. Start everything:
   ```bash
   docker compose up --build
   ```
   The first build downloads the AI models into the image (a few minutes). Wait for `migrate` to print `Bootstrap complete`.
4. Open **http://localhost:3000** and click **Try the demo**.

| Service       | URL                        |
| ------------- | -------------------------- |
| App           | http://localhost:3000      |
| API + Swagger | http://localhost:8000/docs |
| MinIO console | http://localhost:9001 (minioadmin / minioadmin) |

### Without Docker (for development)

```bash
docker compose up -d postgres redis minio             # just the infrastructure
cd backend && cp .env.example .env && uv sync
uv run python -m scripts.bootstrap                    # migrate, create bucket, seed demo
uv run uvicorn app.main:app --reload                  # terminal 1
uv run celery -A app.workers.celery_app worker -l info  # terminal 2
cd ../frontend && cp .env.example .env.local && npm ci && npm run dev   # terminal 3
```

### Tests

```bash
cd backend && uv run alembic upgrade head && uv run pytest     # needs Postgres + Redis running
cd frontend && npm test                                         # unit tests (Vitest)
cd frontend && npm run build && npx playwright install chromium && npm run test:e2e
```

Backend tests use a real Postgres + Redis, a fake in-process S3 (moto), and offline fakes for embeddings and the LLM, so they need no keys and no model downloads. Celery runs tasks inline, so uploads go through the real processing pipeline.

## Environment variables

Backend (`backend/.env`; full list with comments in [`backend/.env.example`](backend/.env.example)):

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `ENVIRONMENT` | prod | `development` | `production` enforces a strong `JWT_SECRET` |
| `DATABASE_URL` | ✅ | local Postgres | `postgresql+psycopg://user:pass@host/db` |
| `REDIS_URL` | ✅ | `redis://localhost:6379/0` | Celery queue + rate limits |
| `S3_ENDPOINT_URL` | ✅ | `http://localhost:9000` | MinIO/R2 endpoint; empty for AWS S3 |
| `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY` | ✅ | `minioadmin` | Storage credentials |
| `S3_BUCKET` / `S3_REGION` | | `docchat` / `us-east-1` | R2 uses region `auto` |
| `JWT_SECRET` | prod | dev value | Random 32+ characters |
| `COOKIE_SECURE` | prod | `false` | `true` on HTTPS |
| `COOKIE_SAMESITE` | | `lax` | `none` only if the browser calls the API cross-site |
| `FRONTEND_URL` | prod | `http://localhost:3000` | Where Google sign-in returns |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | | — | Enables "Continue with Google" |
| `GOOGLE_REDIRECT_URI` | | `http://localhost:3000/api/auth/google/callback` | Must match Google Cloud console |
| `LLM_PROVIDER` | | `anthropic` | `anthropic`, `openai` or `fake` (offline canned answers) |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | ✅ for Claude | — / `claude-sonnet-5-5` | |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | ✅ for OpenAI | — / `gpt-5-mini` | Also used for OpenAI-compatible servers |
| `OPENAI_BASE_URL` | | — (OpenAI) | Any OpenAI-compatible API, e.g. Groq `https://api.groq.com/openai/v1` (free tier) |
| `DAILY_QUESTION_LIMIT` / `DAILY_UPLOAD_LIMIT` | | `50` / `20` | Per user per UTC day (demo: `20` / `3`) |
| `AUTH_RATE_LIMIT_PER_MINUTE` / `ASK_RATE_LIMIT_PER_MINUTE` | | `10` / `10` | Per IP |
| `MAX_UPLOAD_MB` | | `20` | |
| `BACKGROUND_MODE` | | `celery` | `inline` runs processing inside the API (free hosting, no worker or Redis) |
| `RUN_BOOTSTRAP_ON_START` | | `false` | Migrate + seed the demo when the container starts (Render free has no pre-deploy step) |
| `MODEL_THREADS` / `RERANKER_ENABLED` | | auto / `true` | Lower memory use on small instances |
| `EMBEDDING_MODEL` / `RERANKER_MODEL` | | bge-small / MiniLM | Local models (baked into the image) |
| `CHUNK_SIZE_TOKENS` / `CHUNK_OVERLAP_TOKENS` | | `450` / `60` | |
| `RETRIEVAL_CANDIDATES` / `RETRIEVAL_TOP_K` / `RERANK_MIN_SCORE` | | `20` / `6` / `-6.0` | Retrieval tuning |

Frontend (`frontend/.env.local` or Vercel settings):

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `BACKEND_URL` | ✅ (prod) | `http://localhost:8000` | Where `/api/*` is forwarded. **Read at build time.** |
| `NEXT_PUBLIC_API_URL` | | `/api` | Only to call the API directly (cross-site cookies; see above) |

## Put the code on GitHub

From the project folder (Windows PowerShell or any terminal), with [Git](https://git-scm.com) installed:

```bash
git init
git add .
git commit -m "DocChat: RAG app with cited answers"
git branch -M main
# create an EMPTY repo on github.com first (no README, no .gitignore), then:
git remote add origin https://github.com/<your-username>/docchat.git
git push -u origin main
```

`.env` files are git-ignored, so your keys never leave your PC. Every push runs the CI checks (GitHub → **Actions** tab).

## Deploy for free

| Part | Service (free plan) | What you need from it |
| --- | --- | --- |
| Database | [Neon](https://neon.tech) | connection string |
| File storage | [Backblaze B2](https://www.backblaze.com/cloud-storage) (10 GB free) | endpoint, region, bucket, key ID, key |
| AI answers | [Groq](https://console.groq.com) | API key |
| API | [Render](https://render.com) | — (uses `render.yaml`) |
| Website | [Vercel](https://vercel.com) | — |

On the free plan the API runs as **one** service and processes uploads in a background thread (`BACKGROUND_MODE=inline`), so no Celery worker or Redis is needed. It sleeps after 15 minutes without visitors and takes about a minute to wake; the site shows a "starting the server" notice meanwhile (an optional GitHub Action in `.github/workflows/keep-warm.yml` can keep it awake during the day).

1. **Neon:** create a project (any region close to Render's, e.g. Singapore or Oregon). In **Connect**, switch **Connection pooling off** (a direct connection works best with migrations) and copy the connection string. It starts with `postgresql://`; paste it as is.
2. **Backblaze B2:** sign up → **Buckets → Create a Bucket** (name like `docchat-yourname`, *Private*). Note the bucket's **Endpoint**, e.g. `s3.us-west-004.backblazeb2.com`; the region is the middle part (`us-west-004`). Then **Application Keys → Add a New Application Key** with access to that bucket, Read and Write. Copy the **keyID** and **applicationKey** (shown once).
3. **Groq:** console.groq.com → **API Keys → Create API Key** (`gsk_...`).
4. **Render (API):** **New → Blueprint →** pick your GitHub repo. Render reads `render.yaml` and asks for:
   - `DATABASE_URL`: the Neon string
   - `OPENAI_API_KEY`: the Groq key
   - `S3_ENDPOINT_URL`: `https://` + the B2 endpoint, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID` (keyID), `S3_SECRET_ACCESS_KEY` (applicationKey)
   - `FRONTEND_URL`: put `https://example.com` for now, fixed in step 6

   The first build takes ~10 minutes (it downloads the AI models). When it's live, open `https://<your-api>.onrender.com/health`: every value should be `ok` (Redis says `skipped`, which is expected).
5. **Vercel (website):** **Add New → Project →** import the repo. Set **Root Directory** to `frontend`, add the environment variable `BACKEND_URL` = `https://<your-api>.onrender.com`, and deploy.
6. **Connect them:** in Render, set `FRONTEND_URL` to your Vercel URL (`https://<your-app>.vercel.app`) and save (it redeploys).
7. **Check:** open the Vercel URL → **Try the demo** → ask a question → click the citation.

**If something fails:** Render → your service → **Logs** shows the reason. `Ran out of memory` → add `RERANKER_ENABLED=false` in Render's Environment tab. `LLM provider error ... model` → pick a current model from Groq's model list for `OPENAI_MODEL`.

**Always-on setup (paid):** `deploy/render.paid.yaml` runs a separate Celery worker and Redis on paid instances (≥ 1 GB RAM). Copy it to the repo root as `render.yaml` to use it.

**Google sign-in (optional):** Google Cloud Console → APIs & Services → Credentials → OAuth client ID (Web). Authorized redirect URI: `https://<your-app>.vercel.app/api/auth/google/callback`. Add `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REDIRECT_URI` (that same URL) in Render.

## API

Interactive docs at **`/docs`** (Swagger). Errors always look like `{"error": {"code": "...", "message": "..."}}`.

| Method & path | Purpose |
| --- | --- |
| `POST /auth/register` · `/auth/login` · `/auth/refresh` · `/auth/logout` · `/auth/demo` | Sessions (httpOnly cookies) |
| `GET /auth/me` · `PATCH /auth/me` · `GET /auth/google/login` | Current user, profile, Google sign-in |
| `GET/POST /collections` · `GET/PATCH/DELETE /collections/{id}` | Collections |
| `POST /collections/{id}/documents` · `GET /collections/{id}/documents` | Upload (202 + background processing), list with status |
| `GET/DELETE /documents/{id}` · `GET /documents/{id}/file` · `GET /documents/{id}/pages?page=n` | Status, original file, page text |
| `POST/GET /conversations` · `GET/PATCH/DELETE /conversations/{id}` · `GET /conversations/{id}/messages` | Chat history |
| `POST /conversations/{id}/ask` | Ask a question: Server-Sent Events stream |
| `GET /usage` · `GET /health` | Today's usage vs limits; service health |

## Security notes

- Passwords hashed with bcrypt. JWTs live in httpOnly cookies (unreadable by JavaScript). Logout bumps a per-user token version, invalidating every token on every device.
- CSRF: state-changing requests must come from a trusted `Origin` or carry `X-Requested-With`.
- Uploads are checked by extension **and** file signature, size-limited, and stored privately; files are only served through the authenticated API.
- Every query is scoped to the signed-in user; other users' resources return 404.
- Retrieved document text is treated as data; the prompt tells the model to ignore instructions inside it.

## Known limitations

- Scanned PDFs (images without a text layer) need OCR first; they fail with a clear message.
- Follow-up questions retrieve using the latest question only (the model still sees recent history).
- Deleting a document keeps old answers' text, but their citations to it can no longer be opened.
