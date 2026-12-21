# Predictor

Predictor explores “what if” questions using evidence from your email, calendar and files. The current app builds a knowledge graph and runs a multi-agent simulation. The winter build adds a faster path for questions that can be answered with dates and rules.

## Try the offer deadline demo

**Can I wait for my interview result before my offer expires?** Northstar needs an answer by Dec 14. Orbit expects to respond on Dec 16. What changes if Northstar gives you more time?

![Predictor compares accepting, waiting and asking for more time. The offer expires two days early, then on the estimated result date, then two days later.](docs/offer-demo.gif)

**[Open the demo file](frontend/public/demo.html)** on GitHub and select **Download raw file**, then open it in your browser. From a clone, open `frontend/public/demo.html` directly. With the frontend running, visit [/demo.html](http://localhost:3000/demo.html).

1. Move the proposed deadline. Until Northstar approves it, Dec 14 still applies.
2. Check **Assume written approval** and try Dec 16. The result could arrive after the 5 PM cutoff.
3. Move to Dec 18. Waiting now leaves two calendar days if Orbit responds on time.

The preview uses synthetic documents and local date comparisons. It runs offline without credentials, model calls or access to your accounts. The full app still uses the simulation pipeline below.

## Target architecture

The goal is to reuse evidence across questions and choose the simplest method that fits each decision. Changing a deadline should update only the options that depend on it.

```mermaid
flowchart TD
    A["Gmail, Calendar and Drive"] --> B["Per-user document store"]
    B --> C["Extract dated facts from changed documents"]
    C --> D["Facts with source IDs and validity dates"]
    Q["Question or edited assumption"] --> E["Rank relevant evidence for this user"]
    D --> E
    E --> F{"Enough reliable evidence?"}
    F -->|No| G["Show missing or conflicting facts"]
    F -->|Yes| H{"What determines the outcome?"}
    H -->|Dates and constraints| I["Compare options with rules"]
    H -->|People and interactions| J["Run a checkpointed simulation"]
    J -->|Completed| K["Report with sources and assumptions"]
    J -->|Failed or stopped| L["Show status and recovery options"]
    I --> K
```

## Winter build progress

**8 of 30 tasks complete** · Dec 21, 2026 · [Daily checklist and test results](WINTER_PLAN.md)

| Milestone | Verified tasks | Status |
| --- | ---: | --- |
| Find relevant evidence | 7 / 7 | Complete · ranked retrieval found a labeled source in the top five for 19 of 20 questions, up from 3 of 20 |
| Make runs reliable | 1 / 7 | In progress · failed, stopped and timed-out simulations no longer produce success reports |
| Reuse facts across questions | 0 / 7 | Planned · track revisions, conflicts and invalidation |
| Compare options | 0 / 7 | Offline prototype above · backend and frontend integration pending |
| Final review | 0 / 2 | Planned · clean run and published evaluation |

The tracker counts checked tasks in the winter plan. The retrieval benchmark measures source selection on a synthetic inbox. It does not measure forecast accuracy.

## How it works

Today, the Next.js frontend sends authenticated requests to FastAPI. The service verifies the Supabase session, retrieves the user's context from OpenViking and runs MiroFish. Supabase stores run status and reports.

### The prediction pipeline

When an authenticated user POSTs a question to `/api/predict`, the integration service records a `simulations` row and runs this in the background (see [`prediction.py`](integration-service/app/routers/prediction.py)):

1. **Collect context** — pull the user's relevant stored data from their isolated OpenViking namespace (falls back to a generic scenario context if the user has ingested nothing yet).
2. **Generate ontology** — MiroFish derives entity/relationship types from the context + query.
3. **Build graph** — MiroFish extracts entities and relationships into a knowledge graph (with a fallback minimal graph if extraction yields nothing).
4. **Create simulation** — instantiate a simulation from the graph.
5. **Prepare** — generate agent personas from the graph entities.
6. **Start** — run the multi-agent social simulation (Reddit-style platform, 10 rounds by default).
7. **Report** — generate a structured markdown prediction report from the simulation transcript.
8. **Persist** — store the report on the `simulations` row; the frontend polls for status and renders results.

## Tech stack

| Component | What it is | Tech | Port |
|---|---|---|---|
| **frontend** | User-facing app (login, ask, voice, data, simulations) | Next.js 14 (App Router), React, Tailwind | 3000 |
| **integration-service** | Auth, orchestration, ingestion, the public API | FastAPI, PyJWT (JWKS), Supabase client | 8000 |
| **MiroFish** | Prediction engine: ontology, graph, agent simulation, report | Flask backend + Vue 3 admin UI | 5001 |
| **OpenViking** | Per-user context database / vector store | Bundled service | 1933 (HTTP), 1833 (AGFS) |
| **Supabase** | Auth (Google OAuth) + Postgres (users, keys, tokens, sims) | Managed (external) | — |
| **LLM** | Reasoning + agent behavior | OpenAI-compatible API (`LLM_*`); Anthropic for OpenViking; OpenAI Whisper for voice | — |

### Multi-tenant model

- Auth is **Supabase Google OAuth**. The browser holds the session; every API call sends `Authorization: Bearer <jwt>`.
- The integration service verifies those JWTs against Supabase's JWKS endpoint ([`security.py`](integration-service/app/security.py)) — asymmetric (ES256/RS256), no shared secret.
- On first sign-in the frontend calls `POST /api/users/me/bootstrap`, which mints a dedicated **OpenViking user** for that Supabase user and stores its secret key in Postgres. All downstream OpenViking calls are scoped to that user, and local fallback files are namespaced per user.
- Postgres schema ([`supabase/migrations/20260530_init_multitenant.sql`](supabase/migrations/20260530_init_multitenant.sql)): `oauth_tokens`, `openviking_keys`, `simulations`, `ingestion_jobs`. RLS is on; secret tables have **no** client policies (service-role only), and users can read only their own `simulations`/`ingestion_jobs` rows.

## Getting started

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

The browser talks to the API through the frontend's `/backend` path, which Next.js rewrites to the integration service inside the Docker network — so you only ever expose port 3000 publicly.

## Using the app

Sign in with Google, then use the four tabs:

- **Ask Question** — type a "what if" question and run a prediction. The simulation takes several minutes; the UI polls for progress and renders the report when done.
- **Voice Input** — record a voice note; it's transcribed (Whisper) and stored as context.
- **Data Sources** — connect/import personal data (see limitations below).
- **Simulations** — browse your past runs and open their reports.

## API reference

All routes are under the integration service (`:8000`) and—except health—require a valid Supabase JWT.

| Method | Path | Purpose |
|---|---|---|
| GET  | `/api/health` | Service health (public) |
| GET  | `/api/users/me` | Current user |
| POST | `/api/users/me/bootstrap` | Provision the user's OpenViking account (idempotent) |
| POST | `/api/predict` | Start a prediction run |
| GET  | `/api/predict/list` | List the user's runs |
| GET  | `/api/predict/{id}/status` | Run status |
| GET  | `/api/predict/{id}/results` | Run report |
| POST | `/api/ingest/{email,slack,notion,calendar}` | Ingest a data source |
| GET  | `/api/ingest/status` | Ingestion job status |
| POST | `/api/voice/upload` | Upload + transcribe a voice note |
| GET  | `/api/voice/transcripts` | List transcripts |
| GET/POST | `/api/auth/{google,slack,notion}/...` | OAuth connect/callback/disconnect |

Full, always-current schema: http://localhost:8000/docs

## Project structure

```
Predictor/
├── frontend/                     # Next.js user-facing app
│   ├── app/                      # App Router (page.tsx gates on auth)
│   ├── components/               # Chat, Voice, DataSources, Simulations, Login…
│   └── lib/                      # supabase.ts, auth.tsx, api.ts
│
├── integration-service/          # FastAPI orchestration + auth layer
│   └── app/
│       ├── routers/              # users, auth, ingest, prediction, voice
│       ├── connectors/           # gmail, calendar, slack, notion
│       ├── services/             # mirofish_client, openviking_client/admin, supabase_client
│       └── security.py           # Supabase JWT (JWKS) verification
│
├── MiroFish/                     # Prediction engine (Flask backend + Vue admin UI)
│   └── backend/app/              # graph build, simulation, report APIs
│
├── OpenViking/                   # Context database (per-user namespaces)
│
├── supabase/migrations/          # Postgres schema (run in Supabase SQL Editor)
├── docker-compose.yml            # Orchestrates all four services
└── .env                          # Single source of truth (gitignored)
```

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
The infrastructure redesign prioritizes retrieval, reliable orchestration and
measured forecast behavior; synthetic checks do not establish real-world accuracy.

Each service can run on its own, but Docker Compose is the supported path. For iterating on one service:

```bash
# Frontend
cd frontend && npm install && npm run dev

# Integration service
cd integration-service && pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000
```

(OpenViking and MiroFish are easiest to run via their Docker images from compose.)

## Current status & limitations

- **Prediction pipeline:** working end-to-end and validated (ontology → graph → simulation → report).
- **UI:** the live frontend is a multi-page app under `app/(app)/` — Dashboard, Simulator, Simulations, Causality Tree, Data Connectors, and Agents — wrapped in a shared shell with an auth gate.
- **Per-user Google ingestion:** Gmail / Calendar / Drive are authorized by the Supabase Google sign-in and ingested per user (tokens stored in `oauth_tokens`, refreshed server-side). Slack and Notion remain on the older single-user connect flow.
- **Report language:** reports, agent personas, and the chat-with-report follow the query's language (English by default; Chinese for a CJK query; `REPORT_LANGUAGE` overrides).
- **Causality Tree (v1):** renders entities + relationships as a structured list; an interactive graph canvas is a planned follow-up.

## Acknowledgments

Built on two third-party engines: **OpenViking** (context database, Volcengine) and **MiroFish** (multi-agent simulation, Shanda). See the `LICENSE`/`README` files inside `OpenViking/` and `MiroFish/` for their respective terms.
