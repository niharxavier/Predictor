# Predictor agent handoff

## Direction

Predictor is moving toward an infrastructure-focused prediction platform:
context retrieval, reliable orchestration, evidence-backed forecasts and measured
evaluation. The current runtime still uses MiroFish social simulation. Treat that
as the implementation being improved, not the long-term product requirement.

## Start here

Read `README.md`, `ARCHITECTURE.md`, `WINTER_PLAN.md` and `TESTING.md` before
implementation. Inspect the local workspace, remote branches and existing PRs;
they may contain different work. Never discard untracked files to switch branches.
Use a separate worktree when needed.

`master` is protected. The winter work is on `codex/winter-break` in draft
[PR #1](https://github.com/niharxavier/Predictor/pull/1). Continue that branch only
when assigned that PR; start other work on `codex/<short-task>` from its intended
base. Keep commits focused, push normally, and verify checks for the latest SHA.
Do not merge, deploy, force-push, push directly to master or bypass protection.

## Validation

Use Python 3.11 and the hashed `integration-service/requirements.txt` in a fresh
virtual environment. Run `python -m pip check` and
`python scripts/run_tests.py all` from `integration-service`. Forecast and context
groups have separate jobs; full discovery also covers every new test module.

Use Node 22 and `npm ci` in `frontend`, then run `npm run typecheck`,
`npm run test:smoke` and `npm run build`. `TESTING.md` lists synthetic build
variables, Windows Edge configuration and deliberate regression probes.

All six mandatory CI jobs must pass on the actual PR. Inspect failed logs,
reproduce the failure and fix its cause. Never weaken assertions or skip tests to
obtain green checks. Report verified results and remaining coverage limitations.

## Data and service boundaries

Never read, print or commit `.env*`, credential files, OAuth tokens, API keys,
Supabase service-role keys or personal fixtures. Mandatory tests use synthetic
identities, disposable context directories and mocked services. The guarded
backend runner disables dotenv and rejects network connections. Tests do not
need live Supabase, OpenViking, MiroFish or paid model calls.

The forecast suite currently validates a reference date rule and scorer, not
real-world predictive accuracy. Full-stack integration, durable worker recovery
and held-out forecast evaluation remain tracked in `WINTER_PLAN.md` and
`TESTING.md`. Do not claim these are covered by the offline smoke suite.

## Protections

Preserve the active **Protect Master** ruleset: required PRs, zero required
approving reviews, conversation resolution, force-push/deletion blocks, existing
bypass policy and all three merge methods. Never require a newly named check
before it succeeds on GitHub. Coordinate job-name changes with the ruleset so
merges are not stranded waiting for a nonexistent check.
