# Nexus Persistent Context Memory

> Canonical context for continuing Nexus work. Read this file before planning,
> reviewing, upgrading, or testing the project. This file contains no secrets.

**Last verified:** 2026-09-16
**Project:** Nexus AI  
**Scope:** AI-native autonomous web/API penetration testing for authorized targets

## Product vision

Nexus is intended to become an AI-native web/API pentesting agent. The AI should
reason over observations, form hypotheses, choose useful tools, adapt when
results change or tools fail, pursue attack chains, and produce reproducible
evidence and reports. The goal is meaningful autonomous pentesting capability,
not merely a tool runner, smoke-test wrapper, or hardcoded checklist.

The target scope is web, REST/API, browser workflows, authentication and
sessions, access control, injection, SSRF/OOB, business logic, evidence, and
reporting. Mobile, AD, cloud compromise, malware, C2, phishing, and full
enterprise red-team operations are outside the current product scope.

## Canonical phase plan

These are the official phases. Do not rename them, reorder them, or turn their
sub-phases into top-level phases without an explicit decision from the owner.

### Phase 0 — Create and freeze the scorecard baseline

Freeze the baseline, evaluation rules, scorecard, upgrade ledger, and handoff
context before architecture changes. Phase 0 is complete. It is governance and
measurement work; it does not increase the capability rating.

### Phase 1 — Execution Foundation

Prove transport and scope handling, dynamic execution, tool failure semantics,
recovery, durable execution state, and the live acceptance path. This phase is
split into 1A–1F; it is not the AI-native architecture phase itself.

### Phase 2 — AI-native architecture

Prove that AI reasoning, hypothesis generation, tool selection, adaptation, and
retest decisions are part of the live loop rather than a deterministic planner
or a smoke-test wrapper.

### Phase 3 — Test recon

Evaluate recon breadth, surface discovery, technology and contract mapping,
identity/workflow intelligence, recon-to-hypothesis usefulness, coverage, and
failure recovery.

### Phase 4 — Test vulnerability analysis

Evaluate hypothesis quality, vulnerability test selection, detection depth,
candidate quality, validation precision/recall, false positives, and the
ability to use recon observations creatively and adaptively.

### Phase 5 — Test exploitation/impact

Evaluate authorized exploit execution, multi-step chains, authentication and
authorization differentials, business logic, OOB correlation, impact proof,
retest, and cleanup. Destructive actions require an explicitly authorized lab
scope and must remain auditable.

### Phase 6 — Test final report

Evaluate evidence-grounded findings, severity/context accuracy, reproduction
steps, limitations, deduplication, export formats, report consistency, and
senior-pentester review quality.

### Phase 7 — Compare with the frozen baseline

Compare each phase against the immutable Phase 0 baseline using actual test
artifacts. Code volume, job completion, tool count, candidate count, or a
successful smoke test is not enough to raise the score.

Current position: **Phase 2 — AI-native architecture, code gate verified;
dedicated live acceptance is still pending. Phase 1 Execution Foundation was
live-passed on 2026-09-15 on a narrow surface.**

## Evaluation decisions that are currently locked

- The primary autonomous capability test is **crAPI**, because it exercises API
  auth, ownership, access control, workflows, and multi-step behavior.
- **OWASP Benchmark** is the calibration test for structured precision/recall
  and vulnerability detection metrics; it is not a substitute for the broader
  autonomous pentest evaluation.
- Gold labels and expected outcomes stay hidden from the Nexus runtime and are
  used only by the evaluator.
- Shadow/strict terminology must not be used to redefine the phase structure.
  Runtime modes are implementation details, not top-level phases.
- A capability score changes only after the relevant phase exit criteria and
  live evidence pass. An implementation change alone does not raise the score.
- Partial, inconclusive, skipped, failed, and unproven results must remain
  visible. Do not convert them into success merely because the job reached
  `done`.
- Every meaningful upgrade must update `PROJECT_HANDOFF.md`,
  `NEXUS_UPGRADE_LEDGER.md`, and `NEXUS_SCORECARD.yaml` after testing.
- Every run/testing session, upgrade, bug, discovered gap, fix, decision, and
  verification must also receive an append-only entry in
  `NEXUS_EVENT_LOG.md`. Include the phase/sub-phase, environment, command or
  endpoint, result, evidence, rating impact, and remaining work.

## Persistent context — Phase 1 live acceptance rerun — 2026-09-13

The correctly scoped Phase 1 Execution Foundation rerun was performed against
the authorized local OWASP Benchmark bridge at
`https://host.docker.internal:8444/benchmark/` with the local Qwen endpoint
reachable and AI-only dispatch enabled. The target was not treated as a full
pentest target in this run.

Verification before the live run: the backend container passed **411 full
regression tests with 9 existing warnings**; `/health/live` and
`/health/ready` returned 200; the local provider health/models/completion
preflight returned 200; and the provider produced a valid executable-action
contract.

Three live checks were made. A forced read-only `httpx_probe` run succeeded.
An unconstrained AI run correctly persisted one reasoning cycle but selected
the optional `Active Recon Target` capability, which was typed-skipped because
`raw_network_disabled` was configured. A constrained AI-selected run then
completed successfully: one durable model call, one reasoning cycle, one model
action trace, one accepted `httpx_probe` dispatch, and one successful tool run.
The successful run IDs were session
`bdd862a6-745c-4570-868a-a501df6dee15`, job
`1432df1c-f120-4e29-9f18-309497a55bd7`, and tool run
`run_560690e0030c483496c7d1f3e3427eba`.

Decision: the AI-to-dispatch foundation path is live-proven for the exercised
read-only case, but the full Phase 1 gate remains **partial/not passed**. The
unconstrained capability selection behavior still needs a policy-aware
selection test, and recovery/cancellation/evidence gate coverage was not
re-run as part of this short foundation acceptance. No rating increase is
allowed. No vulnerability finding was inferred from the zero-finding result.

## Current known status

- Phase 0: **complete**.
- Phase 1 / Execution Foundation: **implemented in part, live acceptance not
  fully passed**.
- Local authorized targets can be admitted with an explicit scope rule carrying
  `allow_private: true`; this is not permission to bypass scope checks.
- The old fixed action ceiling was replaced by dynamic/config-driven execution.
- The remaining foundation proof must demonstrate that real tool failures are
  durably represented as `failed` or `partial`, with actionable diagnostics,
  rather than disappearing, becoming an unexplained skip, or producing a false
  success.
- Previous crAPI runs with zero candidates/validated findings did **not** prove
  that crAPI was clean; execution-integrity and tool-contract failures prevented
  a valid capability conclusion.
- No rating increase is justified until the relevant live gate proves it.

## Live acceptance checkpoint — 2026-09-02

Phase 1 → Execution Foundation live acceptance was rerun against the local
OWASP Benchmark bridge with `dolphin3-cyber` online, `full` preset, autopilot,
and an explicit session scope rule carrying `allow_private: true`.

The first launch path (`POST /pentest` without a setup session) failed with
`Session scope context not found`; this was a correct fail-closed scope result.
The official session-setup path then passed the private-lab transport gate and
completed its workflow, but the acceptance gate failed closed because
`browser_find_open_redirect` produced a retryable `tool_timeout`.

Durable evidence from the valid run:

- 16 tool runs: 15 succeeded and 1 failed; no private-IP rejection.
- 5 reasoning cycles: 1 succeeded and 4 provider/protocol failures.
- 5 model calls: 1 succeeded and 4 failed (`JSONDecodeError` once,
  `_GatewayProtocolError` three times).
- 3 reasoning actions and 3 model traces; 2 valid traces, 1 invalid trace;
  one AI-expected action still lacked a dispatch outcome.
- 14 candidates: 1 validated and 13 inconclusive. The validated candidate had
  a durable validated V2 row with linked evidence, but the job-level gate did
  not pass.
- No ready report or export was produced because execution-integrity failed
  before final reporting.

Decision: **Execution Foundation live acceptance failed; rating unchanged.**
The next required fixes are reliable browser timeout recovery/closure,
provider response reliability under the real Dolphin model, and elimination of
AI-expected actions without dispatch outcomes. Do not relabel this target as
clean or treat the single validated candidate as a Phase 1 pass.

## Resume protocol

When work resumes:

1. Read this file first.
2. Read the latest matching entries in `PROJECT_HANDOFF.md`,
   `NEXUS_UPGRADE_LEDGER.md`, `NEXUS_SCORECARD.yaml`, and
   `NEXUS_EVENT_LOG.md`.
3. Identify the exact current phase and sub-phase before proposing work.
4. Do not silently import historical “Phase 1/2/3” labels that conflict with
   this canonical plan.
5. Report what is proven, unproven, blocked, and changed separately.

## Live acceptance after 1C–1F hardening — 2026-09-02

Implemented and verified in the Docker runtime:

- `tools/playwright_tools.py`: open-redirect probing has a cooperative inner
  budget, asynchronous rate-limit wait, and structured `partial` output on
  navigation/budget timeout.
- `api.py`: a retryable failure is reconciled only by a later successful run
  for the same tool and target; recovery is exposed in the summary.
- `core/autonomous_web_pentest.py`: missing AI dispatch callbacks become an
  explicit failed `dispatch_outcome_missing` record instead of disappearing.

Regression passed **113 tests**. API/worker were rebuilt/recreated;
`/health/ready` and the local Benchmark bridge returned HTTP 200.

Fresh full/autopilot live run: session
`757b4e8b-3914-4b36-b079-60d83c731ebd`, job
`10394abf-8111-41da-9f2c-3a66f2c28f93`, terminal `done` after 925.36 seconds.
The session contained 64 non-narrative structured runs: 47 succeeded, 1
partial (`browser_find_open_redirect`), 0 failed, and 16 skipped; no
`private_ip_rejected`. Six candidates were persisted, five V2-validated with
linked evidence, and Markdown/PDF/DOCX exports all returned HTTP 200.

The AI provider was not actually reachable: the configured Dolphin ngrok URL
returned HTML HTTP 404 for `/health`, `/v1/models`, and
`/v1/chat/completions`. Two reasoning cycles/model calls failed with
`NotFoundError`; zero AI actions/traces were produced and deterministic
fallback ran the scan. Therefore 1C/1E hardening is proven, but 1F and the
overall Execution Foundation remain failed; rating unchanged. Reconnect the
provider, pass health/models/completion preflight, and rerun the same gate.

## Latest live acceptance — 2026-09-02

The fresh run used the corrected live-provider preflight and then full/autopilot
against the authorized local OWASP Benchmark bridge. Provider `/health`,
`/v1/models`, and `/v1/chat/completions` all returned HTTP 200; API readiness,
worker health, and target availability also passed.

The authoritative run was session
`f05255e6-d7a3-45de-8e6f-6faddb28d2f2`, job
`c1a01b11-09b4-4581-8eeb-d2ba3a1c8b6f`. It failed closed on a durable
retryable timeout from `browser_find_open_redirect`. The run recorded 69
tool-runs (46 succeeded, 4 partial, 1 failed, 18 skipped), no private-IP
rejection, 5 reasoning cycles, 5 model calls (all `_GatewayProtocolError`),
and zero successful AI hypotheses/actions/model traces. It persisted 12
candidates: 5 validated and 7 inconclusive. A workflow report was durable
with 5 finding IDs, 10 grounded claims, and zero redaction leaks, but job-level
exports returned 409 because the job status was `error`.

Decision: **Execution Foundation 1F failed; rating unchanged.** A passing
simple provider smoke call is not enough: full Nexus reasoning output still
violates the gateway JSON contract. The next blockers are full-prompt provider
protocol compatibility and browser timeout recovery. Do not call the target
clean or call this an AI-native acceptance pass.

## Latest corrected-provider live acceptance — 2026-09-02

The canonical 1F gate was rerun against the authorized local OWASP Benchmark
bridge after the operator updated the Dolphin3-Cyber provider URL and recreated
the API/worker containers. API readiness, worker health, target HTTP 200, and
provider preflight/post-run completion HTTP 200 were verified.

Session 247d5603-95b2-46bf-b4cf-c560372cc55c and job
13d7e512-7282-4820-936a-2c4b232c7b0a completed durably in 1625.30 seconds.
The run recorded 70 endpoint rows (68 structured tool runs plus phase
markers): 47 succeeded, 5 partial, 0 failed, and 18 skipped. There were no
private-IP rejections, missing AI dispatch outcomes, or validation persistence
errors.

Six reasoning cycles and six model calls succeeded durably. The execution
trace contains 13 actions and 4 blocked actions; three model-action traces
were persisted. Twelve candidates were created: five validated with linked
evidence and seven inconclusive. The structured report was ready with five
finding IDs, ten grounded claims, quality score 1.0, and zero redaction leaks.
Job Markdown report/export returned HTTP 200. Three repeated report reads left
ten durable claim rows, so report idempotency passed this run. Full regression
after the run was 363 passed with nine warnings.

Decision: **partial live acceptance; 1F not passed; rating unchanged.** 1A,
1B, 1D, 1E, and report durability are evidenced. 1C is mostly evidenced by
typed partial/skip outcomes, but five browser partials had no successful
same-target retry, and one mixed-content skip had an empty error list. The
legacy/CrewAI assessor also logged two ngrok gateway errors, although the
structured report completed. Hidden-label recall/precision and later-phase
auth, business logic, retest, and impact proof remain unmeasured. Do not
interpret the validated header/server-disclosure records as Benchmark recall
or as proof that the target is clean.

## Latest implementation checkpoint — 2026-09-02

The planned Execution Foundation 1C–1F hardening is implemented and verified
without the AI provider running. The source now has typed tool failure/partial/
skip semantics, adaptive browser redirect handling, durable read-only retry
recovery links, canonical ReasoningGateway assessment, a fail-closed 1F
evaluator, and `auto` preservation of valid model hypotheses/actions within
explicit resource envelopes.

Verification is reproducible in Docker: **60 focused tests passed**, **377 full
regression tests passed with 10 warnings**, API/worker images built, and the
recreated API returned `/health/live` 200 and `/health/ready` 200 with
autonomous mode and all schema checks healthy.

This does not pass 1F by itself. Live provider preflight, full authorized target
execution, durable AI participation, retry recovery, report/export, and the
machine acceptance gate are still required before rating changes. When work
resumes, start the local Dolphin3-Cyber provider and run the planned live 1F
acceptance; do not count this implementation checkpoint as a live capability
score.

## Latest live acceptance result — 2026-09-02

The local Dolphin3-Cyber provider was active through Google Colab/ngrok and the
corrected authorized run was executed against OWASP Benchmark. Session:
`234e2969-265b-4f02-a238-7bd1084e39b8`; job:
`c356fb34-722b-4bae-b6df-5dcb88fd7644`. The corrected scope used
`allow_private: true`, so it had zero private-IP rejections.

Live facts: 66 authoritative tool rows (47 succeeded, 1 partial, 2 failed,
18 skipped), 3 reasoning cycles, 3 model calls, 2 model action traces, and 11
trace actions. There were 9 candidates: 5 validated and 4 inconclusive; all 5
validated records had durable evidence IDs. Validation-trace persistence errors
were zero. The report endpoint returned HTTP 200 with quality `ready`, score
`1.0`, 9 grounded claims, and zero redaction leaks; export returned HTTP 409
because the job ended in error.

The machine 1F evaluator returned **FAIL**, not pass. Blockers: two
`legacy_tool_failed` parameter-discovery proxy failures; one retryable browser
open-redirect partial timeout; three coverage-required skipped tools; one
failed reasoning cycle/model call; and no durable `recovered_from_run_id` from
a recovery fixture. The validated records are observed header/server
disclosure results and do not measure hidden-label recall/precision or prove
the Benchmark target clean. Rating remains unchanged.

## Full code review and Execution Foundation hardening — 2026-09-03

The repository was reviewed as a system, from API/worker entrypoints through
configuration, scope and safety, transport facades, tool registry, recon and
autonomous loop, browser/human recon, reasoning gateway, durable repositories,
validation/evidence, report export, frontend, migrations, and tests. The
inventory at review time contained **247 code files** (**240 Python** and **7
TypeScript/JavaScript-family files**) and **58 test files**. ECC subagent audits
from Carson, Kant, and Volta were used as independent checks of the execution,
transport, browser, AI, and persistence paths.

The important architectural conclusion is that Nexus now has one canonical
AI-first runtime for `full` and `recon-only` presets:

```text
durable session/config snapshot
  -> ReasoningGateway (model proposals + typed telemetry)
  -> admission/scope/approval checks
  -> StructuredToolRunner + guarded transport
  -> typed result/error/skip + durable evidence
  -> recovery/replan feedback
  -> deterministic validation/report
```

The legacy CrewAI path remains only as an explicit compatibility path for a
noncanonical preset or when autonomous execution is disabled. It is no longer
constructed on the canonical `full`/`recon-only` path.

Implemented from the review:

- Guarded HTTP transport disables ambient proxy inheritance and accepts only
  the exact configured operator proxy. Session-level `proxies=None` no longer
  becomes a legacy proxy failure.
- Parameter discovery preserves typed `failed`/`partial` diagnostics instead
  of returning a misleading legacy JSON error observation.
- Recon uses the same typed read-only retry contract as the autonomous loop;
  R2-disabled and circuit-breaker skips are explicit capability/operational
  skips rather than false required-coverage debt.
- Browser open-redirect scheduling derives its deadline from actual case
  workload and reports cooperative timeout/partial evidence with case metrics.
- The reasoning gateway retries a transient provider timeout/connection error
  once by default, with configurable backoff. Invalid JSON/schema output is
  not retried. Retry attempts and fallback-provider attempts are distinguishable
  in telemetry.
- Nested configuration is merged recursively and a deep per-job config
  snapshot is passed into execution, preventing one override from dropping
  sibling defaults.
- The 1F evaluator validates real recovery links, cycle/call lineage, model
  action trace ownership, dispatch outcomes, typed skips, report quality, and
  legacy-provider errors fail-closed.

Verification after the final patch:

- Syntax compilation for `api.py`, `worker.py`, all `core/*.py`, and all
  `tools/*.py`: passed.
- Latest focused Execution Foundation suite: **75 passed**.
- Full repository regression: **387 passed, 9 warnings** in 167.83 seconds.
- `git diff --check`: clean.
- YAML parse check for runtime config and scorecard: passed.
- Static transport check found no raw `requests`/`httpx` import in tool/engine
  source outside the designated boundary modules.

This is an implementation/regression result, not a live 1F pass. The rating is
unchanged until a fresh provider-backed OWASP Benchmark run proves the durable
gate, including recovery. Remaining architectural limitations outside this
sub-phase include the worker's historical API import/process-local compatibility
state and all Phase 2–5 hidden-label, authenticated, business-logic, impact,
and report-quality capability measurements.

## Execution Foundation gap closure and local verification — 2026-09-03

The operator explicitly paused live testing because the local AI provider was
offline. This checkpoint therefore performed code hardening and local-only
verification; no provider inference, target request, or live pentest workflow
was executed.

The follow-up fixes addressed the concrete 1C–1F runtime gaps found by the
full code review and ECC audits:

- worker recovery and heartbeat telemetry now use bounded retries and do not
  terminate the worker when a transient Supabase/RPC telemetry call fails;
- legacy cancellation and raw command failures are normalized into typed
  `cancelled`/`failed` results with retryable diagnostics instead of false
  successful observations;
- `partial` actions now make the mission outcome non-successful;
- candidate promotion requires canonical V2 validation and pending V2 batches
  are session-scoped, preventing cross-run leakage;
- acceptance validation requires an explicit durable same-session evidence
  verification map for validated candidates;
- `/health/ready` is synchronous because the Supabase client is synchronous,
  preventing readiness checks from blocking the Uvicorn event loop;
- browser local-lab access is authorized only for the exact configured origin,
  and browser request/response/byte accounting is installed without blocking
  the Playwright event loop;
- local-lab coverage defaults include the authorized read-only discovery tools
  that were previously reported as required skips.

Verification performed after rebuilding both Docker images:

- focused Execution Foundation and related regression: **83 passed**;
- full repository regression: **398 passed, 9 warnings**;
- Python syntax compilation, runtime/scorecard YAML parsing, and
  `git diff --check`: passed;
- API import boundary: 64.31 seconds in the isolated container, with
  `crewai`, `langchain`, and `core.model_registry` not loaded eagerly;
- recreated runtime: API `/health/live` HTTP 200, `/health/ready` HTTP 200;
  API and worker both healthy; readiness checks reported config, Supabase,
  durable schema, and Phase 1 acceptance schema as `ok`.

Decision: **1C–1E implementation and regression are verified; 1F live
acceptance remains unproven.** The rating is unchanged. A fresh provider-backed
authorized run is still required to prove durable AI participation, real retry
recovery, complete tool outcomes, report/export completion, and the machine 1F
gate. Phase 2–5 capability measurements remain outside this checkpoint.

## Persistent context — AI-only 1F run — 2026-09-04

The deployed runtime was rebuilt with deterministic fallback disabled. The
authorized OWASP Benchmark live run used `local-dolphin3-cyber` and reached
the provider successfully: one durable model call succeeded in about 30.3s.
The model did not select an executable recon action. It returned
`action_type=hypothesize` with no canonical tool name and placed a scanner name
only in metadata. Consequently the AI-only run correctly used no deterministic
fallback (`deterministic_fallback_cycles=0`) and failed closed before any
authoritative tool execution. This is a model/action-semantics failure, not a
Colab disconnect, Q5 loading failure, Docker health failure, or transport
failure.

Important follow-up: `run_phase1` currently continues into analysis after a
recon exception, which produced a phase narrative with no tool run before the
integrity gate rejected the job. Fix this sequencing bug, strengthen the
phase-aware reasoning contract, and validate/reject invented evidence IDs.
Do not count this run as a 1F pass or as vulnerability coverage evidence.

## Persistent context — Execution Foundation contract hardening — 2026-09-04

The operator paused live testing until the local AI model is manually started.
The code-only checkpoint closed the known 1C–1F implementation gaps without
using a deterministic fallback and without contacting a target.

The important architectural rule is now explicit: the first AI decision of a
canonical phase is also its provider preflight. For recon, a non-stop response
must contain an exact registered recon tool (`observe` or `run_read_only`) and
an exact hypothesis ID that exists in the same response. A tool name placed
only in metadata is invalid. Evidence references must already exist in the
bounded context. Invalid semantic output gets one AI-only correction attempt;
otherwise the phase fails closed.

Recon AI telemetry is persisted durably with model attempts, action traces, and
the authoritative tool dispatch outcome. A recon exception now stops Phase 1
before analysis, preventing a false later-phase narrative.

Verification is **400 passed, 9 warnings** for the full repository suite,
plus compile, YAML, Compose config, and diff checks. This proves implementation
and regression only. Live 1F and all vulnerability coverage/rating claims
remain pending until the operator starts the local provider.

## Persistent context — Live 1F acceptance — 2026-09-08

The operator restarted the configured deployment and a fresh authorized local
OWASP Benchmark run was executed with AI-first reasoning and
`deterministic_fallback=false`. Provider `/health` and `/models` returned 200,
and API/worker readiness was healthy.

This run materially proved AI participation: a durable recon model call using
`dolphin3-cyber` succeeded; the model emitted a canonical registered
`run_read_only` action for `waf_behavior_profile` linked to hypothesis `h1`;
the authoritative dispatch succeeded; and no deterministic fallback cycle was
recorded. A later model cycle also persisted and stopped by model decision.

The run did **not** pass 1F. The canonical assessment cycle failed with
`ReasoningPersistenceError`. The cycle row exists, but child hypothesis,
action, decision, model-call, and model-trace rows were not persisted. The job
ended with `Execution integrity failure`, so report/export acceptance was not
reached. There were 0 candidates and 0 validated findings; treat them as
inconclusive, not as a clean-target result.

Afterward, a direct real completion request timed out at 120 seconds with zero
response bytes while `/health` stayed 200. Therefore the provider URL and HTTP
health are not the primary blocker, but inference readiness is not reliable;
restart the Colab runtime/provider and require a real completion probe before
the next job. Then isolate the exact assessment child-persistence failure.

Score remains unchanged. Do not call Execution Foundation 1F passed until a
fresh run completes canonical assessment persistence, tool outcomes, evidence,
and report/export without integrity errors.

## Persistent context — Code-side 1F blocker fix — 2026-09-08

Before the next live run, the backend was fixed without contacting the provider
or target. Assessment persistence errors now expose a stable error code and a
bounded diagnostic containing the failing table, cause type, and cause message.
The terminal workflow stores that diagnostic in the durable job state. This
removes the previous blind spot where every assessment failure appeared only as
`ReasoningPersistenceError`.

The production reasoning factory also passes the configured gateway timeout to
the underlying ChatOpenAI client. The gateway watchdog and provider HTTP call
are now bounded consistently, reducing the chance that a timed-out request
continues behind the local provider's inference lock.

Verification: focused **36 passed**; full **402 passed, 9 warnings**; compile,
YAML, Compose config, and diff checks passed. No live provider/target was run,
and no Docker image/container was rebuilt or recreated.

Live 1F and the rating remain unchanged until the operator rebuilds/recreates,
restarts the same Dolphin3-Cyber provider, and completes the authorized live
acceptance.

## Persistent context — Current live 1F result — 2026-09-08

The current recreated API/worker was tested against the authorized local OWASP
Benchmark with `ai_first` and `deterministic_fallback=false`. Readiness, model
listing, and a direct provider completion preflight passed. The actual job did
not pass: recon failed closed before any authoritative tool run.

Durable reasoning shows two `_GatewayProtocolError` attempts. A realistic
provider reproduction returned empty `hypotheses` and `actions` while
`stop.triggered=false`. That is not a transport failure and not a valid stop;
Phase 1F requires an exact registered read-only action linked to a hypothesis
in this state. The backend correctly refused to invent a deterministic plan.

Current live result: 1 failed reasoning cycle, 2 failed model calls, 0 tool
runs, 0 candidates, 0 validated findings, and export `409 report_not_ready`.
The zero findings are inconclusive. Phase 1F is still failed and rating is
unchanged. The next fix must target the provider's recon-prompt behavior
(prompt/template/model adherence), followed by the same live acceptance run.

## Persistent context — Provider contract hardening — 2026-09-08

Backend code now makes executable-phase requirements explicit in the provider
schema and prompts: non-empty hypothesis/action arrays, exact tool linkage,
and an AI-only semantic retry containing a concrete valid action template.
Local reasoning temperature is now `0.0`. Focused tests passed **26/26** and
full regression passed **403 tests with 9 warnings**.

This does not yet complete the fix because the model server is an external
Kaggle/Colab notebook. That notebook must inspect the incoming
`require_executable_action` flag and apply an executable JSON grammar/schema
with `minItems: 1` plus required `tool_name` and `hypothesis_id`. Until that
provider-side deployment is done and the executable contract smoke test passes,
Phase 1F remains failed/unproven and rating remains unchanged.

## Persistent context — Qwen live 1F result — 2026-09-08

The corrected Qwen3.8 HauhauCS provider passed health, model listing, and the
executable contract smoke test. A fresh authorized OWASP Benchmark run was
executed with `ai_first` and `deterministic_fallback=false`.

This run proves the previous recon contract blocker is fixed in live use: the
real recon model call succeeded, emitted two linked actions (`httpx_probe` and
`browser_screenshot`), and both authoritative tool runs succeeded with durable
dispatch outcomes.

Phase 1F still failed later. The canonical `ai_reason` cycle made two provider
attempts and both timed out at the 180-second reasoning watchdog. The advisory
assessment stopped without capabilities because the analysis cycle had failed.
Durable result: 3 reasoning cycles, 4 model calls, 2 timeout failures, 2
authoritative tool runs, 0 candidates, 0 validated findings, and a blocked
report with quality score `0.3333`.

The zero findings are inconclusive; analysis did not complete. Provider
reachability and executable recon adherence are now proven. The remaining 1F
blocker is Qwen inference latency/reliability on the larger analysis prompt.
Rating remains unchanged.

## Persistent context — zero-candidate diagnosis from current live run — 2026-09-13

The current Qwen live run completed with zero candidates because the execution
path did not close the Benchmark surface into testcase-specific actions. A raw
read-only index check returned HTTP 200 with 11 category anchors; the first
browser observation also found 11 links, and category pages produced 59–100
testcase links. The planner kept a generic `h1` and repeatedly dispatched
root-level SQLi/LFI/RFI checks instead of selecting the discovered testcase
URLs and their parameters.

SQLi returned `SAFE`; LFI had no findings; RFI `200` canary warnings lacked
remote-content/OOB proof and were correctly not promoted. XSS/CSRF and command
injection proposals were blocked by approval/precondition handling, with the
final command-injection rejection recorded as `capability requires explicit
approval`. The same root URL later produced zero links in browser observations,
so recon reproducibility/actionability is also suspect. Provider participation,
durable traces, and candidate projection were healthy; this is a
Benchmark-traversal and recon-to-hypothesis/action-closure gap, compounded by
repetitive low-information model choices. Zero candidates do not imply a clean
target; rating remains unchanged.

## Persistent context — Lifecycle hardening after Qwen timeout — 2026-09-08

The backend now separates the campaign wall-clock from each model-invocation
lease and each tool timeout. Reasoning leases are phase-aware and adaptive;
the configured defaults are recon 420s, vulnerability analysis 900s, and
assessment 600s, with a bounded prompt-size allowance and a 1800s ceiling.
The autonomous mission may use the durable execution budget instead of an
arbitrary 900s inner cap.

The gateway now records request ID, phase, transport mode, progress events,
first/last progress, timeout kind, and whether provider termination was
confirmed. It can consume provider streaming progress and falls back to the
current synchronous notebook endpoint only when streaming is explicitly
rejected. A watchdog timeout with unconfirmed termination is not blindly
retried; the provider slot remains isolated/cooldown-protected so a second
inference cannot queue behind the first. SDK-level retries are disabled.

Oversized prompts are compacted while retaining recent evidence-bearing rows
and a digest/count manifest. They are no longer reduced to a digest-only
context that leaves the AI without observations. Assessment and execution
integrity paths persist the same lifecycle diagnostics and fail closed on
JSON-encoded partial/failed phase results.

Verification is **86 focused tests passed** and **409 full regression tests
passed with 9 warnings**; compile, YAML, Compose, and diff checks passed. No
provider or target was contacted in this checkpoint. Phase 1F remains
unproven and the score remains unchanged until the operator recreates the
backend/worker, restarts the provider, and repeats live acceptance.

## Persistent context — Current Phase 1F live run — 2026-09-08

The current Kaggle Qwen provider was deployed, the API/worker were recreated,
and a fresh authorized local OWASP Benchmark run was executed with
`ai_first` and `deterministic_fallback=false`.

Session `46600f4f-eb66-4747-898b-05a428eff217`, job
`0208c85b-3f6f-4f55-8956-db3a19c14ead`. Readiness, target reachability,
provider health/model listing, and executable JSON smoke all passed.

This run proves the previous recon contract problem is fixed: the real AI
recon call succeeded, emitted two linked actions, and `httpx_probe` produced an
authoritative successful tool run. Recon and analysis phase persistence also
completed. Durable totals were 3 reasoning cycles, 4 model calls, 2
authoritative tool runs, and 2 model action traces.

Phase 1F still failed. The canonical `ai_reason` cycle made two calls that
each hit the effective 180-second watchdog with zero output bytes, then failed
closed as `all_ai_providers_failed`. The advisory assessment stopped with
`no_available_capabilities` because the analysis cycle had not completed.
There were 0 candidates and 0 validated findings; this is inconclusive, not a
clean-target result. The structured report was `blocked` / `review_required`
with quality score `0.3333`, while Markdown export itself returned HTTP 200.

Current decision: **Phase 1 Execution Foundation 1F remains failed and rating
is unchanged.** Provider reachability, executable recon adherence, and initial
dispatch are live-proven. Remaining work is to verify why the effective
analysis lease is still 180 seconds despite the phase-aware timeout changes,
then test large analysis prompts with a provider that returns progress or
completes within the effective lease. Do not interpret zero findings as
vulnerability absence.

## Persistent context — Phase 1F continuation after routing and transport fixes — 2026-09-08

This entry supersedes the older live note that described an effective 180-second
lease. After the API/worker images were rebuilt from the current source, the
effective local-provider configuration was verified as adaptive with a 420-second
recon lease, a 900-second vulnerability-analysis lease, a 600-second assessment
lease, and synchronous local transport by default.

Code-side changes verified in this continuation:

- exact successful tool/input duplicates now stop as `no_information_gain`;
- an explicit local model ID such as `qwen3.8-hauhaucs` stays on the configured
  local endpoint instead of silently falling through to OpenRouter;
- configured local notebook providers use sync transport by default, with SSE
  opt-in only through `NEXUS_LOCAL_LLM_STREAMING=true`;
- the Kaggle provider source now has configurable AI semantic attempts and
  completion budget, keeps thinking disabled across compatible structured-output
  variants, and reports safe provider-contract diagnostics.

Verification after the Nexus changes: **411 full regression tests passed with 9
warnings**; focused reasoning/model/autonomous suites passed; Python compile,
YAML parse, and `git diff --check` passed. No deterministic planner or finding
fabrication was added.

Live diagnosis was separated into three runs:

1. Session `dd5410f7-d3a8-4870-8a70-52cbcfa857cd`, job
   `52172b50-b291-4387-9be5-2d20bed69f35`: Qwen was incorrectly routed to
   OpenRouter and failed with `BadRequestError`; no tool run occurred.
2. Session `33bd5e2a-403d-4420-bca3-7ae9bbc73ea0`, job
   `91c4b25d-b5fe-417b-812e-618ac3e2a5b3`: local routing was corrected, but
   forced streaming ended as `RemoteProtocolError` with zero progress; no tool
   run occurred.
3. Session `ab3f669e-6f44-45d5-9cf4-45c2a9d727b9`, job
   `dbbc189b-7bde-4bd2-b019-920fdd64e0fb`: local synchronous routing was used;
   the provider returned `InternalServerError` after about 307.6 seconds with
   zero output bytes; no tool run occurred.

The current blocker is therefore provider/model-side Qwen inference reliability
for the larger analysis prompt, not Nexus model routing or the gateway's old
streaming assumption. Phase 1F remains failed and the rating remains unchanged.
The next live attempt requires a fresh Kaggle runtime/provider deployment from
the updated script, followed by a provider smoke test and the same authorized
acceptance run. Zero findings remain inconclusive.

## Persistent context — Provider compatibility cache — 2026-09-09

The Kaggle provider emitted `Model invocation variant 1/6 was incompatible:
TypeError`, then passed the executable JSON smoke test. This means the first
`grammar + chat_template_kwargs` call shape is unsupported by the installed
llama.cpp build; it is recoverable, but it can affect latency and whether
thinking suppression is applied.

The provider source was hardened to learn that incompatibility once, skip the
unsupported variant on later requests, and consistently prefer the compatible
grammar/JSON path. `/health` now exposes
`chat_template_kwargs_supported` for verification. Python compilation, YAML,
and diff checks passed. The provider must be redeployed before this fix can be
credited to live Phase 1F. Rating remains unchanged.

## Persistent context — Post-filter live attempt blocked by provider endpoint — 2026-09-13

After the policy-aware capability filtering patch and container rebuild, the
focused tests passed and the full container regression remained at **411 passed
with 9 existing warnings**. The first live acceptance attempt after rebuild
did not reach model action selection: the backend's configured local provider
host `6598-35-221-56-51.ngrok-free.app` returned HTTP 404 for provider health,
`/v1/models`, and chat completion.

The durable cycle recorded `NotFoundError`, zero model output bytes, zero
selected actions, and zero tool runs. This is an unavailable/stale provider
endpoint, not evidence that the capability filter failed and not evidence that
the target is clean. The next live attempt requires the operator to deploy the
provider, update `NEXUS_LOCAL_LLM_BASE_URL`, recreate API/worker, and pass the
provider preflight before rerunning the AI-selection acceptance. Rating remains
unchanged.

## Persistent context — Provider updated; policy-aware AI dispatch proven — 2026-09-13

After the provider URL was updated and API/worker containers recreated, the
fresh bounded acceptance reached the local Qwen provider successfully. Session
`739ad5b0-ec51-4dd6-9aa8-43117b8521d0` / job
`2dd940e7-197b-4f73-bdc0-b3f27717e3a2` persisted one AI reasoning cycle, one
successful model call, one valid action trace, and one accepted `httpx_probe`
tool run (`run_2533886dc0934364b99c8023dddbca98`) returning target HTTP 200.
The model selected only the policy-eligible capability after the filtering
patch; no raw-network or private-IP rejection occurred. This proves the
changed AI-to-dispatch path, but not the complete 1A–1F gate. Recovery,
cancellation, dynamic multi-action proof, evidence/validation, and report
readiness remain untested in this run. Rating unchanged.

## Persistent context — Full Phase 1F run exposed execution-loop gaps — 2026-09-13

Session `6ac53422-90a3-4218-9c9f-850de87f39f9` / job
`25609f6e-8d90-4b29-8111-bee6ac5ea436` completed a real AI-only full 1F run
against the authorized local OWASP Benchmark bridge. Provider preflight passed;
22 reasoning cycles and 19 tool runs were persisted. AI successfully dispatched
HTTPX, SQLi, LFI/RFI, header injection, and SSL/TLS capabilities. The run was
cancelled safely after the planner repeatedly selected directory bruteforce,
which was rejected by the local-lab approval heuristic.

The complete gate failed in analysis, with 0 candidates and 0 validated
findings; those counts are inconclusive. The main code gaps are: false-positive
approval classification for read-only directory enumeration; an advertised
API security capability whose `api_url` input is not safely bindable; an
SSL/TLS tool that can encode `Network is unreachable` as a successful result;
and insufficient branch termination after repeated rejected actions. The
final failed cycle was induced by the emergency cancellation, not proof of
Qwen inference failure. Rating remains unchanged until these gaps are fixed
and a fresh full acceptance passes.

## Persistent context — Cross-layer audit failed before live testing — 2026-09-13

The read-only audit covered the complete execution-foundation path and did not
start the local provider or any target. Deterministic verification was green
(411 tests passed, compileall passed, 103 registered tools audited), but the
cross-layer contract was not accepted. The durable blockers are: planner names
that differ from three public registry names; model-facing capabilities with
no required-input/precondition descriptor, allowing unbindable selections;
legacy error text that can normalize to success; a directory-bruteforce
false-positive in local-lab approval; and no terminal suppression for repeated
rejected/unbindable action signatures. A latent issue also remains where
`run_phase1` records an exception and then returns success, relying on the API
integrity gate to catch it. Phase 1F and the rating remain unchanged. The
required next sequence is fix these contracts, rerun static regression, pass
provider preflight, and only then run live 1F.

## Persistent context — Six execution-foundation gaps fixed — 2026-09-13

The six blockers from the cross-layer audit are now fixed and regression-tested:
public planner names are canonical; model capabilities expose required inputs
and preconditions and filter unbindable tools; `_bind_inputs` covers the
advertised URL inputs; explicit legacy error prefixes produce typed failures;
local-lab directory enumeration is not confused with credential brute-force;
rejected/unbindable actions are terminally suppressed per meaningful state; and
`run_phase1`/API preserve explicit failure versus cancellation semantics.

Current evidence: focused execution-foundation suite **85 passed**; full
regression **424 passed** with 9 existing report-export deprecation warnings;
compileall, Compose, YAML, `git diff --check`, and registry audit passed;
registry 103/103 with 0 issues; synthetic capability audit 91 exposed
capabilities with 0 unbound required inputs. API and worker were rebuilt and
healthy. No provider or target was run in this pass, so Phase 1F live acceptance
and rating remain pending/unchanged.

## Persistent context — Live Phase 1F acceptance failed closed — 2026-09-13

Session `a88adce6-1fcd-4c38-bd28-35c1214ffe78` / job
`3e3c5221-bf35-43a7-9ab2-acf0eece32e6` executed a real AI-only run against the
authorized local OWASP Benchmark through a temporary HTTP bridge. Provider
preflight passed and the run persisted 49 reasoning cycles (48 succeeded, one
`all_ai_providers_failed`) and 57 tool runs (54 succeeded, three typed SSL/TLS
failures). The worker exercised real recon and analysis tools and produced 15
candidate findings, but all were `inconclusive`; no validated finding or
grounded report claim was produced.

The canonical job result was `error` because phase `analis` returned
`partial`; report quality was `0.3333` and export returned `409
report_not_ready`. A direct provider `/models` call and executable completion
performed after the failure both returned `200`, so the exact final provider
failure is unresolved and likely transient rather than a persistent JSON
contract failure. This is not proof of provider reliability.

Important remaining integrity gaps: `/execution/trace` reported only the
initial recon phase with zero cycles/actions even though durable cycle and
tool-run endpoints contained the live records; candidate evidence IDs were
stored only in metadata; `evidence_ids` and `validation_run_id` were empty;
and 48 baseline evidence gaps remained open. Phase 1F and the rating remain
unchanged.

## Execution-foundation code gate — 2026-09-13

The six audited execution-foundation gaps and the post-live integrity defects
were addressed in the working tree: canonical planner/registry naming,
bindable capability contracts, typed legacy failures, precise local-lab
approval, repeated-rejection termination, explicit phase failure propagation,
durable trace projection, candidate/evidence/validation readback, TLS
applicability, and report/export artifact gates.

Evidence: focused execution-foundation/report tests **80 passed**; full
regression **452 passed** in an isolated 4 GB runner, with 9 existing `fpdf2`
deprecation warnings. Compileall, Compose config, and `git diff --check`
passed. Final backend/worker images were rebuilt and recreated healthy, and
live/ready health checks returned `200` with readiness checks `ok`.

The 1 GB service test runner hit `exit 137` from test-runner memory pressure;
the isolated 4 GB run completed. No provider or target live run was performed
for this code gate. Phase 1F live acceptance and the rating remain unchanged.

## Persistent context — Current Qwen live Phase 1F rerun — 2026-09-13

Session `4915176c-b445-4e84-bd0d-435677b59364` / job
`893224e2-5533-4bde-ae2f-9d1835a28775` completed a real AI-only run against
the authorized local OWASP Benchmark through a temporary HTTP bridge. The
direct HTTPS path was incompatible with the current browser/TLS transport, so
the bridge rerun was used and then stopped. The job ended `done` with duration
`2522.236908` seconds and zero job errors.

This run proves more of the execution foundation than the prior failed live
run: `13/13` durable model/reasoning calls succeeded, `13` reasoning cycles
succeeded, `27` model-action traces were persisted, and `28/28` tool-runs
succeeded. Dispatch outcomes were `17 completed`, `2 accepted`, and `8
blocked`; blocked proposals were durable rather than silently lost. The target
preflight was HTTP `200`, `private_ip_rejected` was zero, execution-trace
integrity was `complete` with empty error lists, and candidate projection was
`ok`. Report artifact/export plumbing also worked: artifact `complete`, both
markdown endpoints HTTP `200`, redaction passed.

The run still does not pass the official complete Phase 1F gate: it produced
zero candidates and zero validation runs, left `12` evidence gaps open, and
the report was `review_required` with quality `0.3333` and claim grounding
`0.0`. Therefore candidate-to-validation persistence and grounded
vulnerability evidence are unproven, not zero; no target cleanliness or
vulnerability recall can be inferred. Authentication, business logic,
exploitation/impact, and hidden-label comparison remain later-phase work.
Rating remains unchanged.

## Persistent context — Coverage handoff hardening — 2026-09-14

The latest code pass addresses why the live Qwen run could discover Benchmark
surface yet repeatedly test only the root URL. `core/coverage_work_queue.py`
now maintains durable target-scoped work items and reconstructs them from
endpoints, coverage, request templates, attack-surface nodes, browser
observations, and nested locators. The AI contract requires an exact concrete
`endpoint_ref` for executable actions when runnable work exists; the controller
resolves it to a private queue ID, persists start/outcome/requeue/terminal
state, and reports unresolved/unaccounted work.

The provider script was synchronized with the same contract, including
`require_coverage_binding` and an executable smoke item. Focused tests passed
70/70, full regression passed 461/461 with 9 existing `fpdf2` warnings,
compile/Compose/diff checks passed, and both Docker images built. No provider
or target was run in this code gate. Phase 1F remains pending a fresh live
acceptance; zero candidates in the prior run remain inconclusive and rating is
unchanged. Later vulnerability-analysis, authenticated/business-logic,
exploitation/impact, and hidden-label evaluation are not proven by this change.

## Persistent context — Direct Benchmark Phase 1F rerun failed at recon — 2026-09-14

After provider URL update and API/worker recreation, provider `/models` was
reachable (`200`). The configured HTTP bridge on port `8446` was not listening,
but the running authorized Benchmark container was reachable (`200`) through
the allowlisted direct HTTPS endpoint on port `8444`. A properly scoped session
`29bed80a-8700-4d6f-bf85-66639fa4d50d` was created and job
`7ed4dca7-7770-4995-bc7a-7834d34d094a` ran with full preset/autopilot.

The job failed after `47.698725` seconds because the AI selected the legacy
`SSL/TLS Analyzer`. One durable reasoning cycle, one model call, and one valid
action trace prove the model was reachable and participating. The tool was
retried three times and each attempt failed with `[Errno 101] Network is
unreachable`; its implementation uses raw `socket.create_connection((domain,
443), timeout=5)` and does not honor the target's explicit `8444` port. Recon
therefore returned `partial` and fail-closed before vulnerability analysis.

Durable outcome: candidate projection `ok`, but `0` candidates, `0` validation
runs, report `review_required`, quality `0.3333`, grounding `0.0`. This is not
evidence that the Benchmark is clean. Phase 1F and rating remain unchanged.
The next code change must make local TLS analysis port-aware/guarded or remove
this incompatible legacy capability from the local-lab AI contract, then rerun
the same acceptance.

## Persistent context — execution outcome reduction code gate — 2026-09-14

The latest code pass separates four status layers: tool execution, phase
completion, job terminal outcome, and acceptance. Optional tool failures and
partial results are now retained as `completed_with_gaps` for review, while
provider, control-plane, persistence, and trace-integrity failures remain hard
failures. Phase 1F recovery is evidence-based: a later success must explicitly
reference a retryable prior run and match its target, tool, and (when present)
session identity. A same-tool success without lineage no longer closes the
failure.

The acceptance event uses the worker-injected durable repository, and the API
finally path now closes dispatched workflow actions for partial jobs so they do
not remain stuck in `running`. Focused tests passed 43/43; full regression
passed 493/493 with 9 existing `fpdf2` deprecation warnings; compileall, YAML,
Compose, diff checks, and both Docker image builds passed. No provider or
target was run. Phase 1F live acceptance and rating remain unchanged.

## Persistent context — full direct Benchmark Phase 1F live acceptance — 2026-09-14

The fresh authorized live run used session
`406cad07-bc26-499b-a419-86b07b5bc3f6` and job
`2c448c64-d685-4ffc-8383-4e76b122f087` against the allowlisted direct
`https://host.docker.internal:8444/benchmark/` endpoint. The configured
`8446` bridge was unavailable, but API/worker/provider preflight and the
Benchmark target all returned HTTP `200`; `private_ip_rejected` was zero and
the AI provider ran with deterministic fallback disabled.

This run proved the live AI path: 15 reasoning cycles and model calls
succeeded, 16 model-action traces were durable, and 13 durable tool-runs all
completed without hard or partial errors. It exercised HTTP probing, the
port-aware TLS analyzer, browser surface extraction, and API testing on a
concrete Benchmark testcase. Three candidates were projected and all had
validation rows, but all remained `inconclusive` with
`canonical_validation=false`; validated findings remained zero.

The official gate still failed. The acceptance queue had 270 work items with
only 1 completed and 269 queued/unresolved. The model repeated a command
injection proposal 12 times after it was blocked by an explicit approval
requirement instead of replanning. The recovery fixture/link was not
exercised, 15 non-blocking hypothesis/evidence gaps remained open, and the
report was `review_required` with quality `0.3333`, claim grounding `0.0`,
and validated evidence rate `0.0`. The generic coverage endpoint reported 164
tested rows while the authoritative queue still reported 269 unresolved;
this is now a separate accounting mismatch to fix.

Conclusion: materially better than the prior provider/transport failures, but
Phase 1F is not passed and rating is unchanged. The next code work is queue
closure/reconciliation, blocked-action replanning, and canonical
candidate-to-validation promotion. Zero validated findings remain
inconclusive and do not imply a clean Benchmark.

## Persistent context — blocker closure code gate — 2026-09-15

The operator explicitly paused live testing. This pass changed code and ran
local regression only; no provider, target, or live job was started.

The target-scoped coverage queue now reports two separate views: `unresolved`
includes all non-complete debt, while `unaccounted` includes only work that
has not reached an execution outcome (`queued`, `requeue`, `inconclusive`, or
`in_progress`). `inconclusive` is counted once. Pre-dispatch rejection is
durable diagnostic state, not a fabricated tool-run and not a consumed work
item.

Admission, precondition, tool-resolution, input-binding, and coverage-handoff
rejections are fed into the next AI context with target, tool, classification,
reason, and action signature. The suppression digest ignores runtime and
queue bookkeeping but changes for new observations/evidence. A new rejection
gets one bounded AI replan; the same terminally suppressed action in the same
evidence state stops instead of spinning through the entire recovery window.

The Phase 1F recovery check is now not-applicable when no retryable failure
occurred. When a retryable failure does occur, explicit linked success and
matching lineage remain mandatory. Verification: 73 targeted tests passed,
497 full regression tests passed, with 9 existing `fpdf2` warnings; compile,
YAML, Compose config, API/worker Docker build, and diff checks passed. Phase
1F and the rating remain unchanged until a later live acceptance proves queue
closure and canonical validation.

## Persistent context — Phase 1F live attempt after blocker-closure code gate — 2026-09-15

Live session `b93cdbda-3fc7-4a52-b63d-74d459687ca2`, job
`267aba7e-2270-4566-bfc6-4717ec7d8391`, used the direct authorized local
Benchmark endpoint on `host.docker.internal:8444` because the configured
`8446` bridge was unavailable. API/worker/direct target health were available,
and the local provider participated with deterministic fallback disabled.

Durable readback proved `47` reasoning/model calls, `46` AI action traces, and
`46` dispatch outcomes. The trace projection was complete and candidate
projection was healthy. However, `46` tool runs failed with
`private_ip_rejected`; the only successful run was a `phase:recon` narrative,
not an evidence-producing tool result. The safety-kernel handoff recorded
`local_lab_bounds_applied=false`, so the local-lab authorization did not reach
the actual tool execution boundary. The AI provider was therefore not the
primary blocker in this run.

The job was cancelled after the repeated non-retryable rejection pattern was
confirmed, to prevent a runaway 120-minute loop. Final durable counts were
zero candidates, zero validation runs/checks/traces, zero acceptance events,
and one narrative observation. Report/export returned `409 report_not_ready`
as expected for a cancelled job. Phase 1F remains not passed and rating remains
unchanged. Next code work must propagate local-lab authorization into the
safety-kernel path for every tool and make repeated terminal runner failures
stop the AI loop instead of permitting repeated selections. A successful phase
narrative must also inherit the underlying tool failure status.

## Persistent context — P0 scope-propagation unification code gate — 2026-09-15

All five P0 fixes from the EVENT-029 audit are implemented and regression-
verified; no provider or target was run in this pass.

- `core/authorized_lab_mode.py` now holds the single truth:
  `is_local_lab_scope()` (hostname + session rule, no yaml — conservative
  mission gate) and `is_authorized_lab_target()` (scope + yaml allowlist —
  approval power). `issue_preapproval` fails closed without the explicit
  session rule, so a preapproval can never again claim authorization that
  the kernel or recon mission would deny.
- `core/recon_orchestrator.py` delegates `_explicit_local_lab_scope` to the
  shared scope; `core/structured_runner.py` and `tools/playwright_tools.py`
  no longer compute or pass a caller-side `allow_private` flag — the kernel
  reads the session rule itself (anti-SSRF preserved).
- `frontend-pentest/app/page.tsx` hostname definition aligned with the
  backend; `core/session_store.py` `create()` fail-fasts local targets
  without the private opt-in (400-level explicit message).
- `api.py` phase narratives inherit the authoritative phase status; a failed
  tool phase can no longer look like a successful tool run.
- `core/autonomous_web_pentest.py` stops fast on repeated terminal
  policy/scope failures (threshold 5 via
  `terminal_failure_stop_threshold`), resets idle only on success, and
  resets the streak on new evidence/coverage progress.

Verification: focused suites green; **500 full-regression tests passed, 0
failed** (497 prior + 3 new: distinct-tool terminal stop,
streak-reset-on-success, no-rule private rejection); 9 existing `fpdf2`
warnings; `git diff --check` clean; YAML parse passed; Docker image
`nexus-p0-verify` built. Recorded as EVENT-030, ledger
`PHASE1-SCOPE-PROPAGATION-UNIFICATION-P0-CODE-GATE-2026-09-15`, and a new
scorecard `phase_records` entry. Rating unchanged. Next live run must use a
fresh session carrying the explicit lab rule and prove zero
`private_ip_rejected`, queue closure, canonical evidence/validation, and
report readiness. Do not change the model first — the provider already
proved 47 durable calls.

## Persistent context — P1 hardening code gate — 2026-09-15

P1 follow-up audit is implemented and verified; no provider or target run.

- P1-6: 56-file `tools/`+`engines/` transport audit found zero raw egress
  (all `Session()` = `GuardedSession`, all subprocess via facade,
  `verify=False` funneled into the strict guarded client). Three DNS call
  sites moved to `guarded_dns.resolver`; `gethostbyname_ex` added; new AST
  gate `test_tools_use_only_guarded_transport` blocks future raw imports.
- P1-7: `analyze_ssl_tls` verified already port-aware via
  `create_tls_connection`; `scan_port` now returns `raw_network_gated`
  instead of fake closed and `recon_target` reports gated ports honestly.
- P1-8: `describe_model_routing()` + cycle-1 `model_routing_unresolved`
  event so silent OpenRouter fallthrough is visible in minute 1.
- P1-9: `tests/test_local_lab_scope_end_to_end.py` proves both polarities
  with a real runner + real kernel + real mission gates against an
  ephemeral fixture.

Verification: **506 full-regression tests passed, 0 failed** (500 prior + 6
new); 9 existing `fpdf2` warnings; `git diff --check` clean; image
`nexus-p1-verify` built. Recorded as EVENT-031, ledger
`PHASE1-P1-HARDENING-CODE-GATE-2026-09-15`, and a new scorecard entry.
Rating unchanged. P0+P1 audit code work is complete; the remaining proof is
the live 1F run per the handoff checklist.

## Persistent context — P2 gate-realism code gate — 2026-09-15

- P2-10: `dynamic_execution_proven` now requires information gain, not
  volume. Simulation-proven: the 47-cycle zero-progress shape yields not
  proven; a healthy evidence-bearing run yields proven.
- P2-11: closure measured — ~35 items bounded (feasible) vs ~300 unbounded
  (impossible); `failed`/`blocked` are accounted debt, closure still
  requires zero runnable/in-progress/inconclusive/unaccounted.

Verification: **508 full-regression tests passed, 0 failed** (506 prior + 2
new closure tests); 9 existing `fpdf2` warnings; `git diff --check` clean;
image `nexus-p2-verify` built. Recorded as EVENT-032, ledger
`PHASE1-P2-GATE-REALISM-CODE-GATE-2026-09-15`, and a new scorecard entry.
Rating unchanged. P0+P1+P2 audit code work is complete; the remaining proof
is the live 1F run per the handoff checklist.

## Persistent context — Contract-ceiling crash fix — 2026-09-15

Live run `de7d94cd` proved P0/P1/P2 in production (101 cycles, zero
rejections, 197 candidates, integrity complete) then crashed on
`search_depth=101` vs the `le=100` contract: branch depth tracked
`cycle_number` unbounded. Fixed with depth clamp (branch + cycle),
attempt/fallback/latency/score clamps, sentinel exclusion, telemetry caps
(500/200), and bounded acceptance config (40 cycles / 2700s / threshold
5). Verification: **511 passed, 0 failed**; diff/YAML/compose clean; image
`nexus-p1fix-verify` built. Recorded as EVENT-033, ledger
`PHASE1-CONTRACT-CEILING-FIX-2026-09-15`, and a new scorecard entry.
Rating unchanged. Next is a fresh bounded live 1F rerun.

## Persistent context — Phase 1 LIVE PASS — 2026-09-15

Codex ran the acceptance (`3dca1c21` / `cfad0931`, direct Benchmark 8444);
this session independently verified it via Supabase readback: job
`succeeded` + attempt `succeeded`; 43/43 tool runs succeeded with zero
error codes; 42 cycles/calls, 41 traces/actions; 90 observations;
6 inconclusive candidates; 94 inconclusive linked validation runs;
queue 3/3 completed; report artifact present. The durable
`phase1_acceptance_evaluated` event is status `pass`, gate 1F, all 16
checks PASS. Decision: **Phase 1 Execution Foundation PASSED** (first
verified live pass). Scope honesty: narrow surface (4 tools, 3 queue
items) — foundation only, Phases 2–7 unproven. Capability scores unchanged.
Recorded as EVENT-034, ledger `PHASE1-EXECUTION-FOUNDATION-LIVE-PASS-2026-09-15`,
and a new scorecard record. Next: Phase 2 scoping.

## Persistent context — PentAGI study — 2026-09-15

Studied `vxcontrol/pentagi` (2 subagents, Go backend deep-read). Key
takeaways for Nexus: per-role tool executors, plan-delta patches, 2-layer
memory (`successful_tools` query first), full loop guards
(repeat-detector/mentor/reflector/per-role limits/summarizer), per-role
model split, gateway prompt hardening (XML delimiters, closing tool,
memory-first, dual-channel), per-agent testing, status back-propagation
with cancel-to-waiting. Not adopted: DinD socket-mount, rejected
no-new-privileges, GraphQL. Mapped: executor/guards/model-split ->
Phase 2; memory -> Phase 3; prompt -> gateway; testing -> Phase 7.
Recorded as EVENT-035. No score change.

## Persistent context — Phase 2 AI-native architecture code gate — 2026-09-16

Implemented the contract in `docs/phase2_plan_rata_kanan.md`: role-aware model
routing and tool surfaces; dynamic context/completion budgets; semantic retry;
scan/attack/mission/session context; AJAX/passive/technology/insertion-point
wiring; typed identity, business-logic, race, OOB, retest, proof, and
injection validation; repeat/mentor/reflector/summarizer loop controls;
per-cycle role limits; plan patches; cancel-to-waiting; fixed-order XML
reasoning; and registry/config/harness coverage. XPath/LDAP/NoSQL have
dedicated policies and title/summary-only signals are excluded.

Verification: **560 full-regression tests passed, 9 existing warnings**;
proof/injection subset **17 passed** and complete Phase 2 focused suite
**30 passed**; compile, YAML, Compose
config, `git diff --check`, and Docker builds for `pentest-ai-backend` and
`nexus-worker` passed. After recreate, both services were healthy with restart
count 0; `/health/live` and `/health/ready` returned 200 and all readiness
checks were `ok`. No provider, target, or live job was started; Phase 2 live
status remains unproven and rating unchanged.

The portable Phase 2 audit scaffold is now at `docs/audits/phase2/` with a
Markdown packet, JSON result/environment/manifest files, exact-command
template, and checksum template. It is not evidence until populated from a
fresh live run and independently recomputed.

## Persistent context — Phase 2 punch-list closure — 2026-09-16

Fixed the 10 deviations from auditing codex Phase 2 vs the rata-kanan plan:
surface restore (naabu/log/csv, denied 26, `_infer` fix), validator/refiner
bindable, admit fail-closed (stamped/legacy/unstamped), oob_policy wired,
YAML blocks restored, graphql/param budgets live, AI-backed reflector,
gateway role+fewshots+retry variant, 6 role-lock tests, matrix scoped to
harness roles. Verification: **566 passed, 0 failed**; diff/YAML clean.
Recorded as EVENT-041, ledger `PHASE2-PUNCHLIST-CLOSURE-2026-09-16`, and a
new scorecard record. Rating unchanged. Next: Phase 2 live acceptance.
