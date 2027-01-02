# Testing Predictor through the redesign

## Required gate for functional commits

1. Before every feature, behavior change or fix, name a test that directly asserts
   the expected result. If none exists, add one to automatic discovery in the
   same commit as the implementation. A separate test commit must pass on its own.
2. Demonstrate the regression where feasible against the old behavior or a
   disposable mutation. Run the targeted test and relevant suites locally before
   publishing. If they fail or cannot run, fix the problem or hold the functional
   change. Never skip, remove or weaken assertions to pass.
3. After the final push, match the PR head SHA and verify all six hosted jobs
   below before calling the change green or ready. Report names, commands,
   results, CI state and limits of synthetic versus live testing. For docs-only
   edits check accuracy and links, and label them as documentation.

Backend discovery runs every `tests/test_*.py` through `scripts/run_tests.py all`.
Keep graph tests and future synthetic sync tests there. From integration-service,
run `python -m unittest discover -s tests -p test_evidence_graph.py -v` for
linked records, deadline conflicts, scoped replacements, observation cutoffs, owner isolation, change detection,
reversions, empty results, rollback after invalid evidence, confirmed deletion,
independent corroboration, failed reads and restoration after deletion.
The same suite checks two-hop traversal, cycles, citation coverage, strict
record budgets and selective invalidation after an offer changes.
Sync is planned. When implemented, test [issue #8](https://github.com/niharxavier/Predictor/issues/8)
including the absence of automatic sync on questions.

## Local checks

Use Python **3.11** and Node **22**, matching CI. No application credentials, Docker services, personal files, paid model calls or live Supabase are needed. Install into a new virtual environment instead of changing a shared Python installation.

From the repository root in PowerShell:

```powershell
cd integration-service
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.txt
python -m pip check
python scripts/run_tests.py all
python scripts/run_tests.py forecast
python scripts/run_tests.py context
python scripts/check_detection.py all
python scripts/check_detection.py forecast
python scripts/check_detection.py context
deactivate
```

On Linux/macOS, replace the environment creation and activation commands with `python3.11 -m venv .venv` and `source .venv/bin/activate`. If Windows cannot create symbolic links, enable Developer Mode or use WSL; do not skip the link isolation assertions. CI runs these tests on Linux without skipping them.

The runner discovers tests from the real source tree, changes into a disposable directory, removes inherited credentials, disables dotenv loading, and rejects outbound socket connections (even if application code catches the exception). Zero discovered tests and skipped tests fail the run. API tests mount the prediction router in memory; storage, successful authentication and workers are fakes. Missing-token requests exercise the real auth dependency. The `all` group discovers **every** `test_*.py`, so new test modules cannot silently escape CI.

The original command, `python -m unittest discover -s tests -v`, still works from `integration-service` with the virtual environment active. Prefer the guarded runner above for local and automated work.

From `frontend`:

```powershell
npm ci
npm run typecheck
npm run test:smoke
npm run test:smoke:detection
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:NEXT_PUBLIC_SUPABASE_URL = 'https://predictor-test.invalid'
$env:NEXT_PUBLIC_SUPABASE_ANON_KEY = 'synthetic-ci-anon-key'
npm run build
node tests/check-static-detection.cjs typecheck
node tests/check-static-detection.cjs build
```

On Linux/macOS use `export NAME=value` for those three variables. They are synthetic build inputs, not usable credentials. Run these commands in a checkout without personal `.env*` files. The underlying typecheck command is `node node_modules/typescript/bin/tsc --noEmit --incremental false`; the browser command is `node tests/chat-smoke.cjs`. Set `CHROME_BIN` before running smoke tests when Chrome is unavailable. On Windows:

```powershell
$env:CHROME_BIN = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
node tests/chat-smoke.cjs
```

The smoke test mounts ChatInterface and its API client in a fresh browser profile. It checks request order, auth header, submission, loading, terminal text and input recovery. Fetch and Supabase sessions are synthetic. It skips Next.js routing, proxy, global styles and real sign-in.

## Dependency updates

`integration-service/requirements.in` contains direct dependencies and compatibility constraints. `requirements.txt` is the generated, fully pinned transitive lock with package hashes and platform markers. Both local installs, Docker and CI consume this lock. FastAPI 0.121.3 requires `starlette>=0.40.0,<0.51.0`; the lock uses Starlette 0.50.0. Installing Starlette 1.3.1 into that environment causes the reported `Router.__init__(on_startup=...)` failure. Do not use `--no-deps` or repair a shared environment piecemeal.

To update dependencies deliberately, install `uv==0.9.18` in a separate tool environment, edit `requirements.in`, then run from the repository root:

```sh
uv pip compile integration-service/requirements.in --universal --python-version 3.11 --generate-hashes --default-index https://pypi.org/simple --output-file integration-service/requirements.txt
```

Review the lock diff, install it into a fresh Python 3.11 environment, run `pip check` and all tests, and verify the Linux CI installation before merging. Keep `frontend/package-lock.json` committed and use `npm ci`; update dependencies through a reviewed PR. These compatibility checks are not a comprehensive dependency security audit.

## GitHub Actions

Initial hosted validation: all six jobs, including their negative controls, passed
on [run 49630299792](https://github.com/niharxavier/Predictor/actions/runs/49630299792)
for commit `d263fd4`. Full discovery ran 20 tests, forecast evaluation ran three
and context isolation/retrieval ran eleven. This is a dated baseline, not a claim
that future commits have passed; always inspect the latest PR SHA.

`.github/workflows/ci.yml` runs on every PR targeting `master` (including drafts) and every push to `master`. There are no path filters. The six independent jobs have stable names, ten-minute timeouts, read-only repository permissions, dependency caches keyed by lockfiles, and cancellation of outdated runs. Actions are pinned to commit SHAs. No repository secrets are provided.

| Required check name | What it validates | Local command |
| --- | --- | --- |
| Backend unit and API tests | Full discovery including graph records, worker recovery, dependency compatibility, API ownership and response contracts | `python scripts/run_tests.py all` |
| Prediction and forecast evaluation | Timestamp boundary, confirmed extensions, abstention coverage and Brier scoring | `python scripts/run_tests.py forecast` |
| Context retrieval and isolation | Lexical ranking, two users, invalid filters, duplicate sources, symbolic and hard links | `python scripts/run_tests.py context` |
| Frontend TypeScript validation | Type safety across the frontend | `npm run typecheck` |
| Frontend browser smoke tests | Successful and failed chat flows in headless Chromium, authenticated requests and input recovery | `npm run test:smoke` |
| Frontend production build | Production compilation, Next.js validation and page generation with synthetic configuration | `npm run build` |

The backend jobs also run `check_detection.py` against disposable source copies. They deliberately break completed-status translation, the strict deadline boundary, or relevance ordering and require the expected assertion to fail. The browser job deliberately removes the auth header from its in-memory bundle and requires the normal smoke command to fail. A broken mutation target, import error or browser startup failure cannot count as successful regression detection.

TypeScript and build jobs also create a uniquely named temporary TypeScript file with an intentional type error, require the real command to reject that exact error, and remove the file in `finally`. Run these detection commands sequentially, not alongside another frontend build or typecheck. Inter is bundled from the locked font package, so compilation does not fetch Google Fonts. A detection build intentionally ends in failure internally; the wrapper succeeds only when it observes the expected rejection and does not produce a deployable build artifact.

Forecast fixtures test the reference rule and scoring protocol, **not** real-world predictive accuracy or the live MiroFish engine. Live model evaluations and end-to-end services remain separate, opt-in work with explicit cost limits.

## Diagnose a failed check

1. Open the PR's Checks tab and the failing job, or run `gh pr checks 1` and `gh run view RUN_ID --log-failed`.
2. Confirm the run's head SHA matches the latest pushed commit. A canceled older run is not evidence that the new commit passed.
3. Reproduce the exact job command using the locked dependencies and matching Python/Node versions. Start with `python -m pip check` for backend import failures, or `npm ci` for frontend dependency failures.
4. Fix the implementation or fixture setup when justified. Do not weaken assertions, skip isolation tests, add `continue-on-error`, or supply live credentials to make a required check pass.
5. For detection failures, inspect the named mutation and expected failing test. Update a stale mutation only when the equivalent behavior is still tested.
6. Commit the fix, push to the PR branch and inspect the new GitHub run. Rerun without changes only for a demonstrated transient infrastructure failure.

## Branches and agent workflow

Read `README.md`, `ARCHITECTURE.md`, `ASTRA_HANDOFF.md` when available, `WINTER_PLAN.md` and this file before implementation. Inspect `git status --short --branch`, remote refs and existing PRs. Preserve local edits and untracked files; use a separate worktree when they overlap remote development work.

For a new task, fetch `origin`, create `codex/<short-task>` from the intended base, make focused commits, run relevant local checks and push with `git push -u origin codex/<short-task>`. Open a PR targeting `master` with the problem, behavior change, validation and limitations. When explicitly continuing an existing PR, use its head branch and verify that no remote commits are lost. Stage named files instead of indiscriminately adding the whole workspace. Never commit credentials or personal fixtures.

After every final push, verify all six checks on the actual PR and latest commit. Diagnose failures autonomously and report exact results. Never push directly to `master`, force-push, bypass protection, merge or deploy without the owner's authorization. Leave draft PRs as drafts unless asked to mark them ready.

The active **Protect Master** ruleset must retain force-push and deletion blocks, required PRs, conversation resolution, zero required approving reviews, all three merge methods and its existing bypass policy. Add required status checks only after they have succeeded on GitHub. To configure manually: repository **Settings → Rules → Rulesets → Protect Master → Require status checks to pass**, add the six exact names above with GitHub Actions as their source, enable up-to-date branches, and save. Do not replace the other rules.

## Coverage backlog

- [x] Reproduce the first-15 retrieval miss. Check ranking stability and no matches.
- [x] Check missing login, owner-scoped lookup, job dispatch, unfinished results and completed responses.
- [x] Test the deadline reference rule and scorer, including an unexpected outcome and missing information.
- [x] Render successful and failed chat flows with the real client and mocked transport.
- [x] Run the real local collector against two user directories. Check invalid filters, duplicate sources and linked paths.
- [ ] Check long documents and edits in the real collector.
- [ ] Run a disposable database with two users. Check read, list, cancel and cached data after logout and account changes.
- [x] Exercise stalled and failed runs, duplicate requests and process restarts with synthetic adapters. Verify one published report per recovered job.
- [ ] Connect the real Next.js proxy to FastAPI with fake downstream services. Test create, poll, refresh and reopen from history. Verify a 202 cannot appear as a completed report.
- [ ] Check readable report text instead of serialized JSON, evidence links, missing sources, invalid sessions, retry and network outage.
- [ ] Capture mobile and desktop screenshots with production CSS. Check keyboard focus, contrast, long text overflow and loading announcements.
- [x] Run deterministic checks on pull requests. Run optional live model comparisons separately with explicit cost limits.

## Forecast evaluation protocol

1. Freeze a snapshot at question time. Include only facts available then. Exclude future messages, revised dates and observed labels from retrieval and prompts. Split by scenario family and time before tuning.
2. Define a binary outcome using actual timestamps. A decision must arrive strictly before the confirmed cutoff. Treat unresolved observations as unlabeled. A request for an extension alone does not move the cutoff.
3. Feed the same snapshots to a simple date rule, a retrieval-backed model and any proposed alternative. Each returns a probability or abstains. Keep the outcome separate. The current reference rule only compares timestamps and emits zero or one.
4. Report coverage (answered / eligible) alongside Brier score (mean squared probability error, lower is better). Compare on shared answered cases and report counts. Break down by missing evidence, conflict and revised deadlines. Never reward a system for silently skipping hard cases.
5. Separately grade citations, unsupported claims, constraint violations and alternative options. A known outcome for one choice cannot validate what would have happened under another choice.
6. Repeat stochastic runs with fixed input snapshots. Record model version, runtime, cost and variance. Publish aggregate results and synthetic examples only. No claims of real accuracy from fixture tests.

## Release checks

Require passing deterministic checks, no tested cross-user disclosure and no false completion after failure. Track top-five retrieval hits separately from forecast accuracy. Before changing the default predictor, review held-out results, coverage, latency and failures against the baseline. Document inconclusive comparisons.
