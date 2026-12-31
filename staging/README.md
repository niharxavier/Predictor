# Run Predictor staging locally

Use a clean checkout of trusted code with submodules initialized and Docker
Compose 2.24.4 or newer. Keep this stack private. Only the Next.js port is
published, on loopback. The GitHub environment is a deployment restriction,
not a hosted server. Pull requests never need these credentials.

1. Use a **separate** Supabase project. Apply the [schema](../supabase/migrations/20260530_init_multitenant.sql)
   and subsequent migrations in order. Configure Google OAuth with the staging
   project's callback URL and allow http://127.0.0.1:3100 as the Supabase redirect.
   Enable Gmail, Drive and Calendar APIs and their read-only scopes. Restrict
   the Google test audience to your account. Use the same staging Google OAuth
   client for Supabase and the backend.
2. Create an ignored `staging.env` in the repository root. Use the staging project's
   URL, publishable key and server secret key for `STAGE_SUPABASE_URL`,
   `STAGE_ANON_KEY` and `STAGE_SERVICE_KEY`. Set `STAGE_OWNER` to your Google
   email and `STAGE_ROOT_KEY` to a new random OpenViking key. Never copy production
   database values. Compose checks presence only. Verify the project reference
   differs from production before starting.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `OPENAI_API_KEY`,
   `ANTHROPIC_API_KEY`, `LLM_API_KEY`, `LLM_BASE_URL` (HTTPS OpenAI-compatible
   base including the version path) and `LLM_MODEL_NAME` in the same file.
   Use provider budgets. Shell variables take precedence over the env file.
   Warnings for unused base compose variables are expected. Do not publish
   resolved config, server logs, tokens or provider responses.

```sh
docker compose --env-file staging.env -p predictor-staging -f docker-compose.yml -f compose.staging.yml config --quiet
docker compose --env-file staging.env -p predictor-staging -f docker-compose.yml -f compose.staging.yml up -d --build
```

Open http://127.0.0.1:3100/staging and sign in. Return to that path after
the normal redirect and provisioning. **Check services** verifies the current
user's Supabase provisioning, uses stored Google credentials to list at most one
ID per source, calls both engine health endpoints and makes one fixed chat
completion request with a 32-token output limit. An empty Google collection
is valid. A failed check blocks the simulation button. The email allowlist
protects this probe only. Normal app routes still use their own authentication.

**Run one paid simulation** starts one synthetic job via the normal Next.js
proxy, FastAPI, Supabase and MiroFish. It passes an empty source list, polls for
up to 90 minutes and verifies the matching nonempty report and completed history
entry. One round can trigger several model calls. Timeout or closing the page
does not cancel the worker. Check history before retrying.

This checks service access separately from prediction. It does not test real
document ingestion, embeddings, evidence relevance or forecast quality.
To test ingestion separately, use a dedicated Google test account containing
only synthetic examples. In the app, ingest one uniquely named fixture per
source, ask a question referencing it and verify the source in the result.
Do not bulk-ingest a personal account as a smoke test.

Stop with the same Compose command replacing `up -d --build` with `down`.
Named volumes and Supabase records (including OAuth tokens) persist. Keep the
same volume set with its staging database so provisioning keys stay paired.
Revoke the staging Google grant and retire the dedicated project when finished.
