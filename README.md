# Predictor

Predictor helps compare personal decisions. Try the offline examples below. The project is moving from a simulation-based app toward a personal knowledge graph that connects each option to its supporting evidence.

## Try the interactive demo

![Predictor explores a new commute, adjusts a Lisbon savings plan, estimates study time and checks whether a running club fits around Friday dinner.](docs/predictor-demo.gif)

**[Open the demo file](frontend/public/demo.html)** and select **Download raw file** on GitHub, or open `frontend/public/demo.html` from a clone. With the frontend running, visit [localhost:3000/demo.html](http://localhost:3000/demo.html).

- **Explore a sample.** Pick Career, Travel, Learning or Social life. Read the fictional evidence, then change an assumption. For example, raising the Lisbon deposit from $175 to $250 a month turns a $200 shortfall into a $100 buffer.
- **Ask your own question.** Type any question. Offline, compare two choices by rating them against two priorities. Move the slider to see when the preferred option changes. The scores come from your ratings.
- **Run a prediction.** In the running app, select **Review this question in the full simulator**. Sign in if needed, review the draft and submit it. Only the question carries over. The offline demo makes no model calls.

## Target architecture

The planned decision engine will read a small part of the saved graph for each question. Only an explicit [Sync button](https://github.com/niharxavier/Predictor/issues/8) will trigger full reconciliation. This feature is planned after the core decision path. Questions and schedules will never trigger a full sync.

```mermaid
flowchart TD
    A["User clicks Sync · planned"] --> B["Check authorized sources and extract changes"]
    B --> C["Personal graph of facts, entities and events"]
    C --> D["Select relevant relationships and source excerpts"]
    Q["Question and assumptions"] --> D
    D --> E["Evaluate dates, costs and constraints"]
    E --> F["Compare alternatives with evidence and uncertainty"]
    E --> G["Flag gaps or abstain"]
```

## Winter build progress

**20 of 30 tasks checked in this revision** · Jan 2, 2027 · [Checklist and evidence](WINTER_PLAN.md)

| Milestone | Checked | Scope |
| --- | ---: | --- |
| Find evidence | 7 / 7 | 19/20 top-five source hits versus 3/20 by filename on a synthetic inbox |
| Make runs reliable | 7 / 7 | Local checkpoint, retry and restart tests with a fake report service |
| Build the evidence graph | 6 / 7 | [SQLite store](integration-service/app/services/evidence_graph.py) with historical queries, conflict detection, source invalidation and cited subgraphs |
| Compare decisions | 0 / 7 | Static offline examples only. Graph-backed decisions are planned |
| Final review | 0 / 2 | Clean checks and evaluation pending |

Master through Jan 1 covers 19 tasks. This revision adds offline graph retrieval and evidence checks. Retrieval hits measure source selection, not prediction accuracy.

## How it works

The current authenticated app still uses MiroFish for compatibility. Next.js calls [FastAPI](integration-service/app/routers/prediction.py), which verifies the session, ranks the user's OpenViking context and starts a simulation. Supabase stores status and results. The graph store is separate from that route and the offline demo. The new path will reuse retrieval, source IDs, user isolation and job controls without launching a social simulation.

## Tech stack

| Component | What it is | Tech | Port |
|---|---|---|---|
| **frontend** | User-facing app (login, ask, voice, data, simulations) | Next.js 14 (App Router), React, Tailwind | 3000 |
| **integration-service** | Auth, orchestration, ingestion, the public API | FastAPI, PyJWT (JWKS), Supabase client | 8000 |
| **MiroFish** | Legacy simulation and reporting | Flask backend + Vue 3 admin UI | 5001 |
| **OpenViking** | Per-user context database / vector store | Bundled service | 1933 (HTTP), 1833 (AGFS) |
| **Supabase** | Auth (Google OAuth) + Postgres (users, keys, tokens, sims) | Managed (external) | — |
| **LLM** | Reasoning + agent behavior | OpenAI-compatible API (`LLM_*`); Anthropic for OpenViking; OpenAI Whisper for voice | — |

### Multi-tenant model

- Auth is **Supabase Google OAuth**. The browser holds the session; every API call sends `Authorization: Bearer <jwt>`.
- The integration service verifies those JWTs against Supabase's JWKS endpoint ([`security.py`](integration-service/app/security.py)) — asymmetric (ES256/RS256), no shared secret.
- On first sign-in the frontend calls `POST /api/users/me/bootstrap`, which mints a dedicated **OpenViking user** for that Supabase user and stores its secret key in Postgres. All downstream OpenViking calls are scoped to that user, and local fallback files are namespaced per user.
- Postgres schema ([`supabase/migrations/20260530_init_multitenant.sql`](supabase/migrations/20260530_init_multitenant.sql)): `oauth_tokens`, `openviking_keys`, `simulations`, `ingestion_jobs`. RLS is on; secret tables have **no** client policies (service-role only), and users can read only their own `simulations`/`ingestion_jobs` rows.

## Getting started with the compatibility app

The offline demo and standalone graph tests need no credentials. The following setup is for the full app and can incur external service costs.

### Prerequisites

- Docker & Docker Compose
- A Supabase project (free tier is fine) with Google OAuth configured
- An OpenAI-compatible LLM API key (used by MiroFish) and an Anthropic API key (used by OpenViking)

### 1. Supabase setup (one time)

1. Create a Supabase project.
2. In **SQL Editor**, run [`supabase/migrations/20260530_init_multitenant.sql`](supabase/migrations/20260530_init_multitenant.sql).
3. Enable the **Google** auth provider (Authentication → Providers) and add your Google OAuth client ID/secret. Set the redirect URL to your Supabase callback. Request the Gmail/Calendar/Drive readonly scopes if you plan to use ingestion.
4. Grab the project URL, the anon key, and the service-role key.

### 2. Configure `.env`

There is a **single root `.env`** that all services read (it is gitignored — never commit it). Required values:

```env
# LLM used by MiroFish (OpenAI-compatible)
LLM_API_KEY=...
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL_NAME=gpt-4o-mini

# Used by OpenViking + integration-service
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...            # voice transcription (Whisper)

# OpenViking
OPENVIKING_ROOT_API_KEY=...
OPENVIKING_ACCOUNT_ID=predictor

# Supabase — server side (integration-service)
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...

# Supabase — client side (frontend, baked at build time)
NEXT_PUBLIC_SUPABASE_URL=https://<project>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=...

# Google OAuth (for data-source connectors)
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...

# Optional data sources
SLACK_BOT_TOKEN=xoxb-...
NOTION_API_KEY=secret_...
```

### 3. Run

```bash
docker compose up -d
docker compose ps          # wait for all services healthy
```

- Frontend: http://localhost:3000
- API (Swagger): http://localhost:8000/docs
- MiroFish: http://localhost:5001
- OpenViking: http://localhost:1933

The browser talks to the API through the frontend's `/backend` path, which Next.js rewrites to the integration service inside the Docker network — Compose also publishes backend ports on the host. Keep them private.

## API reference

Selected integration-service routes on port 8000. Use a Supabase session for protected operations.

| Method | Path | Purpose |
|---|---|---|
| GET  | `/api/health` | Service health (public) |
| GET  | `/api/users/me` | Current user |
| POST | `/api/users/me/bootstrap` | Provision the user's OpenViking account (idempotent) |
| POST | `/api/predict` | Start a prediction run |
| GET  | `/api/predict/list` | List the user's runs |
| GET  | `/api/predict/{id}/status` | Run status |
| GET  | `/api/predict/{id}/results` | Run report |
| POST | `/api/ingest/{email,slack,notion,calendar,drive}` | Ingest a data source |
| GET  | `/api/ingest/status` | Ingestion job status |
| POST | `/api/voice/upload` | Upload + transcribe a voice note |
| GET  | `/api/voice/transcripts` | List transcripts |
| GET | `/api/auth/{google,slack,notion}/connect` | Start OAuth |
| POST | `/api/auth/disconnect/{service}` | Disconnect a service |

Full, always-current schema: http://localhost:8000/docs

## Live staging

Use [the staging guide](staging/README.md) to test the authenticated app on
loopback with a separate Supabase project. Google checks request IDs only.
The optional one-round simulation excludes all personal sources and can incur
multiple charges. The six PR checks stay offline. The GitHub staging environment
is restricted to master and does not host the local stack.

## Local development

For credential-free development and automated checks, start with [TESTING.md](TESTING.md).
Use Python 3.11 in an isolated environment and Node 22. Backend dependencies are
hash-locked; install with `python -m pip install --require-hashes -r requirements.txt`
from `integration-service`, then run `python scripts/run_tests.py all`.
From `frontend`, use `npm ci`, `npm run typecheck`, `npm run test:smoke` and
`npm run build`. Production builds bundle the locked Inter font locally.

Development goes through feature branches and pull requests targeting `master`.
The six independent CI checks cover API contracts, forecast reference fixtures,
context isolation, TypeScript, browser smoke tests and production compilation.
The backend suite also discovers graph and recovery tests.

Each service can run on its own, but Docker Compose is the supported path. For iterating on one service:

```bash
# Frontend
cd frontend && npm install && npm run dev

# Integration service
cd integration-service && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000
```

(OpenViking and MiroFish are easiest to run via their Docker images from compose.)

## Current status & limitations

- The offline demo uses fictional inputs and local calculations. It does not verify a live deployment.
- The offline graph skips unchanged text and accepts records from a supplied extractor. Historical views flag differing confirmed deadline values linked to the same entity or event. Confirmed deletions hide affected evidence and dependent links from current views. Failed reads flag the source and preserve evidence. Retrieval follows up to two outgoing hops from a chosen record and flags incomplete results. It still loads the owner's full snapshot. Automatic extraction, manual sync and graph-backed recommendations remain planned.
- Restart tests use sequential local workers and a fake service that deduplicates writes. Live recovery and real-world forecast accuracy remain unverified.

## Acknowledgments

Built on two third-party engines: **OpenViking** (context database, Volcengine) and **MiroFish** (multi-agent simulation, Shanda). See the `LICENSE`/`README` files inside `OpenViking/` and `MiroFish/` for their respective terms.
