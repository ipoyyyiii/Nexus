# Nexus Event Log

Append-only operational memory for Nexus. Add an entry after every meaningful
run, live test, upgrade, bug, gap discovery, fix, decision, or verification.
Do not rewrite history to make a result look better. This file must never
contain API keys, tokens, passwords, cookies, credentials, private raw
responses, or other secrets.

## Entry format

```text
## EVENT-YYYY-MM-DD-NNN — short title

- Date/time:
- Type: run | upgrade | bug | gap | fix | decision | verification
- Phase/sub-phase:
- Objective:
- Environment/target:
- Exact command or endpoint:
- Change or observation:
- Result: proven | passed | failed | partial | inconclusive | blocked | unproven
- Evidence/artifact IDs:
- Impact on rating: increased | decreased | unchanged | not rated
- Remaining work:
```

## EVENT-2026-09-01-001 — Persistent context and event memory created

- Date/time: 2026-09-01
- Type: upgrade
- Phase/sub-phase: Phase 0 governance; Phase 1 planning context
- Objective: Preserve the official roadmap and project context across resumed
  sessions, including every run, upgrade, bug, and known gap.
- Environment/target: Local repository
- Exact command or endpoint: Documentation-only change
- Change or observation: Added `NEXUS_CONTEXT_MEMORY.md` and this append-only
  `NEXUS_EVENT_LOG.md`; linked both from `PROJECT_HANDOFF.md` and recorded the
  maintenance rule in the ledger and scorecard.
- Result: passed
- Evidence/artifact IDs: `NEXUS_CONTEXT_MEMORY.md`, `NEXUS_EVENT_LOG.md`
- Impact on rating: unchanged
- Remaining work: Append a new entry whenever a qualifying project event
  occurs.

## EVENT-2026-09-01-002 — Phase 1 execution-foundation gap map confirmed

- Date/time: 2026-09-01
- Type: gap | decision
- Phase/sub-phase: Phase 1 — AI-native architecture; Execution Foundation
- Objective: Keep the official 1A–1F execution-foundation breakdown aligned
  with the actual acceptance evidence.
- Environment/target: Local Docker Compose runtime and authorized local lab
- Exact command or endpoint: Review of the latest live acceptance artifacts
- Change or observation: 1A transport/scope and 1B dynamic execution are
  proven. 1C failure semantics/recovery remains unproven. 1D durable AI
  observability is partial: durable cycles/calls/traces exist, but provider
  failures, invalid action traces, and adaptation quality remain open. 1E
  validation/evidence is partial: candidate validation integrity is improved,
  but report-claim idempotency and complete evidence closure remain open. 1F
  live acceptance has not passed.
- Result: partial
- Evidence/artifact IDs: `PHASE1-LIVE-AI-ACCEPTANCE-2026-09-01`,
  `NEXUS_CONTEXT_MEMORY.md`
- Impact on rating: unchanged
- Remaining work: Close 1C–1E, then rerun the full Phase 1 live acceptance
  gate and score only from objective evidence.

## EVENT-2026-09-01-003 — Plan to close Phase 1C–1F

- Date/time: 2026-09-01
- Type: decision
- Phase/sub-phase: Phase 1 — AI-native architecture; Execution Foundation
- Objective: Close 1C through 1F and perform live acceptance after the local AI
  provider is brought online.
- Environment/target: Local Docker Compose runtime; authorized crAPI primary
  evaluation target
- Exact command or endpoint: Pending provider activation
- Change or observation: Work will proceed through tool failure semantics,
  durable AI observability and adaptation, validation/evidence integrity, then
  the full live acceptance gate. AI is required for 1D and 1F; 1C and most of
  1E can be verified without it.
- Result: pending
- Evidence/artifact IDs: `NEXUS_CONTEXT_MEMORY.md`
- Impact on rating: unchanged
- Remaining work: Activate the AI provider, implement the fixes, run the live
  tests, and record objective results.

## EVENT-2026-09-02-001 — Execution Foundation regression and rebuild

- Date/time: 2026-09-02
- Type: verification | run
- Phase/sub-phase: Phase 1 — AI-native architecture; Execution Foundation 1C–1F
- Objective: Verify the landed tool-contract, AI telemetry, validation, and
  report-integrity changes before live acceptance.
- Environment/target: Local macOS Docker Compose runtime; authorized local
  OWASP Benchmark bridge
- Exact command or endpoint: Five targeted pytest groups covering 110 tests;
  `docker compose build pentest-ai-backend nexus-worker`; forced recreate;
  `/health/ready`; container-to-lab HTTP preflight
- Change or observation: All 110 tests passed. API and worker rebuilt and
  became healthy; readiness returned HTTP 200; lab preflight returned HTTP 200.
- Result: passed
- Evidence/artifact IDs: `tests/test_structured_contract.py`,
  `tests/test_reasoning_gateway.py`, `tests/test_execution_integrity.py`,
  `tests/test_autonomous_web_pentest.py`, `NEXUS_CONTEXT_MEMORY.md`
- Impact on rating: unchanged
- Remaining work: Prove the behavior in the integrated live acceptance gate.

## EVENT-2026-09-02-002 — Legacy pentest entry path rejected without session context

- Date/time: 2026-09-02
- Type: bug | verification
- Phase/sub-phase: Phase 1 — Execution Foundation 1A/1F preflight
- Objective: Start the authorized local OWASP Benchmark acceptance job.
- Environment/target: Local OWASP Benchmark bridge
- Exact command or endpoint: `POST /pentest` using job
  `f99961fd-3d68-40ff-a281-be82f88d2f3a`
- Change or observation: The legacy path created a session row without the
  required `session_context`; Nexus correctly rejected it with
  `Session scope context not found` before any tool ran.
- Result: blocked
- Evidence/artifact IDs: job `f99961fd-3d68-40ff-a281-be82f88d2f3a`
- Impact on rating: unchanged
- Remaining work: Use the official session setup path or fix the legacy path
  before relying on it for future acceptance runs.

## EVENT-2026-09-02-003 — Full Execution Foundation live acceptance failed closed

- Date/time: 2026-09-02
- Type: run | gap
- Phase/sub-phase: Phase 1 — Execution Foundation 1F
- Objective: Exercise the complete 1A–1E foundation with the AI provider live.
- Environment/target: Authorized local OWASP Benchmark bridge; Dolphin3-Cyber
  provider; full preset; autopilot; explicit private-lab session scope
- Exact command or endpoint: `POST /sessions`, then `POST /pentest`, followed by
  `/job/{job_id}`, `/sessions/{session_id}/tool-runs`, reasoning cycles,
  execution trace, candidates, validation, report, and export endpoints
- Change or observation: Private transport passed. The job recorded 16 tool
  runs (15 succeeded, 1 failed), 5 model calls (1 succeeded, 4 failed), 5
  cycles (1 succeeded, 4 failed), 14 candidates (1 validated, 13
  inconclusive), and no report/export acceptance. The authoritative browser
  tool timed out and triggered the execution-integrity gate.
- Result: failed
- Evidence/artifact IDs: job `616a8efb-ab44-4da1-af67-437e9bd5fe3e`, session
  `ccaa00a9-f119-4143-ac8c-5f2222f9baa6`, tool run
  `run_64f3f2001ad74b15a3ad73f482b12c2f`
- Impact on rating: unchanged
- Remaining work: Make browser timeout recovery close the failed attempt when
a retry succeeds, stabilize Dolphin JSON/protocol output, ensure every
AI-expected action receives a durable dispatch outcome, then rerun 1F.

## EVENT-2026-09-02-004 — Execution Foundation hardening regression

- Date/time: 2026-09-02
- Type: fix | verification
- Phase/sub-phase: Phase 1 — Execution Foundation 1C–1F
- Change: Added cooperative browser partial-timeout handling, strict
  same-tool/same-target later-success reconciliation, and durable
  `dispatch_outcome_missing` records for missing AI callbacks.
- Environment: macOS Docker Compose; authorized local OWASP Benchmark bridge.
- Verification: Docker regression **113 passed**; browser behavioral test
  passed; API/worker recreated; readiness and target returned HTTP 200.
- Result: code-level hardening passed; rating unchanged.
- Remaining work: Prove the paths with a live AI provider.

## EVENT-2026-09-02-005 — Fresh live run completed with provider blocker

- Date/time: 2026-09-02
- Type: run | gap
- Phase/sub-phase: Phase 1 — Execution Foundation 1F
- Evidence: Session `757b4e8b-3914-4b36-b079-60d83c731ebd`; job
  `10394abf-8111-41da-9f2c-3a66f2c28f93`; terminal `done`; 64 non-narrative
  runs (47 succeeded, 1 partial, 0 failed, 16 skipped); zero private-IP
  rejections; five V2 validated evidence-linked candidates; md/pdf/docx
  exports HTTP 200.
- Provider result: configured Dolphin ngrok routes returned HTML HTTP 404;
  two reasoning cycles/model calls failed `NotFoundError`; zero AI
  actions/traces; deterministic fallback executed.
- Result: 1F failed despite job completion; `done` is not AI acceptance.
- Impact on rating: unchanged.
- Remaining work: Reconnect provider, pass health/models/completion preflight,
  and rerun the identical live gate.

## EVENT-2026-09-02-006 — Fresh live AI acceptance failed on protocol and timeout

- Date/time: 2026-09-02
- Type: run | gap
- Phase/sub-phase: Phase 1 — Execution Foundation 1A–1F
- Objective: Test the complete execution foundation against the authorized
  local OWASP Benchmark with Dolphin3-Cyber active.
- Environment/target: macOS Docker Compose; API/worker healthy; local
  Benchmark bridge; explicit `host.docker.internal` scope with
  `allow_private: true`; full/autopilot.
- Exact command or endpoint: Direct provider `/health`, `/v1/models`, and
  `/v1/chat/completions` preflight; `POST /sessions`; `POST /pentest`; durable
  audits through `/job/{job_id}`, tool-runs, execution trace, reasoning cycles,
  candidate validation, workflow report, and export endpoints.
- Evidence/artifact IDs: session
  `f05255e6-d7a3-45de-8e6f-6faddb28d2f2`; job
  `c1a01b11-09b4-4581-8eeb-d2ba3a1c8b6f`; failed tool-run
  `run_80d7f1930d5e4be6a85ad95b40172c3e`; report
  `report_a9652bfea40e174ec4bdfb93a9760f13`.
- Change or observation: Preflight and transport passed. The run produced 69
  durable tool-runs (46 succeeded, 4 partial, 1 failed, 18 skipped), 5
  reasoning cycles/model calls (all failed `_GatewayProtocolError`), 12
  candidates (5 validated, 7 inconclusive), and an evidence-grounded workflow
  report. The authoritative browser open-redirect call still timed out and
  failed the job gate. Job export returned 409 because the terminal job was
  `error`.
- Result: failed; this is not evidence that the Benchmark target is clean.
- Impact on rating: unchanged.
- Remaining work: Fix full-prompt Dolphin JSON/protocol compatibility; make
  retryable browser timeout recovery close or reconcile the failed attempt;
  rerun 1F and require successful AI action traces plus report/export readiness.

## EVENT-2026-09-02-007 — Corrected-provider Execution Foundation acceptance

- Date/time: 2026-09-02
- Type: run | verification | gap
- Phase/sub-phase: Phase 1 — Execution Foundation 1F
- Objective: Run the complete authorized 1A–1F live acceptance with the updated
  Dolphin3-Cyber provider and verify durable AI, execution, validation, and
  report behavior.
- Environment/target: macOS Docker Compose; local OWASP Benchmark bridge;
  full/autopilot; explicit 'host.docker.internal' private scope;
  'allow_private=true'.
- Evidence/artifact IDs: session
  '247d5603-95b2-46bf-b4cf-c560372cc55c'; job
  '13d7e512-7282-4820-936a-2c4b232c7b0a'; report artifact
  '/app/reports/247d5603-95b2-46bf-b4cf-c560372cc55c_13d7e512.md'.
- Observation: API/worker/target/provider preflight passed. The job completed
  durably in 1625.30s. Audit found 70 endpoint rows (68 structured), with
  47 succeeded, 5 typed partial, 0 failed, and 18 typed skips. Six reasoning
  cycles/model calls succeeded; 13 actions and 4 blocked actions were traced;
  12 candidates produced 5 evidence-linked validated records and 7
  inconclusive records. No private-IP rejection, dispatch-missing, or
  validation-persistence error occurred.
- Report verification: workflow report quality 1.0, 10 grounded claims, five
  finding IDs, zero redaction leaks; job report/export HTTP 200. Three repeated
  report reads left 10 durable claims, so the earlier duplication issue did
  not reproduce.
- Gap: five browser open-redirect runs stayed partial with no later successful
  same-target retry; one mixed-content skip lacked a typed reason; the legacy
  assessor logged two ngrok gateway errors that were caught before structured
  report persistence.
- Result: partial live acceptance; 1F not passed. This is not evidence that
  the Benchmark target is clean and does not measure hidden-label recall.
- Impact on rating: unchanged.
- Remaining work: Add a typed reason for every skipped tool, run a dedicated
  retry-recovery acceptance, and stabilize/remove the legacy assessor gateway
  dependency before calling the whole foundation reliability-clean.

## EVENT-2026-09-02-008 — Execution Foundation 1C–1F implementation hardening

- Date/time: 2026-09-02
- Type: upgrade | regression verification
- Phase/sub-phase: Phase 1 — Execution Foundation 1C–1F
- Objective: Close the known tool-contract, browser, recovery, AI-assessment,
  and acceptance-gate gaps before the next provider-backed live run.
- Environment: macOS Docker Compose; rebuilt API/worker images; AI provider
  intentionally offline; no live target workflow executed.
- Changes: typed failure/partial/skip normalization; explicit recon skip
  metadata; adaptive encoded browser redirect observation; durable retry
  recovery linkage; canonical ReasoningGateway assessor; fail-closed 1F
  evaluator; removal of hidden default hypothesis/action count ceilings.
- Verification: focused **60 passed**; full worker-image regression **377
  passed, 10 warnings**; Docker build passed; recreated API/worker;
  `/health/live` HTTP 200 and `/health/ready` HTTP 200 with autonomous mode,
  Supabase, durable schema, and Phase 1 schema healthy.
- Result: implementation/regression verified; live acceptance pending.
- Evidence: test commands run in the rebuilt `nexus-worker` image; readiness
  response recorded from `http://127.0.0.1:8000/health/ready`.
- Impact on rating: unchanged.
- Remaining work: Start Dolphin3-Cyber, run the full authorized 1F live gate,
  verify durable AI calls/actions, recovery, report/export, and update the
  scorecard only from those live results.

## EVENT-2026-09-02-009 — Execution Foundation 1F live acceptance

- Date/time: 2026-09-02
- Type: run | verification | gap
- Phase/sub-phase: Phase 1 — Execution Foundation — 1F
- Objective: Execute the full authorized OWASP Benchmark workflow with the
  active local Dolphin3-Cyber provider and evaluate the durable 1F gate.
- Environment/target: macOS Docker Compose; provider via Google Colab/ngrok;
  `http://host.docker.internal:8446/benchmark/`; session
  `234e2969-265b-4f02-a238-7bd1084e39b8`; job
  `c356fb34-722b-4bae-b6df-5dcb88fd7644`.
- Exact command or endpoint: `POST /sessions`, `POST /pentest`, poll
  `GET /job/{job_id}`, then durable tool-run/trace/cycle/candidate/report
  endpoints and `core.phase1_acceptance.evaluate_phase1_acceptance`.
- Change or observation: The corrected authorized scope had
  `allow_private: true`; no private-IP rejection occurred. The run persisted
  66 authoritative rows: 47 succeeded, 1 partial, 2 failed, 18 skipped; 3
  reasoning cycles, 3 model calls, 2 model-action traces, 11 trace actions,
  9 candidates, 5 validated candidates, and zero validation persistence errors.
- Result: failed
- Evidence/artifact IDs: `run_94b926cf2be84d239492c5648fcb5763`,
  `run_033b1198a1e244b890fe8e86f0bbbcb4`,
  `run_fe215e2d73984c78a2d0bd478ca6138f`,
  `cand_41e65bb6a437424a9a656d6914e5686c`,
  `cand_5c1d250b665146cf87af12ffb6e6f62d`.
- Impact on rating: unchanged
- Remaining work: Fix or replace the two legacy parameter-discovery proxy
  paths, make the redirect timeout recover durably, resolve required-coverage
  skips or classify the local-lab contract explicitly, add a dedicated retry
  recovery fixture, and rerun 1F. Report quality passed, but job/export
  durability did not because the job ended in error.

## EVENT-2026-09-03-010 — Full code review and Execution Foundation hardening

- Date/time: 2026-09-03
- Type: code review | upgrade | fix | verification
- Phase/sub-phase: Phase 1 — AI-native architecture; Execution Foundation 1C–1F
- Objective: Review the entire project before further fixes and remove runtime
  paths that mismatch the canonical AI-native architecture.
- Environment/target: Local repository; macOS Docker Compose source; no live
  target workflow in this checkpoint; provider intentionally not required.
- Exact command or endpoint: `rg --files` inventory; ECC audits by Carson,
  Kant, and Volta; `py_compile` for API/worker/core/tools; focused pytest;
  `pytest -q -p no:cacheprovider`; `git diff --check`; YAML parse check.
- Change or observation: Canonical full/recon execution no longer builds
  legacy CrewAI agents; guarded transport no longer inherits ambient proxies;
  parameter discovery/recon/browser preserve typed errors and recovery;
  ReasoningGateway has configurable transient-provider retry with distinct
  retry/fallback telemetry; config snapshots deep-merge; circuit-breaker skips
  are operationally typed and not false required coverage.
- Result: implementation/regression passed; live 1F unproven
- Evidence/artifact IDs: `NEXUS_CONTEXT_MEMORY.md`,
  `PROJECT_HANDOFF.md`, `NEXUS_UPGRADE_LEDGER.md`,
  `NEXUS_SCORECARD.yaml`; focused **75 passed**; full **387 passed, 9
  warnings**; `git diff --check` clean.
- Impact on rating: unchanged
- Remaining work: Start the provider and rerun the fresh authorized 1F live
  gate. Only that run can prove durable recovery, provider participation,
  report/export completion, and whether the rating changes. Worker/API
  process-local compatibility state and Phase 2–5 capability evaluation remain
outside this checkpoint.

## EVENT-2026-09-03-011 — Execution Foundation local gap closure

- Date/time: 2026-09-03
- Type: code review | fix | regression verification
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1C–1F
- Objective: Close the reviewed runtime gaps before the next provider-backed
  live test; live testing was intentionally paused because the AI provider was
  offline.
- Environment/target: macOS Docker Compose source; no provider inference and no
  target workflow executed.
- Changes: bounded worker recovery/telemetry retries; typed legacy
  cancellation/failure semantics; partial-as-failure mission status;
  session-scoped canonical V2 validation; durable evidence verification in the
  acceptance gate; synchronous non-blocking readiness route; exact-origin
  browser local-lab authorization and request/response accounting; authorized
  local-lab discovery defaults.
- Verification: Docker build passed; focused **83 passed**; full **398 passed,
  9 warnings**; syntax/YAML/diff checks passed; API `/health/live` and
  `/health/ready` HTTP 200; API and worker healthy.
- Result: implementation/regression verified; live 1F pending.
- Impact on rating: unchanged.
- Remaining work: Start the local provider and run the fresh authorized 1F
  acceptance gate. Only that run can prove durable AI participation, retry
  recovery, complete report/export behavior, and whether the score changes.

## EVENT-2026-09-04-001 — AI-only live 1F acceptance attempt

- Date/time: 2026-09-04
- Type: live test | failure diagnosis
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F
- Environment/target: macOS Docker Compose; local OWASP Benchmark
  `http://host.docker.internal:8446/benchmark/`; local Dolphin3-Cyber via
  Google Colab.
- Configuration: `reasoning.deterministic_fallback=false`; no deterministic
  fallback cycles; `scan_preset=full`; `auto_pilot=true`.
- Job/session: `1acebf36-718c-448b-b58a-9b48f63a52e2` /
  `f0454ba4-bdb5-4b37-a549-bb7399720e25`.
- Result: failed at execution-integrity gate; 0 tool runs, 0 candidates, 0
  validated findings.
- Provider evidence: one durable local model call succeeded (~30.3s). The
  model returned a `hypothesize` action without canonical `tool_name`; a
  scanner name appeared only in metadata, so no admissible recon action was
  executable.
- Secondary finding: recon failure did not stop the phase loop; analysis wrote
  a phase narrative with no authoritative action before the gate rejected it.
- Verification: focused **27 passed**; compile and `git diff --check` passed;
  API/worker healthy and readiness checks `ok`.
- Score decision: unchanged; 1F not passed.
- Next work: phase-aware model contract, evidence-reference validation, and
  fail-fast phase sequencing.

## EVENT-2026-09-04-002 — Execution Foundation contract hardening (live paused)

- Date/time: 2026-09-04
- Type: architecture fix | regression verification
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1C–1F
- Environment/target: local repository only; no provider inference and no live
  target workflow because the operator will start the local model manually.
- Changes: phase-aware executable-action contract; AI-only semantic correction
  retry; invented-evidence and metadata-only tool rejection; durable recon
  cycle/call/action telemetry with dispatch outcomes; fail-fast phase ordering;
  isolated offline benchmark fallback configuration.
- Verification: focused **21 passed**; full **400 passed, 9 warnings** with
  process-only dummy OOB variables; compile, YAML, Compose config, and diff
  checks passed.
- Result: implementation/regression verified; live 1F pending.
- Score decision: unchanged.
- Next action: operator starts local Dolphin3-Cyber provider, then run fresh
  authorized 1F acceptance and inspect durable preflight/cycle/tool lineage.

## EVENT-2026-09-08-001 — Live 1F acceptance: AI participation proven, gate failed

- Date/time: 2026-09-08
- Type: live acceptance / gate failure
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F
- Environment/target: macOS Docker Compose; authorized local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark/`; local Dolphin3-Cyber provider
  reached through the configured remote tunnel.
- Job/session: `78342d12-1e7d-404f-a23e-b1412e25b6aa` /
  `4c33f21f-dfa6-4302-a1a3-d3df113e6266`.
- Preflight: API/worker healthy; readiness 200 with durable schema checks ok;
  provider `/health` and `/models` both 200; live config had
  `deterministic_fallback=false`, `reasoning.control_mode=ai_first`, and an
  explicit authorized scope context.
- AI evidence: durable recon model call succeeded using `dolphin3-cyber`;
  latency about 49.5s; canonical `run_read_only` action selected
  `waf_behavior_profile` with hypothesis `h1`; authoritative tool dispatch
  succeeded. A later AI reasoning call also persisted as succeeded and stopped
  with `Model recommended stop.` No deterministic fallback cycle occurred.
- Tool evidence: 3 durable tool-run rows; one authoritative recon tool run
  succeeded; phase narrative rows also persisted.
- Findings: 0 candidates and 0 validated findings. This run is not a
  vulnerability-coverage score.
- Gate result: **failed closed**. The canonical assessment cycle ended with
  `ReasoningPersistenceError`; its cycle row exists but its child hypotheses,
  actions, decisions, model calls, and model traces were not persisted. The
  job therefore ended with `Execution integrity failure` and no report/export
  acceptance.
- Provider diagnosis: after the run, a direct contract inference request
  received no bytes and timed out at 120s while `/health` remained 200. This
  means health is not an inference-readiness signal; the provider needs a clean
  restart and a real completion probe before another acceptance run.
- First attempt note: an earlier job without an explicit session was rejected
  before recon with `Session scope context not found`; it is excluded from the
  acceptance metrics. The fresh run above used an explicit authorized session.
- Score decision: unchanged; 1F not passed.
- Next work: restart the Colab provider, verify one real completion (not only
  health/models), then isolate and fix the assessment child-persistence error
  before rerunning the same acceptance protocol.

## EVENT-2026-09-08-002 — Assessment persistence diagnostics and provider timeout propagation

- Date/time: 2026-09-08
- Type: code fix / regression verification; no live provider or target
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1C–1F
- Changes: assessment persistence failures now preserve a bounded error code,
  failing table, cause type, and cause message; terminal job state receives the
  structured error; production ChatOpenAI clients receive the gateway timeout
  so a watchdog timeout does not leave an unbounded HTTP request behind; added
  focused regression coverage for both behaviors.
- Verification: focused **36 passed**; full **402 passed, 9 warnings**;
  Python compile, YAML parse, Compose config, and `git diff --check` passed.
- Live status: provider and target were not contacted; Docker images were not
  rebuilt or recreated.
- Decision: implementation/regression verified; live 1F remains pending and
  rating remains unchanged.
- Next action: operator rebuilds/recreates the backend and worker, starts the
  same Dolphin3-Cyber provider, and reruns the authorized 1F acceptance. The
  next failure, if any, should identify the exact persistence table/cause.

## EVENT-2026-09-08-003 — Current live 1F failed at AI recon contract

- Date/time: 2026-09-08
- Type: live acceptance / failed gate
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F
- Environment/target: macOS Docker Compose; authorized local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark`; configured local-model tunnel
- Job/session: `f87c3033-e0f1-4ed1-b669-dd6d22721dc3` /
  `949b5b63-f75b-4106-9b8f-7e9b48876804`
- Preflight: API/worker readiness passed; provider models HTTP 200; direct
  completion preflight HTTP 200 with valid Nexus JSON; live config was
  `ai_first` and `deterministic_fallback=false`.
- Failure: recon failed closed before the first authoritative tool run. Two
  model attempts were durably recorded as `_GatewayProtocolError`.
- Reproduction: under a realistic recon request, the provider returned empty
  hypotheses/actions with `stop.triggered=false`; this is valid JSON but not an
  admissible executable phase decision.
- Durable result: 1 failed reasoning cycle, 2 failed model calls, 0 tool runs,
  0 candidates, 0 validated findings. Export returned `409 report_not_ready`.
- Decision: **1F failed; rating unchanged.** Zero findings are inconclusive.
  The blocker is model contract adherence under the recon prompt, not API
  readiness or target reachability.
- Next action: correct provider prompt/template/model behavior so at least one
exact registered read-only recon action is emitted, then repeat the identical
live protocol.

## EVENT-2026-09-08-004 — Executable provider contract hardening

- Date/time: 2026-09-08
- Type: backend code fix / regression verification
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F
- Changes: executable response schema now advertises non-empty linked actions;
  system and semantic-retry prompts include a concrete action template and
  actual allowed tools; local reasoning temperature is `0.0`; deterministic
  fallback remains disabled.
- Verification: focused **26 passed**; full **403 passed, 9 warnings**;
  Python compilation passed.
- Live status: provider notebook was not modified or restarted in this step;
  live 1F remains unproven.
- Decision: backend fix verified, rating unchanged. The external provider must
  enforce the executable schema/grammar for requests with
  `require_executable_action=true` before the next live run.

## EVENT-2026-09-08-005 — Qwen provider live 1F run

- Type: live acceptance / failed gate with partial progress.
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F.
- Target: authorized local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark/`.
- Job/session: `8e517836-d585-46bb-95a4-2fc4af14f1e0` /
  `c1535270-b3cf-490f-a14c-2840ec980e2b`.
- Provider preflight: health, models, and executable JSON smoke test passed.
- AI recon: succeeded through the Qwen tunnel; model selected
  `httpx_probe` and `browser_screenshot`, both dispatched successfully.
- Durable result: 3 reasoning cycles, 4 model calls, 2 model-call timeouts,
  2 authoritative tool runs, 0 candidates, 0 validated findings.
- Failure: the later `ai_reason` cycle timed out twice at 180 seconds and
  failed closed with `all_ai_providers_failed`.
- Report: blocked/review-required, quality score `0.3333`; zero findings are
  inconclusive because analysis did not complete.
- Decision: **1F failed; rating unchanged.** Recon contract adherence is now
  live-proven; provider latency/reliability under the larger analysis prompt
  is the next blocker.

## EVENT-2026-09-08-006 — Execution Foundation lifecycle hardening

- Type: backend code fix / regression verification; no live provider or target
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1C–1F
- Changes: phase-aware adaptive reasoning leases; stream progress and explicit
  stream-to-sync negotiation; active-provider serialization and timeout
  cooldown; no blind same-provider retry after unconfirmed watchdog timeout;
  SDK retry suppression; evidence-preserving prompt compaction with a loss
  manifest; durable request/phase/progress/termination telemetry; and
  fail-closed parsing of JSON-encoded partial/failed phase results.
- Verification: focused **86 passed**; full **409 passed, 9 warnings**;
  Python compile, YAML parse, Compose config, and `git diff --check` passed.
- Live status: provider, target, Docker rebuild, and container recreation were
  not run in this checkpoint.
- Decision: implementation/regression gate passed; **Phase 1F remains
  unproven and rating unchanged**. Next action is operator recreate/restart,
  a real completion preflight, and the authorized OWASP Benchmark acceptance.

## EVENT-2026-09-08-007 — Repository organization and documentation cleanup

- Type: repository maintenance / documentation
- Scope: project layout and developer handoff; no runtime behavior change
- Changes: moved canonical project records into `docs/`; grouped generated
  stage outputs under `results/stages/` and reviewed snapshots under
  `results/final/`; moved the maintenance utility into `scripts/`; added
  folder READMEs; extended the existing root README with the current
  AI-native architecture and honest evaluation status; updated benchmark
  output paths and ignore rules; removed tracked `.DS_Store` junk.
- Verification: stale path scan clean; old root result/docs/script paths absent;
  Python compilation passed; YAML parsing passed; Compose config passed;
  `git diff --check` passed; full regression **409 passed, 9 warnings**.
- Live status: no provider or target run was performed.
- Decision: repository is easier to navigate and review; **rating unchanged**.

## EVENT-2026-09-08-008 — Reproducible Kaggle Qwen provider source

- Type: provider integration / reproducibility
- Scope: external local-model provider; no Nexus backend runtime change
- Changes: added `scripts/kaggle_qwen_provider.py` with ordered bootstrap,
  Qwen GGUF loading, dynamic executable-contract enforcement, AI-only semantic
  retries, OpenAI-compatible synchronous and SSE endpoints, smoke test, and
  heartbeat sections. The provider reads the exact capability/action contract
  embedded in Nexus requests and does not use a deterministic planner.
- Verification: Python compile and `git diff --check` passed.
- Live status: Kaggle GPU execution and Phase 1F acceptance were not run in
  this change.
- Decision: provider setup is reproducible; **rating unchanged** until the
  real provider preflight and live Phase 1F gate pass.

## EVENT-2026-09-08-009 — Phase 1F live acceptance with current Qwen provider

- Type: live acceptance / failed gate with confirmed recon progress.
- Phase/sub-phase: Phase 1 — AI-native architecture — Execution Foundation 1F.
- Target: authorized local OWASP Benchmark bridge at
  `http://host.docker.internal:8446/benchmark`.
- Session/job: `46600f4f-eb66-4747-898b-05a428eff217` /
  `0208c85b-3f6f-4f55-8956-db3a19c14ead`.
- Runtime: `autonomous`, `ai_first`, `deterministic_fallback=false`; API and
  worker healthy; target returned HTTP 302 from the backend container.
- Provider preflight: health, model listing, and executable JSON contract
  passed through the current Qwen tunnel.
- Live progress: AI recon call succeeded in about 52 seconds and selected two
  linked actions. `httpx_probe` was authoritative and succeeded; `Active Recon
  Target` was admitted but skipped because no authoritative trace matched it.
  Recon and analysis phase markers persisted successfully.
- Durable result: 3 reasoning cycles, 4 model calls, 2 authoritative tool
  runs, 2 model action traces, 0 candidates, and 0 validated findings.
- Failure: the canonical `ai_reason` cycle made two provider attempts; both
  timed out at the effective 180-second watchdog with zero output bytes and
  failed closed as `all_ai_providers_failed`. The advisory assessment then
  stopped with `no_available_capabilities` because analysis had not produced
  an executable capability set.
- Report: job terminal status `done`, structured report `blocked` /
  `review_required`, quality score `0.3333`; Markdown export returned HTTP
  200. Export success does not override a blocked report gate.
- Decision: **Phase 1F failed; rating unchanged.** Recon contract and initial
  dispatch are now live-proven. The remaining blocker is effective provider
  latency/timeout configuration and analysis-prompt inference reliability.

## EVENT-2026-09-08-010 — Explicit local model routing correction

- Type: live diagnosis / code correction.
- Scope: model registry and local provider selection.
- Evidence: job `52172b50-b291-4387-9be5-2d20bed69f35` requested
  `qwen3.8-hauhaucs`, but the durable model call was routed to OpenRouter and
  failed with `BadRequestError`; no tool run was created.
- Fix: an explicit unknown local model ID now routes to the configured local
  OpenAI-compatible endpoint when local inference is enabled. Known remote IDs
  retain their remote meaning.
- Verification: model-registry tests passed and container inspection showed the
  Qwen ID using the configured local base URL.
- Decision: routing blocker closed; rating unchanged pending live proof.

## EVENT-2026-09-08-011 — Local provider transport correction

- Type: live diagnosis / code correction.
- Scope: reasoning gateway transport selection.
- Evidence: job `91c4b25d-b5fe-417b-812e-618ac3e2a5b3` reached the local Qwen
  endpoint but forced streaming produced `RemoteProtocolError`, zero progress,
  and no tool run.
- Fix: configured local notebook endpoints are synchronous by default; SSE is
  opt-in with `NEXUS_LOCAL_LLM_STREAMING=true` only after the provider proves
  real chunk delivery.
- Verification: focused reasoning tests passed and the container used
  `transport_mode=sync` on the next run.
- Decision: transport-assumption blocker closed; rating unchanged.

## EVENT-2026-09-08-012 — Provider-side Qwen failure after sync correction

- Type: live acceptance / provider failure.
- Scope: Phase 1 — AI-native architecture — Execution Foundation 1F.
- Evidence: job `dbbc189b-7bde-4bd2-b019-920fdd64e0fb` used the configured local
  endpoint with synchronous transport and failed as `InternalServerError` after
  approximately 307.6 seconds, with zero output bytes and zero tool runs.
- Interpretation: Nexus routing and transport reached the provider; the
  provider/model did not return a usable completion for the larger reasoning
  request. This is not evidence of a clean target.
- Decision: 1F remains failed; rating unchanged.

## EVENT-2026-09-08-013 — Provider source hardening

- Type: provider integration / code verification.
- Scope: `scripts/kaggle_qwen_provider.py`.
- Changes: configurable plan-token envelope, bounded AI semantic attempts,
  bounded compatibility variants, better protocol-correction diagnostics,
  thinking-disabled structured-output preference, and effective values exposed
  through `/health`.
- Verification: Python compile, YAML parse, and diff check passed; full Nexus
  regression was **411 passed with 9 warnings**.
- Limitation: this source change is not live until the operator redeploys the
  Kaggle notebook. Rating remains unchanged.

## EVENT-2026-09-09-014 — Cache provider compatibility fallback

- Type: provider integration / code correction.
- Scope: `scripts/kaggle_qwen_provider.py` structured-output invocation.
- Evidence: Kaggle Cell 3 logged a `TypeError` for invocation variant 1/6 but
  completed the executable JSON smoke test.
- Fix: cache unsupported `chat_template_kwargs` capability once, skip that
  variant on later requests, and retain grammar/JSON structured-output
  fallbacks. The provider exposes the detected capability at `/health`.
- Verification: Python compile, YAML parse, and `git diff --check` passed.
- Limitation: not live-proven until the Kaggle runtime is restarted with the
  updated provider source; rating unchanged.

## EVENT-2026-09-13-015 — Phase 1 foundation live rerun

- Date/time: 2026-09-13
- Type: run | verification | gap
- Phase/sub-phase: Phase 1 — Execution Foundation / live acceptance 1F
- Objective: Verify the live AI-to-dispatch path after the provider and
  backend fixes, without running a cross-phase full pentest.
- Environment/target: Docker backend/worker; authorized local OWASP Benchmark
  bridge at `https://host.docker.internal:8444/benchmark/`; local Qwen provider
  through the configured endpoint.
- Exact command or endpoint: container regression; `/health/live`,
  `/health/ready`; provider `/health`, `/v1/models`, and executable completion;
  three short recon acceptance jobs.
- Change or observation: forced `httpx_probe` succeeded; unconstrained AI
  persisted a cycle but selected optional `Active Recon Target`, which was
  typed-skipped by `raw_network_disabled`; constrained AI selection persisted a
  model call, reasoning cycle, model action trace, accepted dispatch, and
  successful `httpx_probe`.
- Result: partial; AI-to-dispatch path proven for the exercised read-only case,
  full Phase 1 gate not passed.
- Evidence/artifact IDs: session
  `bdd862a6-745c-4570-868a-a501df6dee15`; job
  `1432df1c-f120-4e29-9f18-309497a55bd7`; tool run
  `run_560690e0030c483496c7d1f3e3427eba`; 411 passed, 9 warnings.
- Impact on rating: unchanged
- Remaining work: run the complete 1A–1F foundation acceptance including
  recovery, cancellation, evidence/report gate checks, and a policy-aware
  capability-selection case. Zero findings remain inconclusive.

## EVENT-2026-09-13-016 — Post-filter live attempt blocked by provider URL

- Date/time: 2026-09-13
- Type: run | bug | gap
- Phase/sub-phase: Phase 1 — Execution Foundation / live acceptance 1F
- Objective: Re-run AI recon selection after policy-aware capability filtering
  was implemented and rebuilt.
- Environment/target: Docker backend/worker; authorized local OWASP Benchmark
  bridge; configured local Qwen provider.
- Exact command or endpoint: provider `/health`, `/v1/models`, completion;
  AI-only recon acceptance job.
- Change or observation: provider host
  `6598-35-221-56-51.ngrok-free.app` returned HTTP 404 for all three preflight
  requests. The durable cycle recorded `NotFoundError`, zero output bytes,
  zero selected actions, and zero tool runs.
- Result: blocked/unproven; the new filter was not exercised live in this run.
- Evidence/artifact IDs: session `99f62b2d-bb17-4fa4-b4f2-aa44eef8af08`;
  job `bb293c04-e5ea-4f79-81dd-a71c27ebf935`;
  cycle `ai_recon_bb293c04-e5ea-4f79-81dd-a71c27ebf935`;
  411 passed, 9 warnings.
- Impact on rating: unchanged
- Remaining work: redeploy provider, update `NEXUS_LOCAL_LLM_BASE_URL`,
  recreate API/worker, pass provider preflight, and rerun AI selection.

## EVENT-2026-09-13-017 — Provider-updated policy-aware AI dispatch rerun

- Date/time: 2026-09-13
- Type: live run | verification
- Phase/sub-phase: Phase 1 — Execution Foundation / 1F bounded acceptance
- Environment/target: Docker API/worker; authorized local OWASP Benchmark bridge
  at `https://host.docker.internal:8444/benchmark/`; updated local Qwen provider
  over synchronous transport.
- Evidence: session `739ad5b0-ec51-4dd6-9aa8-43117b8521d0`; job
  `2dd940e7-197b-4f73-bdc0-b3f27717e3a2`; cycle
  `ai_recon_2dd940e7-197b-4f73-bdc0-b3f27717e3a2`; tool run
  `run_2533886dc0934364b99c8023dddbca98`; model call status `succeeded`.
- Result: provider preflight passed; AI emitted a valid executable plan,
  selected eligible `httpx_probe`, and the tool completed with HTTP 200 in
  about 7.4 seconds. No private-IP rejection, raw-network skip, or provider
  error occurred.
- Decision: changed policy-aware AI-to-dispatch path live-proven; complete
  1A–1F gate remains partial/not passed; rating unchanged. Zero findings are
  inconclusive.

## EVENT-2026-09-13-018 — Full Phase 1F acceptance failed in analysis

- Date/time: 2026-09-13
- Type: live run | failure | bug discovery
- Phase/sub-phase: Phase 1 — Execution Foundation / 1F full acceptance
- Environment/target: Docker API/worker; authorized local OWASP Benchmark
  bridge at `https://host.docker.internal:8444/benchmark/`; local Qwen
  provider; AI-only dispatch.
- Evidence: session `6ac53422-90a3-4218-9c9f-850de87f39f9`; job
  `25609f6e-8d90-4b29-8111-bee6ac5ea436`.
- Result: provider preflight passed; 22 reasoning cycles persisted (21
  succeeded, 1 cancellation-induced failure); 19 tool runs persisted (7
  succeeded, 12 cancelled). The run was safely cancelled after repeated
  rejected directory-bruteforce actions. Final job status `error`, error
  `phase execution failed: analis`; 0 candidates; 0 validated findings.
- Root causes: broad brute-force approval matching blocks the configured
  read-only directory capability; API Security Tester advertises an unbindable
  `api_url`; SSL/TLS can hide a network error inside a success result; planner
  branch termination after rejection is insufficient.
- Decision: full Phase 1F failed/not passed; cancellation error is not
  evidence of Qwen/provider instability; rating unchanged; zero findings are
  inconclusive.

## EVENT-2026-09-13-019 — Cross-layer execution audit held live testing

- Date/time: 2026-09-13
- Type: read-only audit | gate failure | bug discovery
- Phase/sub-phase: Phase 1 — Execution Foundation / 1C-1F contract audit
- Scope: planner, registry, capability descriptors, input binder, local-lab
  approval, structured runner, worker recovery, validation/evidence, and
  report gate.
- Verification: 411 tests passed with 9 existing warnings; compileall passed;
  registry audit found 103/103 tools with no registry issue. No provider or
  target was executed during this audit.
- Findings: three planner/registry name mismatches; missing required-input
  and precondition metadata for executable capabilities; legacy network/error
  strings that can become success-shaped observations; false rejection of the
  configured directory-bruteforce lab capability; repeated rejected or
  unbindable action signatures are not terminally suppressed; and
  `run_phase1` can return success after recording an exception.
- Decision: deterministic code gate passed, cross-layer gate failed, live 1F
  held, rating unchanged. Zero findings remain inconclusive.

## EVENT-2026-09-13-020 — Six execution-foundation gaps fixed and regression passed

- Date/time: 2026-09-13
- Type: code change | regression verification
- Phase/sub-phase: Phase 1 — Execution Foundation / 1C-1F contract layer
- Scope: planner and registry vocabulary, model capability input contracts,
  structured legacy failures, local-lab approval classification, action-loop
  suppression, and Phase 1 failure propagation.
- Verification: focused suite **85 passed**; full suite **424 passed** with 9
  existing report-export deprecation warnings; compileall, Compose, YAML,
  `git diff --check`, and registry audit passed. Registry 103/103 with 0
  issues; synthetic capability audit found 0 unbound required inputs.
- Runtime: API/worker images rebuilt and recreated healthy. No provider or
  target execution occurred.
- Result: code/contract gate passed; live 1F remains not proven; rating
  unchanged. Zero findings remain inconclusive.

## EVENT-2026-09-13-021 — Live Phase 1F acceptance failed closed

- Date/time: 2026-09-13
- Type: live run | failure | evidence capture
- Phase/sub-phase: Phase 1 — Execution Foundation / 1F full acceptance
- Environment/target: Docker API/worker; authorized local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark/` via a temporary host-local
  bridge; configured local Qwen provider; AI-only dispatch.
- Evidence: session `a88adce6-1fcd-4c38-bd28-35c1214ffe78`; job
  `3e3c5221-bf35-43a7-9ab2-acf0eece32e6`.
- Result: 49 reasoning cycles (48 succeeded, 1 failed with
  `all_ai_providers_failed`); 57 tool runs (54 succeeded, 3 failed); 15
  candidates, all `inconclusive`; 0 validated findings. Job ended `error`
  because canonical phase `analis` returned `partial`.
- Report gate: quality `0.3333`, claim grounding `0.0`, validated evidence
  rate `0.0`, redaction passed; export rejected with `409 report_not_ready`.
- Observed tool behavior: real browser/recon and injection-analysis actions
  executed. SSL/TLS analyzer failed three times because the selected target
  surface was an HTTP bridge; failures were persisted as typed failures.
- Provider diagnostic: after the job, `/v1/models` and an executable AI
  completion both returned `200`; the low-level cause of the failed cycle was
  not persisted beyond `all_ai_providers_failed`.
- Integrity gaps: execution trace still showed only recon with zero cycles or
  actions; 48 evidence gaps stayed open; candidate evidence/validation links
  were not promoted to top-level fields.
- Decision: Phase 1F failed/not passed; rating unchanged. Zero findings are
  inconclusive and do not indicate target cleanliness.

## 2026-09-13 — execution-foundation code gate

- Type: code gate | regression | evidence capture
- Phase/sub-phase: Phase 1 — Execution Foundation / 1A–1F readiness
- Scope: six audited execution-foundation gaps plus trace, evidence/validation,
  TLS-applicability, and report/export integrity defects from the prior live
  run.
- Changes: canonical planner/registry naming; bindable capability contracts;
  typed legacy failures; precise local-lab approval; repeated-rejection
  terminal handling; explicit phase failure propagation; durable trace
  projection; candidate/evidence/validation readback; typed TLS skips and
  failures; and report artifact/export gates.
- Verification: focused suite **80 passed**; full regression **452 passed**
  in an isolated 4 GB runner; 9 existing `fpdf2` deprecation warnings. Source
  compile, Compose config, and `git diff --check` passed.
- Runtime verification: backend and worker images rebuilt/recreated and
  healthy; `/health/live` and `/health/ready` returned `200`; readiness checks
  for config, Supabase, durable schema, and Phase-1 acceptance schema were
  `ok`.
- Resource note: the 1 GB service test runner exited `137` during the full
  suite; the isolated 4 GB runner completed the same suite. No provider or
  target was run during this gate.
- Decision: code gate passed; Phase 1F live acceptance and rating remain
  unchanged.

## EVENT-2026-09-13-022 — Current Qwen live Phase 1F rerun

- Date/time: 2026-09-13
- Type: live run | evidence capture | execution-foundation acceptance
- Phase/sub-phase: Phase 1 — Execution Foundation / 1F full acceptance
- Environment/target: Docker API/worker; authorized local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark/` via a temporary HTTP bridge;
  configured local Qwen/HauhauCS provider; synchronous AI-only dispatch;
  deterministic fallback disabled.
- Evidence: session `4915176c-b445-4e84-bd0d-435677b59364`; job
  `893224e2-5533-4bde-ae2f-9d1835a28775`; job `done`, `Complete`.
- Runtime: `2522.236908` seconds; `13` reasoning cycles, `13` model calls,
  `13` reasoning model calls, all succeeded; `27` model-action traces and `27`
  actions; dispatch `17 completed`, `2 accepted`, `8 blocked`.
- Tool evidence: `28` durable tool-runs, all succeeded; HTTPX `1`, browser
  surface `11`, SQLi `7`, LFI/RFI `7`, and two phase-marker rows. Target
  preflight HTTP `200`; `private_ip_rejected=0`; job error count `0`.
- Persistence evidence: execution trace `complete` with no integrity/query
  errors; candidate projection `ok`; `28` observations; `12` open evidence
  gaps; `0` candidates and `0` validation runs.
- Report evidence: artifact `complete`, status `review_required`, quality
  `0.3333`, claim grounding `0.0`, validated evidence rate `0.0`, redaction
  passed; report and markdown export both HTTP `200`.
- Interpretation: live execution contracts are proven on the exercised path,
  but the complete 1F gate is **not proven** because no candidate was produced
  and the candidate-to-validation path was not exercised. Zero findings are
  inconclusive and do not indicate a clean Benchmark; rating unchanged.
- Cleanup: temporary bridge stopped after evidence capture; the pre-existing
  Benchmark container was not modified.

## EVENT-2026-09-13-023 — Zero-candidate post-run diagnosis

- Type: post-run diagnosis | recon/actionability gap
- Related session/job: `4915176c-b445-4e84-bd0d-435677b59364` /
  `893224e2-5533-4bde-ae2f-9d1835a28775`
- Evidence: raw Benchmark index HTTP `200`, 2058 bytes, 11 category anchors;
  first browser extraction 11 links; category-page extractions 59–100 links.
- Observed failure mode: planner retained generic `h1` and repeated root-level
  SQLi/LFI/RFI actions instead of creating testcase-specific hypotheses and
  endpoint/parameter bindings. Later root observations returned 0 links,
  showing a recon reproducibility/actionability inconsistency.
- Tool interpretation: SQLi `SAFE`; LFI empty; RFI `200` remote-canary warnings
  had no remote-content/OOB proof; XSS/CSRF and command injection were not
  dispatched through the available approval/precondition path. Final command
  injection rejection: `capability requires explicit approval`.
- Decision: zero candidates are explained by missing Benchmark testcase
  traversal and recon-to-hypothesis/action closure, compounded by repetitive
  low-information AI choices. Candidate projection remained `ok`; zero
  findings are inconclusive and rating unchanged.

## EVENT-2026-09-14-024 — Coverage handoff code gate

- Type: code gate | execution-foundation hardening | regression evidence
- Phase/sub-phase: Phase 1 — Execution Foundation / recon-to-action handoff
- Root cause addressed: persisted recon surface was not represented as durable
  actionable work, so the planner could repeat generic root-level scans without
  accounting for discovered testcase/endpoint coverage.
- Implementation: target-scoped `CoverageWorkQueue`; recovery from endpoint,
  coverage, request-template, attack-surface, browser, and nested-locator
  evidence; exact AI `endpoint_ref` contract; controller-side queue ID and
  lifecycle persistence; retry/requeue/blocked/terminal accounting; provider
  contract/smoke synchronization.
- Verification: focused **70 passed**; full regression **461 passed** with 9
  existing `fpdf2` deprecation warnings; compileall, Compose config, and
  `git diff --check` passed; API and worker images built.
- Live boundary: provider and target were not started. Code gate passed, but
  Phase 1F live acceptance remains pending and rating unchanged.
- Limit: this does not establish vulnerability recall, validated findings,
  authenticated/business-logic coverage, exploitation/impact, or hidden-label
  accuracy.

## EVENT-2026-09-14-025 — Direct Benchmark Phase 1F live rerun

- Type: live run | evidence capture | execution-foundation acceptance
- Provider preflight: configured local provider `/models` returned HTTP `200`.
- Target preflight: configured `8446` HTTP bridge was unavailable; the running
  authorized Benchmark container returned HTTP `200` at allowlisted direct
  `https://host.docker.internal:8444/benchmark/` from host and API container.
- Procedure correction: job `0d7ac8c0-07ea-4628-814c-e796b8abbd03` failed closed
  with `DITOLAK SCOPE: Session scope context not found`; it was not counted as
  the acceptance. A new authorized session was created with an exact host
  allow rule and `authorization_confirmed=true`.
- Evidence: session `29bed80a-8700-4d6f-bf85-66639fa4d50d`; job
  `7ed4dca7-7770-4995-bc7a-7834d34d094a`; `full` preset; autopilot;
  deterministic fallback disabled.
- Result: job `error`; duration `47.698725` seconds; canonical recon
  `partial`; `3` structured tool failures; analysis/validation not started.
- AI evidence: `1` durable cycle, `1` successful model call, `1` valid action
  trace; AI selected `SSL/TLS Analyzer`.
- Tool evidence: three retries of the legacy TLS analyzer failed with
  `[Errno 101] Network is unreachable`. Candidate projection was `ok`; `0`
  candidates and `0` validation runs.
- Report evidence: artifact `complete`, `review_required`, quality `0.3333`,
  grounding `0.0`; no finding claim is asserted.
- Diagnosis: `analyze_ssl_tls` uses raw `socket.create_connection` to port
  `443` and cannot address the Benchmark's explicit port `8444`; the provider
  itself was reachable. The failure is a code/tool transport mismatch and
  fail-closed recon behavior, not evidence that the target is clean.
- Decision: Phase 1F remains **not passed**; rating unchanged. Next action is
  a code fix for port-aware local TLS or policy filtering of that legacy tool,
  followed by a fresh equivalent live acceptance.

## EVENT-2026-09-14-026 — Execution outcome reduction code gate

- Type: code gate | execution-foundation status semantics and acceptance
  durability.
- Changes: pure tool/phase/job/acceptance reducer; optional failures retained
  as `completed_with_gaps`; hard integrity/provider failures remain fail-closed;
  explicit target/tool/session recovery lineage; worker-repository acceptance
  persistence; partial workflow-action finalization; coverage/evidence/report
  gates retained.
- Verification: focused **43 passed**; full regression **493 passed**; 9
  existing `fpdf2` deprecation warnings; compileall, YAML, Compose config,
  `git diff --check`, and API/worker Docker builds passed.
- Live boundary: no provider or target run. Phase 1F remains pending live
  acceptance and rating unchanged.
- Interpretation: code and regression evidence are green, but this is not
  vulnerability-detection or recall evidence. A live run must still report
  candidates, validation rows, evidence grounding, queue closure, and review
  status separately.

## EVENT-2026-09-14-027 — Full Phase 1F live acceptance on direct Benchmark

- Type: live run | authorized local-lab acceptance | AI-only
- Session/job: `406cad07-bc26-499b-a419-86b07b5bc3f6` /
  `2c448c64-d685-4ffc-8383-4e76b122f087`
- Target: `https://host.docker.internal:8444/benchmark/`; the `8446` bridge
  was unavailable, and the direct HTTPS container endpoint returned `200`.
- Preflight: API, worker, target, provider `/models`, and provider completion
  all passed; `private_ip_rejected=0`; deterministic fallback was disabled.
- Durable execution: 15 successful reasoning cycles/model calls, 16 action
  traces, 13 successful tool-runs, zero hard tool errors, and complete trace
  projection.
- Tool path: HTTP probe, TLS analyzer, eight browser surface extractions, and
  API tester on a concrete Benchmark testcase. Twelve later command-injection
  proposals were blocked because the capability required explicit approval.
- Findings: 3 candidates, all `inconclusive`; 3 validation rows were present,
  but canonical validation was false for all and validated findings were `0`.
- Acceptance: `fail`; job `partial`. Coverage queue: 270 total, 1 completed,
  269 queued/unresolved. Recovery fixture/link was not exercised. Fifteen
  non-blocking evidence-link gaps remained open. Report: `review_required`,
  quality `0.3333`, claim grounding `0.0`, validated evidence rate `0.0`.
- Readback issue: the generic coverage endpoint showed 164 tested rows while
  the acceptance queue reported 269 unresolved items; this accounting
  mismatch is now a separate execution-foundation bug.
- Interpretation: this run proves the provider and AI execution path are no
  longer the primary blocker, and it is materially better than prior
  zero-candidate/transport-failure runs. It still does not prove coverage
  closure, validated vulnerability evidence, or a clean target.
- Decision: Phase 1F not passed; rating unchanged.

## EVENT-2026-09-15-028 — Execution-foundation blocker closure code gate

- Type: code gate | no live execution by explicit operator instruction.
- Fixed queue accounting so `inconclusive` is not double-counted and
  `unaccounted` means only queued/requeue/in-progress work; failed or blocked
  work remains unresolved acceptance debt but is already accounted for.
- Added durable pre-dispatch rejection diagnostics and runtime AI feedback for
  coverage handoff, admission, precondition, tool resolution, and input
  binding failures. No rejection is represented as a fabricated tool-run.
- Added one bounded AI replan after a new rejection and immediate stop on a
  repeated identical terminal suppression in the same evidence state.
- Changed the recovery acceptance check to be not-applicable when no retryable
  failure occurred; explicit recovery lineage remains required whenever one
  does occur.
- Verification: 73 targeted tests passed; 497 full-regression tests passed;
  9 existing `fpdf2` deprecation warnings; compile, YAML, Compose config,
  API/worker Docker build, and diff checks passed.
- Decision: code gate verified; Phase 1F live acceptance not run and rating
  unchanged. The next live run must still prove queue closure and canonical
  evidence/validation behavior.

## EVENT-2026-09-15-029 — Phase 1F live acceptance attempt after blocker closure

- Type: authorized local-lab live run | AI-first | deterministic fallback off.
- Session/job: `b93cdbda-3fc7-4a52-b63d-74d459687ca2` /
  `267aba7e-2270-4566-bfc6-4717ec7d8391`.
- Target: direct Benchmark `https://host.docker.internal:8444/benchmark/`
  because the configured `8446` bridge was unavailable; direct health was HTTP
  `200`.
- AI telemetry: `47` reasoning cycles and model calls, `46` model-action traces,
  and `46` dispatch outcomes. Provider calls were durable and trace integrity
  was complete.
- Tool telemetry: `47` tool runs; `1` phase narrative succeeded and `46`
  real/selected tool runs failed with `private_ip_rejected`. No tool produced
  vulnerability evidence.
- Finding telemetry: `0` candidates, validation runs, validation checks,
  validation traces, or acceptance events; `1` observation was only the recon
  phase narrative. Zero findings remain inconclusive.
- Control action: the job was cancelled after the same non-retryable policy
  rejection repeated across the AI loop. The cancellation prevented a runaway
  120-minute run; it is not a Phase 1F pass.
- Diagnosis: local-lab authorization is still not reaching the safety-kernel
  decision used by actual tools (`local_lab_bounds_applied=false`). AI
  participation and persistence are working, but execution cannot reach the
  target through the tool boundary. The loop also needs a terminal stop for
  repeated runner-level non-retryable failures.
- Decision: Phase 1F not passed; rating unchanged. Report/export correctly
  remained unavailable because the job was cancelled.

## EVENT-2026-09-15-030 — P0 scope-propagation unification code gate

- Type: code gate | no live execution; Docker image built, containers not recreated.
- Root causes addressed from EVENT-029: split lab-authorization definitions
  (loose preapproval vs strict kernel/recon), dead caller-side `allow_private`
  flag ignored by the kernel, TS/Python local-hostname mismatch, false
  successful `phase:recon` narrative, and no fast stop for repeated terminal
  policy/scope failures.
- Implementation (P0-1 to P0-5):
  - `core/authorized_lab_mode.py`: new `is_local_lab_scope()` (hostname +
    session rule, no yaml) and `is_authorized_lab_target()` (scope + yaml
    allowlist); `issue_preapproval` now requires the explicit session rule
    and fails closed with an actionable reason.
  - `core/recon_orchestrator.py`: `_explicit_local_lab_scope` delegates to
    the shared `is_local_lab_scope` definition.
  - `core/structured_runner.py`, `tools/playwright_tools.py`: removed the
    dead caller-side `allow_private` computation; the kernel reads the
    session rule itself (anti-SSRF preserved).
  - `frontend-pentest/app/page.tsx`: `isLocalLabTarget` now also matches
    `.local/.test/.internal/.invalid` like the backend.
  - `core/session_store.py`: `create()` rejects a local target whose rules
    lack `allow_private:true` with a 400-level explicit message (fail-fast).
  - `api.py`: `_ingest_phase_result` inherits the authoritative phase status;
    a failed tool phase can no longer persist as a successful narrative.
  - `core/autonomous_web_pentest.py`: consecutive terminal policy/scope
    failure counter (threshold 5, configurable
    `terminal_failure_stop_threshold`), `terminal_failure_stop` event, and
    idle counter resets only on success.
- Verification: focused scope/lab/recon/session suites green; full regression
  **500 passed, 0 failed** (497 prior + 3 new), 9 existing `fpdf2`
  deprecation warnings; `git diff --check` clean; YAML parse passed; Docker
  image `nexus-p0-verify` built successfully.
- Tests added/updated: `test_authorized_lab_mode.py` (explicit-rule fixture
  + missing opt-in case), `test_structured_runner_scope.py` (real-kernel
  enforcement + Docker DNS mock + no-rule rejection),
  `test_browser_screenshot_resilience.py` (no caller flag assertion),
  `test_autonomous_web_pentest.py` (distinct-tool terminal stop +
  streak-reset-on-success).
- Decision: code gate verified; Phase 1F live acceptance not run and rating
  unchanged. The next live run must use a fresh session with the explicit
  lab rule and prove zero `private_ip_rejected`, queue closure, canonical
  evidence/validation, and report readiness.

## EVENT-2026-09-15-031 — P1 hardening code gate (transport/TLS/preflight/E2E)

- Type: code gate | no live execution; Docker image built, containers not recreated.
- P1-6 transport audit: full `tools/` + `engines/` audit (56 files) found
  **0 raw egress** — every `requests.Session()` resolves to `GuardedSession`,
  every `subprocess` goes through `guarded_subprocess`, `verify=False` flows
  into `GuardedHttpClient` (strict except exact lab origin). Fixed 3
  facade-gap call sites to the canonical DNS facade: `shodan_censys_tools`
  (shodan + censys resolve) and `auth_recon_tools` (ASN mapper resolve +
  reverse DNS) now use `guarded_dns.resolver`; added `gethostbyname_ex` to
  `GuardedResolver`. New AST regression gate
  `test_tools_use_only_guarded_transport` fails on any future raw
  `requests/socket/subprocess/httpx` import in tools/engines.
- P1-7 TLS/port honesty: `analyze_ssl_tls` was already port-aware via
  `create_tls_connection` (verified, no change needed); `scan_port` now
  reports `raw_network_gated:<port>` instead of fake closed, and
  `recon_target` surfaces the gated list in its report instead of "all
  closed".
- P1-8 provider preflight: new `describe_model_routing()` in
  `core/model_registry.py` resolves where a request would actually go
  (local/tokenhub/openrouter/unresolved); `_model_plan` attaches it to the
  model context and emits a `model_routing_unresolved` adaptation event at
  cycle 1 when routing falls through to an unrequested provider, so a
  missing local env var is visible in minute 1 instead of burning remote
  credit silently.
- P1-9 live-like lab E2E: new `tests/test_local_lab_scope_end_to_end.py`
  spins an ephemeral 127.0.0.1 HTTP fixture and runs a REAL
  `StructuredToolRunner.execute` + REAL `SafetyKernel` + REAL recon mission
  gates — explicit rule succeeds with bounds applied, missing rule fails
  closed with typed rejection and bounds not applied, plus recon plan and
  helper-agreement checks.
- Verification: full regression **506 passed, 0 failed** (500 prior + 5 new
  E2E + 1 AST gate), 9 existing `fpdf2` warnings; `git diff --check` clean;
  Docker image `nexus-p1-verify` built successfully.
- Decision: code gate verified; Phase 1F live acceptance not run and rating
  unchanged. P0+P1 code work is complete from the audit; the next step is
  the live 1F run per the handoff checklist.

## EVENT-2026-09-15-032 — P2 gate-realism code gate (volume-proof + queue-closure)

- Type: code gate | no live execution; Docker image built, containers not recreated.
- P2-10 volume-proof: `_phase1_acceptance_inputs` in `api.py` no longer
  certifies volume as execution. `dynamic_execution_proven` now requires
  session information gain (observations, evidence links, candidate
  evidence, or accounted queue) AND per-phase real work (>=2 successful
  executions with distinct tool runs, >=2 tools or evidence-bearing
  action). Proven by simulation: the 47-cycle zero-progress shape
  (volume true, gain false) => not proven; a healthy 13-action/3-tool run
  with evidence => proven. Evaluator signature untouched; existing
  evaluator tests green.
- P2-11 queue-closure realism: measured `from_state` output — 8-endpoint
  bounded lab yields ~35 items (feasible in ~23 cycles), 100-endpoint
  unbounded yields ~300 (impossible in 120 min). P0 bounds are necessary
  and now enforced by P0-1. Gate `coverage_work_queue_accounted` now treats
  `failed`/`blocked` as accounted-for debt (attempted + typed) instead of
  permanent closure blockers; `runnable`/`in_progress`/`inconclusive`/
  `unaccounted` must still reach zero. A single flaky probe can no longer
  fail closure forever; the separate `required_tools_no_failed_runs` gate
  still fails real tool failures. New tests: closure passes with
  failed/blocked accounted, fails with runnable remaining.
- Verification: full regression **508 passed, 0 failed** (506 prior + 2 new
  closure tests), 9 existing `fpdf2` warnings; `git diff --check` clean;
  Docker image `nexus-p2-verify` built successfully.
- Decision: code gate verified; Phase 1F live acceptance not run and rating
  unchanged. P0+P1+P2 audit code work is complete; the next step is the
  live 1F run per the handoff checklist.

## EVENT-2026-09-15-033 — Contract-ceiling crash fix (search_depth family)

- Type: post-live bugfix | live run `de7d94cd` (session `8a0cb482`) evidence.
- Live outcome that exposed it: 101 cycles / 102 tool runs, zero
  `private_ip_rejected`, 197 candidates, 476 validation runs, integrity
  complete — then job `error` on `ReasoningBranchV1.search_depth
  Input should be <= 100 (input_value=101)`. P0/P1/P2 held in live; this is
  a new long-run ceiling bug that only appears past cycle 100.
- Root cause: `_build_model_reasoning_result` set
  `search_depth=max(1, cycle_number)` — branch depth tracked the cycle
  counter unbounded against the `le=100` contract. Cycle branch also
  propagated the raw max. Same unclamped pattern found in
  `attempt_number`/`fallback_index`/`latency_ms` (gateway calls), wild model
  scores persisted without clamp, `max_cycles=0` sentinel vs `ge=1` check,
  and uncapped in-memory telemetry lists (`cycle_summaries`,
  `adaptation_events`, `runtime_blocked_actions`, traces).
- Fix: clamp branch/cycle depth to 100; clamp attempt/fallback/latency and
  model scores; exclude the `max_cycles=0` auto sentinel from the readback
  check; cap telemetry lists (500) and runtime feedback (200).
- Live bound: `autonomous_web_pentest.max_cycles` null -> 40,
  `mission_timeout_seconds` auto -> 2700s, explicit
  `terminal_failure_stop_threshold: 5` in config so acceptance runs finish
  into report/acceptance instead of exploring past internal ceilings.
- Verification: full regression **511 passed, 0 failed** (508 prior + 3 new
  clamp tests), 9 existing `fpdf2` warnings; `git diff --check` clean; YAML
  parse passed; `docker compose config` clean; Docker image
  `nexus-p1fix-verify` built successfully.
- Decision: code gate verified; Phase 1F live acceptance not run and rating
  unchanged. Next is a fresh bounded live 1F rerun.

## EVENT-2026-09-15-034 — Phase 1F LIVE PASS (codex run, independently verified)

- Type: authorized local-lab live acceptance | full preset | AI-first.
- Session/job: `3dca1c21-4134-4342-8f74-121c46221046` /
  `cfad0931-88d0-4be1-8db7-9c7ef2b4c395`.
- Target: direct Benchmark `https://host.docker.internal:8444/benchmark/`.
- Verification method: independent Supabase readback by second operator
  (this session), not the runner's own summary. Job row `succeeded`,
  attempt `succeeded` under `worker_d4db8313b1b7`, `result_ref` =
  `/app/reports/3dca1c21-4134-4342-8f74-121c46221046_cfad0931.md`.
- Durable telemetry (queried, not claimed): 43 tool runs, all `succeeded`,
  zero error codes (no `private_ip_rejected`); 42 reasoning cycles, 42
  model calls, 41 action traces, 41 actions; 90 observations; 6 candidates
  all `inconclusive`; 94 validation runs via candidate linkage all
  `inconclusive` (53 `unsupported`, 16 `auth.session_oauth.v2`, 12
  `idor.tenant_isolation.v2`, 12 `authorization_differential`, 1
  `misconfiguration.exposure.v2`); persisted queue 3/3 `completed`;
  1 report narrative row; local report artifact present and gitignored.
- Acceptance: 1 durable `phase1_acceptance_evaluated` event, status
  **pass**, gate 1F — all 16 checks PASS (`preflight_ready`,
  `no_private_ip_rejection`, `required_tools_no_failed_runs`,
  `scheduled_tools_no_partial_runs`, `skip_diagnostics_typed`,
  `retry_recovery_durable` (N/A, no retryable failure),
  `ai_cycles_durable`, `ai_calls_durable`,
  `model_action_traces_durable`, `model_dispatch_outcomes_durable`,
  `dynamic_execution_proven`, `coverage_work_queue_accounted` (3/3,
  `coverage_complete: true`), `validation_persistence_clean`,
  `validated_candidates_have_evidence` (vacuous, zero validated),
  `report_ready_and_grounded` (via empty-no-finding artifact path),
  `legacy_provider_path_clean`). Preflight all true.
- Scope honesty: only 4 tools exercised
  (`httpx_probe` x2, `API Security Tester` x18,
  `access_control_scanner` x4, `XSS & CSRF Detector` x17) and a 3-item
  queue. This passes the execution foundation on a narrow surface; it does
  not prove recon breadth, validation depth, exploit/impact, or report
  quality — those belong to Phases 2–6.
- Report note: artifact `complete` but quality `review_required`,
  score `0.3333`, grounding `0.0`, 0 validated. That is the expected
  no-finding artifact, not a senior-review pass.
- Decision: **Phase 1 Execution Foundation PASSED** (first live 1F pass).
  Capability scores unchanged — a foundation pass does not raise
  vulnerability/exploit/report ratings; those require Phases 2–7 evidence.

## EVENT-2026-09-15-035 — PentAGI architecture study (vxcontrol/pentagi)

- Type: external study | no code changes; 2 deep-read subagents over a
  shallow clone (Go backend, not README-only).
- Source: `https://github.com/vxcontrol/pentagi` — autonomous pentest agent
  (`Flow > Task > Subtask > ReAct loop`), one sandbox container per flow,
  10+ LLM providers, 2-layer memory (pgvector + Graphiti temporal graph),
  3-signal observability (OTel + Jaeger + Langfuse), 3 test harnesses
  (ctester/ftester/etester).
- Lessons mapped for Nexus (by value): per-role tool executors (vs 103
  tools global); plan-delta patches (vs full replan); 2-layer memory with
  `successful_tools` query; full loop guards (repeat-detector, mentor,
  reflector, per-role hard limits, per-turn summarizer); per-role model
  split (cheap planner + strong executor); prompt engineering (XML
  delimiters, mandatory closing tool, memory-first, dual-channel,
  summarization awareness); per-agent testing (Unsupported vs Failed,
  single-function live harness, embedder tests); status back-propagation
  with cancel-to-waiting.
- Explicitly NOT adopted as-is: DinD socket-mount without proxy, rejected
  no-new-privileges, GraphQL complexity.
- Roadmap mapping: executor-per-role + guards + model-split -> Phase 2;
  memory layers -> Phase 3; prompt hardening -> gateway now; per-agent
  testing -> Phase 7.
- Decision: study recorded; no score change. Phase 2 scoping next.

## EVENT-2026-09-16-036 — Phase 2 AI-native architecture code gate

- Type: code implementation and regression verification; no provider, target,
  or live job started.
- Scope: P2-A through P2-G from `docs/phase2_plan_rata_kanan.md`, including
  role-aware routing, dynamic budgets, typed context/proof wiring, adaptive
  loop controls, fixed-order reasoning envelope, and registry/harness tests.
- Accuracy hardening: XPath/LDAP/NoSQL use dedicated validation policies;
  request/response family signals are required, so title/summary text alone
  cannot promote evidence. Full collection also caught a missing `Any` import,
  which was fixed before the final run.
- Verification: **560 passed, 9 existing warnings**; focused Phase 2 tests
  **17 passed**; compile, YAML, Compose config, and `git diff --check` passed.
- Boundary: Docker builds for `pentest-ai-backend` and `nexus-worker` passed
  after the local daemon became available. Phase 2 live acceptance is not
  proven; rating unchanged.

## EVENT-2026-09-16-037 — Phase 2 runtime preflight after recreate

- `pentest-ai-backend` and `nexus-worker` were recreated from the verified
  images and reached `healthy` with restart count 0.
- `/health/live` returned 200; `/health/ready` returned 200 with config,
  Supabase, durable schema, and Phase 1 acceptance schema all `ok`.
- No provider, target, or live job was started. Phase 2 live acceptance and
  rating remain unchanged.

## EVENT-2026-09-16-038 — Phase 2 focused regression rerun

- Command: `pytest -q tests/test_phase2_injection_validation.py
  tests/test_phase2_proof_pipeline.py tests/test_phase2_runtime_metadata.py
  tests/test_phase2_scan_patterns.py`.
- Result: **30 passed in 2.20s**. This was a test-only rerun; no provider,
  target, or live job started. Phase 2 live status and rating unchanged.

## EVENT-2026-09-16-039 — Phase 2 portable audit scaffold prepared

- Created `docs/audits/phase2/` with `AUDIT_PACKET.md`, `result.json`,
  `environment.json`, `commands.txt`, `evidence_manifest.json`, and
  `checksums.sha256.template`.
- All machine-readable templates parse successfully. They are marked
  `TEMPLATE_NOT_EVIDENCE`; no live result or rating was created.

## EVENT-2026-09-16-040 — Google Colab local-provider port prepared

- Added `scripts/colab_qwen_provider.py`, a four-cell Colab version of the
  proven Qwen/HauhauCS provider flow: Colab secrets, CUDA llama.cpp setup,
  cached GGUF loading, synchronous OpenAI-compatible API, ngrok, strict
  dynamic Nexus contract smoke test, and heartbeat.
- Added the missing `diskcache`, Jinja, and typing-extension bootstrap before
  loading llama.cpp; the CUDA wheel is installed without re-resolving the
  surrounding Colab environment.
- Colab-specific differences are limited to `google.colab.userdata`,
  `/content/nexus-hf-cache`, and flexible GPU detection. The provider remains
  synchronous and AI-only; no deterministic fallback or live target was run.
- Static verification: Python compile, four-cell marker/contract checks, and
  `git diff --check` passed. A one-T4 Colab runtime is not equivalent to
  Kaggle two-T4 capacity for the roughly 18 GB Q4 27B model.

## EVENT-2026-09-16-041 — Phase 2 punch-list closure (10 audit deviations fixed)

- Type: code fixes for the 10 deviations found auditing codex Phase 2 work
  against `docs/PHASE2_PLAN_RATA_KANAN.md`; no live execution in this pass.
- F1 surface restore: `naabu_scan` back in `recon_selector`;
  `log_injection_scanner` + `csv_injection_scanner` back in `vuln_planner`;
  denied-list back to the 26 planned tools. Root fix: `_infer` in
  `core/tool_registry.py` no longer marks log/csv scanners
  `requires_cleanup` (read-only reflectors, approval-controlled path kept).
- F2 validator alive: `_current_safe_input_names` no longer blanks
  `validator_assist` (10 inspectors bindable) or `refiner` (shares planner
  surface for repair vocabulary).
- F3 admit closed: stamped resolvable roles gated; stamped-unresolvable
  denied loudly; legacy `ActionProposal` + legacy `reasoning` stamp keep
  the historical path; any other unstamped model proposal is bounded to
  the vuln_planner surface (canonical alias resolution).
- F4 oob_policy wired: `test_blind_ssrf/log4j/oob_rce` accept
  `insertion_points` via `resolve_points` within the family budget.
- F5 YAML restored: `attack_policy:` + `scan_policy:` blocks plus
  `human_recon.ajax_max_events: 20` in `config/pentest_config.yaml`;
  `waf_testing` duplicate keys removed; both blocks load-verified.
- F6 policy budgets live: `graphql_tester` destructive/injection gates now
  OR the attack policy (`dos`/`injection` categories) with lab mode;
  `param_discovery_get` wordlist truncated by policy budget.
- F7 reflector AI-backed: `_call_reflector` invokes
  `build_chat_llm(role="reflector")` (temp 0.2, 1500 chars) with
  deterministic fallback offline; `ai_backed` flag in the event.
- F8 gateway: `reasoning_role` emitted in XML `phase_contract`;
  vulnerability_analysis fewshots teach exact `endpoint_ref` copy and
  origin-URL rejection; semantic retry attempt >=2 uses the minimal
  1-hypothesis/1-action repair variant.
- F9 tests: new `tests/test_reasoning_roles.py` (6 tests: registry names,
  alias leak, empty roles, cleanup leak, cross-role reject, validator clean).
- F10 matrix scope corrected: the credential-free matrix only knows
  mentor/summarizer/reflector harness roles, so the `_model_plan`
  cross-check applies solely to those; loop roles stay governed by
  `describe_model_routing` + allowlist (fixes 17-test breakage from an
  over-broad check).
- Verification: full regression **566 passed, 0 failed** (560 prior + 6 new
  role tests), 9 existing `fpdf2` warnings; `git diff --check` clean; YAML
  parse (all three configs + scorecard) passed.
- Decision: code gate verified; Phase 2 live acceptance not run and rating
  unchanged. Remaining punch-list notes (selector vocab, delta, anonymous
  control, G4 names) are non-blocking polish for later passes.
