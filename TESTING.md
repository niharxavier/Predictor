# Testing Predictor through the redesign

The first scenario asks whether an interview decision will arrive before a confirmed offer deadline. Keep the observable behavior stable while replacing the simulation engine. Avoid assertions about persona count, platform, number of rounds or exact prose.

## Local checks

Use synthetic fixtures only. From integration-service with its Python dependencies installed, run `python -m unittest discover -s tests -v`. The API suite needs FastAPI, a compatible Starlette, httpx, PyJWT and Supabase. It mounts the prediction router in memory. Storage, successful authentication and worker execution are replaced. A missing token exercises the real auth dependency.

From frontend with dependencies installed, run `node node_modules/typescript/bin/tsc --noEmit --incremental false` and `node tests/chat-smoke.cjs`. Set CHROME_BIN to a Chromium executable if needed. For example in PowerShell:

```powershell
$env:CHROME_BIN = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
node tests/chat-smoke.cjs
```

The smoke test mounts ChatInterface and its API client in a fresh browser profile. It checks request order, auth header, submission, loading, terminal text and input recovery. Fetch and Supabase sessions are synthetic. It skips Next.js routing, proxy, global styles and real sign-in.

## Coverage backlog

- [x] Reproduce the first-15 retrieval miss. Check ranking stability and no matches.
- [x] Check missing login, owner-scoped lookup, job dispatch, unfinished results and completed responses.
- [x] Test the deadline reference rule and scorer, including an unexpected outcome and missing information.
- [x] Render successful and failed chat flows with the real client and mocked transport.
- [x] Run the real local collector against two user directories. Check invalid filters, duplicate sources and linked paths.
- [ ] Check long documents and edits in the real collector.
- [ ] Run a disposable database with two users. Check read, list, cancel and cached data after logout and account changes.
- [ ] Inject a stalled worker, failed stage, duplicate request and restart. Verify exactly one final result and no false success.
- [ ] Connect the real Next.js proxy to FastAPI with fake downstream services. Test create, poll, refresh and reopen from history. Verify a 202 cannot appear as a completed report.
- [ ] Check readable report text instead of serialized JSON, evidence links, missing sources, invalid sessions, retry and network outage.
- [ ] Capture mobile and desktop screenshots with production CSS. Check keyboard focus, contrast, long text overflow and loading announcements.
- [ ] Run deterministic checks on pull requests. Run optional live model comparisons separately with explicit cost limits.

## Forecast evaluation protocol

1. Freeze a snapshot at question time. Include only facts available then. Exclude future messages, revised dates and observed labels from retrieval and prompts. Split by scenario family and time before tuning.
2. Define a binary outcome using actual timestamps. A decision must arrive strictly before the confirmed cutoff. Treat unresolved observations as unlabeled. A request for an extension alone does not move the cutoff.
3. Feed the same snapshots to a simple date rule, a retrieval-backed model and any proposed alternative. Each returns a probability or abstains. Keep the outcome separate. The current reference rule only compares timestamps and emits zero or one.
4. Report coverage (answered / eligible) alongside Brier score (mean squared probability error, lower is better). Compare on shared answered cases and report counts. Break down by missing evidence, conflict and revised deadlines. Never reward a system for silently skipping hard cases.
5. Separately grade citations, unsupported claims, constraint violations and alternative options. A known outcome for one choice cannot validate what would have happened under another choice.
6. Repeat stochastic runs with fixed input snapshots. Record model version, runtime, cost and variance. Publish aggregate results and synthetic examples only. No claims of real accuracy from fixture tests.

## Release checks

Require passing deterministic checks, no tested cross-user disclosure and no false completion after failure. Track top-five retrieval hits separately from forecast accuracy. Before changing the default predictor, review held-out results, coverage, latency and failures against the baseline. Document inconclusive comparisons.
