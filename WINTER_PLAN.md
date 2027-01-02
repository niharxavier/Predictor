# Predictor | Winter build

December 14, 2026 through January 12, 2027

**Goal** — Compare options using a personal knowledge graph. Start with a synthetic
offer deadline and interview, then exercise travel, study and everyday decisions.
Use the existing per-user retrieval and source IDs. Store linked evidence in
relational tables behind a small interface. Reuse the job, checkpoint and retry
infrastructure where work needs recovery. Keep MiroFish confined to the existing
compatibility path while the new decision interface takes shape.

Check a box only after its test passes. Append dated results, limitations and the next step below. Carry unfinished work forward and cut optional scope before skipping verification.

## Week 1 | Find the right evidence

- [x] Dec 14 — Reproduce a missed offer at position 16 and build a lexical ranking baseline.
- [x] Dec 15 — Restrict sources to known folders and test invalid paths, links and two isolated users.
- [x] Dec 16 — Rank before truncating in the prediction path. Test the real collector with 16 files and both relevance settings.
- [x] Dec 17 — Enforce the total text budget and deduplicate across sources. Test a long document with evidence near its end.
- [x] Dec 18 — Preserve source IDs and distinguish missing evidence from a failed read. Test both storage adapters with fakes.
- [x] Dec 19 — Freeze 20 labeled questions with distractors. Compare top-five hits against filename order on identical inputs.
- [x] Dec 20 — Publish misses and retrieval timings. Target at least 18/20 hits and zero cross-user results. Add a repeatable test command.

## Week 2 | Make runs reliable

- [x] Dec 21 — Prevent failed, stopped and timed-out runs from generating success reports. Mock every terminal state.
- [x] Dec 22 — Validate and pass platform and round settings. Assert the exact outbound payload.
- [x] Dec 23 — Record stage timings and errors. Test that logs omit document bodies.
- [x] Dec 24 — Define job transitions and reject illegal transitions in unit tests.
- [x] Dec 25 — Persist checkpoints in a local test store and verify recovery on reopen.
- [x] Dec 26 — Add bounded retries and stable job IDs. Replay a duplicate submission.
- [x] Dec 27 — Interrupt a worker during a fake run. Require one final report after restart and publish the trace.

## Week 3 | Build the evidence graph

- [x] Dec 28 — Round-trip typed entities, events, facts and directed links with owner, source, excerpt, observation time, validity and claim state. Reject cross-user edges.
- [x] Dec 29 — Ingest changed and new documents by source ID and content hash. Replay identical input with zero extractions and no duplicate nodes or links.
- [x] Dec 30 — Preserve old and extended deadlines. Query what was valid at a date separately from what was known then. Test late discovery.
- [x] Dec 31 — Flag contradictory dates and uncertain or inferred claims. Require evidence of supersession before replacing a confirmed fact. Test a newer conflicting message.
- [x] Jan 1 — Invalidate facts and dependent links on confirmed deletion. Retain history and flag read failures. Test two owners sharing source IDs.
- [x] Jan 2 — Retrieve a small relevant subgraph with scoped traversal and source references. Change one of two independent inputs and invalidate only dependent answers.
- [ ] Jan 3 — Measure cold and warm ingestion and retrieval on identical fixtures. Compare subgraph relevance with lexical retrieval, check source freshness after an edit removes a claim and verify zero unchanged extractions.

## Week 4 | Compare decisions using saved evidence

- [ ] Jan 4 — Define a decision interface over the saved subgraph. Test deadline arithmetic and assert no MiroFish call or graph sync.
- [ ] Jan 5 — Compare accepting, waiting and requesting an extension before, at and after expiry. Exercise travel costs, study hours and scheduling constraints.
- [ ] Jan 6 — Separate observed evidence, assumptions, inferred links and uncertainty. Reject invented citations and qualify or abstain on unsupported forecasts.
- [ ] Jan 7 — Show options, linked excerpts, relationships and conflicts in the frontend. Test missing evidence and error states.
- [ ] Jan 8 — Edit a deadline or budget assumption. Recompute affected alternatives without overwriting evidence.
- [ ] Jan 9 — Run the general demo offline end to end across career, travel, study and everyday scheduling or budgeting. Include confirmed and unconfirmed extensions.
- [ ] Jan 10 — Compare retrieval alone and the decision engine on held-out cases. Publish actual retrieval hits, decision errors, abstentions, latency and limitations separately.

**Stretch backlog · [Manual graph sync, issue #8](https://github.com/niharxavier/Predictor/issues/8).**
Only consider UI/API work after Week 3 storage, change detection, conflict and
deletion handling and a working core decision path. Only an explicit **Sync**
click may start full reconciliation. No scheduled or pre-question resync.
Revalidate authorized facts and links, extract only new or changed items,
preserve history, flag conflicts and failed reads, and invalidate confirmed
deletions safely. Show progress, last success, changes and partial failures.
Test repeated clicks, isolation, failure recovery and ordinary questions against
saved data with synthetic inputs. This is outside the 30 required milestones.

## Final review

- [ ] Jan 11 — Fix the highest-impact regression and rerun all checks from a clean environment.
- [ ] Jan 12 — Publish demo instructions, architecture diagram, benchmark table, limitations and review notes.

## Build log

**Dec 15 — CI baseline** — A clean Python 3.11 installation passed `pip check`
and all 20 backend tests. FastAPI 0.121.3 and Starlette 0.50.0 are now pinned in
a hashed transitive lock. Six independent checks passed on GitHub for `d263fd4`:
[verified PR run](https://github.com/niharxavier/Predictor/actions/runs/49630299792).
The forecast group ran three tests and the context group ran eleven; both are
also included in full discovery. TypeScript, both browser chat flows and the
production build passed. Each job verifies that a deliberate regression is
rejected. Restored missing OpenViking submodule metadata after checkout exposed
the omission, and bundled Inter locally to remove build-time font downloads.
No live services or model calls were used. This establishes CI infrastructure;
the retrieval-ranking integration and later product milestones below remain open.

**Dec 14** — Five unit tests passed with Python 3.13. From `integration-service` run `python -m unittest discover -s tests -v`. The legacy selection rule missed the sixteenth email. Distinct keyword matching ranked it first. This single fixture verifies the baseline only. The API still uses the original collector. Next, isolate sources before expanding the search.

**Dec 15** — All 20 tests passed on Python 3.12.16 with synthetic data. The real local collector returned the correct message and zero foreign messages in four reads across two users with identical filenames. Tests also excluded linked user directories, sources, subfolders, files and hard links. Four invalid HTTP requests returned 422 with zero jobs inserted. Omitting filters selects all six known sources. An empty list selects none. These checks cover a static local tree. Concurrent filesystem changes and live storage remain untested. Next, rank before the 15-file cutoff and exercise both relevance settings.

**Dec 16** — The real prediction collector missed the offer before the fix.
With ranking on, email 16 of 16 placed first among 15 selected messages.
With ranking off, the first 15 filenames were preserved and the offer was
absent. A separate ranked read excluded a foreign match and a filtered source.
All 22 offline tests passed on Python 3.12.16, and the context suite detected
reversed scoring. Local tests used an uncommitted Supabase import stub because
the environment lacked deprecation and realtime. MiroFish was mocked.
Ranking scans full documents, but excerpts still show only the first 2,000
characters. Next, keep late evidence, deduplicate sources and enforce the
total text limit.

**Dec 17** — Both relevance modes returned exactly 50,000 characters on a
30-file fixture, down from 50,091 including headings and separators. Across
three sources, 17 copies of one message appeared once and the unique sixteenth
Drive file survived. Ranked mode retained the final deadline in a 13,042-character
letter within a 2,000-character excerpt. On 2,000 seeded synthetic cases
(seed 17), the excerpt matched exhaustive search for distinct query term count.
All 26 offline tests passed with a local Supabase import stub, and the context
mutation check passed. Deduplication ignores surrounding whitespace only.
The cap applies to output characters, not input reads or model tokens.
Next, preserve source IDs and distinguish failed reads from missing evidence
with fake storage adapters.

**Dec 18** — Temporary local storage and a fake OpenViking SDK produced the
same excerpt and source ID (`emails/inbox/a%20b.md`). Labels count toward the
50,000-character limit. Empty and nonmatching results kept the scenario fallback.
A denied SDK read failed the job before any ontology call. Four invalid SDK
paths triggered zero reads. Local permission, decoding and listing failures
also raised explicit errors. All 33 offline tests passed, including 24 context
tests, and the context mutation check passed. Local runs used a Supabase
import stub. Live SDK compatibility remains unverified. IDs identify the
selected storage path, so differently named copies can have different IDs.
Next, freeze 20 labeled questions and compare top-five hits with filename order.

**Dec 19** — Froze 20 distinct questions with one labeled message each in a
shared 32-message synthetic inbox. Twelve additional distractors include a
pending extension and an archived deadline. On identical inputs, filename
order placed the labeled source in the first five for 3/20 questions (15%).
Lexical ranking did so for 19/20 (95%). The refund paraphrase in question 12
missed. The real local collector matched all 40 ordered top-five lists.
Reversing input order produced identical results. All 35 offline tests passed
with a local Supabase import stub, including 26 context tests. Both context
and full-suite mutation checks passed. From `integration-service`, run
`python -m scripts.retrieval_benchmark`. This development set measures source
retrieval, not answer correctness. Next, publish miss analysis and timings
and measure cross-user leakage on the same cases.

**Dec 20 — Week 1 retrieval results** — From `integration-service` with backend
dependencies installed, run `python scripts/run_tests.py benchmark`. The
offline test prints missed question numbers and fails on foreign evidence,
selection mismatches or fewer than 18 ranked hits. Both modes used the
unchanged [32-message fixture](integration-service/tests/fixtures/inbox_v1.json).

| Local collector | Top-five hits | Missed questions | Median | p95 |
| --- | ---: | --- | ---: | ---: |
| Filename order | 3/20 | 1–9, 11–12, 14–19 | 0.711 ms | 1.001 ms |
| Lexical ranking | 19/20 | 12 | 1.336 ms | 1.735 ms |

Question 12 asks for “room reservation money back”. The cancellation policy
in `emails/014.md` says “full refund” and shares no scored terms with the
question. The housing newsletter matched “room reservation” and ranked first.
Filename order always returned IDs 000–004. No labels or ranking rules changed.

Two temporary users had identical filenames and distinct body markers.
After one warm-up pass, ten passes over 20 questions and both users yielded
400 timed calls per mode. All 8,000 timed excerpts matched the requested
owner and source, with zero foreign results. A negative control detected a
foreign sixth excerpt. Hits count unique questions, not repeated calls.
Timings cover local file discovery, reading, selection and formatting on
Python 3.12.16, excluding setup and validation. The p95 uses nearest rank.
These warm-cache measurements exclude the live SDK and model inference.

All 37 offline tests passed, including 28 context tests. Both regression
detection checks passed. Local testing used a Supabase import stub.
Next, prevent failed, stopped and timed-out simulations from reporting success.

**Dec 21 — Simulation outcomes** — The worker now requires a successful
status response with the requested simulation ID and a completed runner.
Polling starts immediately and ends after at most 120 attempts or 600 seconds.
In 11 mocked worker tests, both completed runs generated one report each,
including completion on poll 120. The other nine cases generated zero reports
and persisted failure. They covered failed and stopped runs, exhausted polls,
persistent transport errors, a stalled request, and four invalid status responses.
Cleanup ran once per case. All 48 offline tests passed on Python 3.12.16 using
a local Supabase import stub. The full-suite mutation check also passed.
The stalled request used an accelerated deadline. Live MiroFish was not run.
Next, validate platform and round settings and verify the outbound payload.

**Dec 22** — The worker previously sent Reddit and 10 rounds for every run,
including the chat UI's 50-round request. The real start client now sends the
validated platform and maps simulation_rounds to max_rounds. A mock HTTP
transport verified the exact POST path and JSON for defaults (Reddit, 10),
Reddit 50, Twitter 1 and parallel 7. Eleven invalid inputs returned HTTP 422
with zero job inserts or worker calls. Rounds must be positive JSON integers.
All 50 offline tests and the full-suite mutation check passed on Python 3.12.16
with a local Supabase import stub. No live runner was used. Next, record stage
timings and errors and verify document bodies stay out of logs.

**Dec 23** — The prediction worker records job ID, stage, outcome, elapsed
milliseconds and a safe error category. A synthetic success produced 12 ordered
records, each measuring 1.250 ms on a controlled clock. This checks timing
arithmetic only. Tests also covered cancellation, a failed task echoing source
text, cleanup failure and a failed error write. No synthetic body appeared in
captured application logs. Restoring task message logging in a disposable copy
failed exactly the upstream text test. All 55 offline tests and the standard
mutation check passed on Python 3.12.16 with a Supabase import stub. Live
services and third-party logging were outside this check. Next, define allowed
job transitions and reject invalid transitions.

**Dec 24** — New jobs start pending. A worker must claim pending → running
before starting MiroFish. Only running → complete and running → failed can
finish a job. Each update filters by job ID, owner and expected state in one
write. The adapter accepted 3 of 16 state pairs and rejected the other 13
before database access. Duplicate claims launched no clients. A late report
preserved the existing failure and cleanup still ran. Removing the state
filter in a disposable copy broke both worker tests. All 61 offline tests
and the standard mutation check passed on Python 3.12.16 using a Supabase
import stub and synthetic rows. These checks simulate stale writes without
live database concurrency. Recovery after an unconfirmed claim remains open.
Next, persist local checkpoints and verify recovery after reopening the store.

**Dec 25** — LocalCheckpoints saves the next step and project, graph, simulation
and report IDs in SQLite, scoped by owner and job. The offline store reuses
the job transition rules. Six new tests reopened the store across nine steps,
verified terminal states and user isolation, rejected invalid or stale writes
and recovered the previous checkpoint after an aborted update. In a separate
two-process check, the first process stopped after start. The second recovered
the same simulation ID at run and advanced the synthetic job to complete.
Removing the expected-step filter broke two tests in a disposable copy.

From integration-service run `python scripts/run_tests.py all`. All 67 tests
and the standard mutation check passed on Python 3.12.16 with a Supabase
import stub. This verifies local persistence only. The live worker still uses
Supabase. A crash between an external action and its checkpoint can still
cause a replay. Next, add stable job IDs, bounded retries and a duplicate
submission test.

**Dec 26** — The offline worker assigns one durable job ID per owner and
submission key. Replaying the same JSON after reopening SQLite returned the
original ID without rerunning any step. Changed input under that key was
rejected. Across 20 independent batches of eight simultaneous submissions,
each batch returned one ID and generated and fetched one synthetic report.

Each step reserves up to three attempts in SQLite. Only an explicit
RetryableStepError permits retries, with 250 ms and 500 ms delays verified
using a fake wait function. Reopening during backoff preserved the limit.
Allowing a fourth reservation in a disposable copy failed the exhaustion
test. All 76 offline tests and the standard mutation check passed on Python
3.12.16 with a Supabase import stub. This assumes a single active worker per
job. The production API is unchanged. Next, interrupt a fake run and publish
a restart trace showing one final report.

**Dec 27** — [Synthetic restart trace](integration-service/tests/fixtures/restart_trace.json).
From integration-service run `python scripts/restart_trace.py`. Each scenario
exited the first worker with code 73 before saving its next checkpoint. A
fresh process resumed at run, after report creation, or after publication.
All three jobs finished with one published report each. Replaying each
completed submission executed zero steps. Three repeat runs matched the trace
byte for byte. Removing the publication guard in a disposable copy failed the
post-publication case. All 77 offline tests and the standard mutation check
passed on Python 3.12.16 with a Supabase import stub.

The fake service stores effects separately from checkpoints and deduplicates
by job ID. The guarantee depends on that behavior and sequential workers.
Live MiroFish and Supabase recovery remain unverified. Next, round-trip fact
sources, observation times and validity intervals.


**Dec 28** — [EvidenceGraph](integration-service/app/services/evidence_graph.py)
stores owner-scoped nodes and directed relationships in local SQLite. Five
[graph tests](integration-service/tests/test_evidence_graph.py) passed with the
standard library alone. A five-record batch survived reopening. A foreign
endpoint rolled back the entire batch. Observation time is independent of
validity, which includes the start and excludes the end. Changing the end to
inclusive and disabling foreign keys each failed the corresponding test in
separate disposable copies. All 82 offline tests and the standard mutation
check passed locally on Python 3.12.16 with a Supabase import stub. The local
dependency check was not clean. The store preserves supplied states without
deciding which claim is true. No live integration or sync was exercised.
Next, measure extraction calls on changed and unchanged sources.

**Dec 29** — [EvidenceGraph.ingest](integration-service/app/services/evidence_graph.py)
compares UTF-8 text against the latest SHA-256 digest for each owner and source.
Two synthetic documents took two extractor calls. Reopening and replaying them
took zero and retained four nodes and two links. Editing one took one call.
Reverting the edit appended a third revision. The [tests](integration-service/tests/test_evidence_graph.py)
also cover separate owners, empty results, mismatched citations and rollback
on an unresolved link. All three new tests failed before implementation.
Skipping every previously seen source failed the changed-text assertion.
All eight graph tests passed with Python 3.12.16 and no third-party packages.
All 85 offline tests and the mutation check passed with a Supabase import stub.
The Dec 28 local dependency issues persist. Extraction runs under a SQLite
write lock and uses a supplied local function. No live extraction or full sync.
Next, distinguish when a deadline applied from when it became known.

**Dec 30** — [EvidenceGraph.snapshot](integration-service/app/services/evidence_graph.py)
accepts separate effective and observation times. For the same effective
instant, the [late extension test](integration-service/tests/test_evidence_graph.py)
returned Dec 25 one microsecond before discovery and Dec 29 at discovery.
Looking back before the change still returned Dec 25. Both claims and the
confirming link remained in the audit history. A newer date alone cannot
replace the old one. The caller supplies a confirmed supersedes link from
the replacement source. Automatic conflict detection remains open.

All 12 graph tests passed without third-party packages. Changing the observation
cutoff from inclusive to exclusive failed three tests in a disposable copy.
All 89 offline tests and the standard mutation check passed on Python 3.12.16
with the same local Supabase stub and dependency limitations as Dec 29.
No live path changed. Next, flag conflicting dates and distinguish inferred
and uncertain claims from confirmed replacements.

**Dec 31** — [Snapshot queries](integration-service/app/services/evidence_graph.py)
flag both Dec 25 and Dec 29 as conflicting when the second message arrives.
Confirmed replacement evidence leaves only Dec 29 in the current view.
Earlier views and the stored evidence remain unchanged. Comparison uses exact
values under confirmed `has_deadline` links to the same entity or event.
Extractors must normalize dates. Unlinked dates are not grouped by label.
Inferred and uncertain claims retain their states.

Three [regression tests](integration-service/tests/test_evidence_graph.py)
failed on the merged baseline, including replacement across unrelated offers
and replacement using unconfirmed associations. All 16 graph tests passed
without third-party packages. All 93 offline tests and the standard mutation
check passed with the local Supabase import stub on Python 3.12. No live calls.
Next, distinguish confirmed deletion from failed reads and invalidate dependent
links without losing history or affecting another owner.

**Jan 1** — [EvidenceGraph.confirm_deletion](integration-service/app/services/evidence_graph.py)
records confirmed deletion at an observation cutoff. One owner's seven visible
records fell to three. The offer, independently supported deadline and its link
remained. The other owner and the earlier snapshot retained all seven.
The audit history stayed intact. A removed contradiction no longer flags the
surviving deadline. Read failures remain visible via `failed_sources` until a
successful read or confirmed deletion. Unchanged retries skip extraction.
Restoring identical text after deletion required one fresh extraction, then
zero on replay. The caller supplies authoritative deletion times in order.

All five new [tests](integration-service/tests/test_evidence_graph.py) errored on
master before the methods existed. Removing the owner filter in a disposable
copy failed the isolation assertion. All 21 graph tests passed with standard
Python 3.12.16. All 98 offline tests and the standard mutation check passed
with a local Supabase import stub. No live reads or full sync. Next, retrieve
a scoped subgraph with citations and test which answers depend on a change.

**Jan 2** — [EvidenceGraph.subgraph](integration-service/app/services/evidence_graph.py)
follows outgoing node links for one or two hops. The caller picks a root,
optionally from lexical suggestions. The default 15-record budget counts nodes
and edges. In a synthetic two-offer case, lexical retrieval for “Example”
found the offer alone. Traversal also returned its Friday deadline with the
source ID and excerpt, excluding the unrelated Monday deadline. This single
example measures citation coverage only.

An unchanged replay kept both evidence sets current. A confirmed extension
invalidated one of two. Missing, truncated or unreadable evidence blocks reuse.
The check compares saved evidence, not the passage of time or a forecast.
It still scans the owner's snapshot. An omission in edited text alone does
not retire a claim. Test this freshness gap separately from deletion on Jan 3.

Three new [tests](integration-service/tests/test_evidence_graph.py) errored
before implementation. A one-hop mutation failed the traversal assertion.
All 25 graph tests, 108 offline tests and the standard mutation check passed
on Python 3.12.16 with hash-locked dependencies and no import stub.
No live service, sync or decision engine was exercised.
