# Nexus Upgrade Ledger

Ledger ini adalah catatan append-only untuk perubahan Nexus. Tujuannya menjaga
konteks antar sesi dan mencegah rating berubah hanya karena code bertambah.

## Aturan pencatatan

Setiap upgrade wajib mencatat:

- ID dan tanggal;
- gap/hipotesis yang ditargetkan;
- file atau komponen yang diubah;
- behavior yang diharapkan berubah;
- risiko/regresi;
- command dan environment test;
- hasil aktual dan evidence ID bila tersedia;
- status `implemented`, `tested`, `live-tested`, atau `proven`;
- hal yang belum terbukti;
- keputusan rating: `unchanged`, `increased`, `decreased`, atau `unproven`.

`proven` hanya boleh dipakai jika exit criteria dan test yang relevan benar-benar
lulus. Test unit/contract tidak membuktikan recall vulnerability di live lab.

## Baseline snapshot — Phase 0

**ID:** `BASELINE-2026-08-31`

**Tujuan:** membekukan titik awal sebelum perubahan arsitektur AI-native dan
menetapkan aturan pengukuran yang tidak bergantung pada ingatan percakapan.

**Source snapshot:**

- HEAD commit: `ab377a12` (`upgrade`)
- working tree: dirty; perubahan terdahulu belum dibuat clean checkpoint
- runtime: Docker Compose di macOS
- deployment mode: `shadow`
- detection depth: `strict`
- autonomous web pentest: enabled, read-only auto-run, bounded
- local model: configured by environment but live availability tidak terbukti
  pada full run terakhir karena provider remote offline

**Evidence yang sudah ada:**

- API, worker, dan frontend terakhir terverifikasi healthy;
- live matrix: 5 profile, 4 configured, 4 reachable, 4 surface-ready;
- full live run terakhir: 51 structured tool runs, 0 hard execution errors,
  4 partial runs;
- candidate findings pada run tersebut: 4, semuanya time-based SQLi;
- validated findings pada run tersebut: 0;
- seluruh 4 candidate: `inconclusive`;
- regression terarah sebelumnya: 82 passed, 1 deselected;
- test source suite terbaru wajib dijalankan ulang setelah baseline file ini
  selesai dan hasil aktualnya dicatat di scorecard.

**Baseline score:**

| Area | Score | Status | Alasan |
|---|---:|---|---|
| Safety/execution | 7/10 | evidenced | Scope, bounded execution, health, dan structured runner berjalan |
| Recon breadth | 6/10 | partially evidenced | Banyak lane berjalan, tetapi sebagian capability memang gated |
| Recon actionability | 4/10 | unproven | Data belum konsisten menjadi hypothesis/input spesifik |
| Vulnerability analysis | 3/10 | evidenced limitation | Candidate sedikit dan seluruhnya inconclusive; AI belum di main loop |
| Exploitation/impact proof | N/R | unproven | Belum ada live end-to-end proof yang cukup |
| Final report quality | N/R | unproven | Plumbing tersedia, kualitas senior-review belum dibenchmark live |
| Overall autonomous web pentest | 4/10 | provisional | Fondasi ada, AI-native control loop belum terbukti |

N/R berarti `not rated` karena evidence belum cukup; bukan nilai nol.

**Rating decision:** `unchanged`

Phase 0 sendiri bukan capability upgrade dan tidak menaikkan rating.

## Historical upgrade context

Catatan ini merangkum perubahan yang sudah ada agar upgrade berikutnya tidak
mengulang pekerjaan lama. Statusnya sengaja dibedakan dari klaim world-class.

### `HIST-STRUCTURED-VALIDATION`

- Scope: typed tool results, legacy adapter, V2 validation, proof envelope,
  validation trace, candidate/evidence persistence.
- Status: `implemented`, `tested`.
- Terbukti: persistence dan deterministic validation plumbing memiliki coverage;
  false-positive gate lebih ketat.
- Belum terbukti: live vulnerability recall dan target-specific detection.
- Rating impact: `unchanged`.

### `HIST-RECON-KNOWLEDGE`

- Scope: deterministic multi-lane recon, knowledge graph, surface inventory,
  technology/application contract, identity/workflow projections, bounded local
  lab fan-out.
- Status: `implemented`, `live-tested` untuk wiring/surface.
- Terbukti: recon scope, bounded execution, structured runs, dan graph persistence.
- Belum terbukti: seluruh fakta recon menjadi hypothesis dan action yang spesifik.
- Rating impact: `unchanged`.

### `HIST-AUTONOMOUS-CONTROL`

- Scope: bounded autonomous loop, runtime failure feedback, replan metadata,
  progress reporting, local-lab preapproval.
- Status: `implemented`, `tested`.
- Terbukti: loop dapat merencanakan dan menjalankan action terdaftar secara
  bounded; failure tidak dipromosikan menjadi success.
- Belum terbukti: model-driven exploration, creative hypothesis generation,
  multi-step adaptation, dan validated recall.
- Rating impact: `unchanged`.

### `HIST-MODEL-ROUTING`

- Scope: local model menjadi default bila environment valid dan stale provider
  fallback tidak diam-diam dipilih.
- Status: `implemented`, `contract-tested`.
- Terbukti: routing selection pada test.
- Belum terbukti pada live run: model provider online dan terlibat di full
  autonomous pentest path.
- Rating impact: `unchanged`.

### `MAINT-TEST-CONTRACT-2026-08-31`

- Scope: menyinkronkan test config dengan tiga local-lab human-recon bounds yang
  memang sudah ada di config.
- File: `tests/test_config_loader.py`.
- Behavior impact: none; ini maintenance contract, bukan capability upgrade.
- Status: `implemented`, `tested`.
- Test command: `./.venv/bin/python -m pytest -q`.
- Actual result: `262 passed in 1m55s`.
- Validation: `docker compose config --quiet` dan parse YAML scorecard berhasil.
- Rating impact: `unchanged`.

## Phase 0 completion record

**Status:** `complete`

Phase 0 berhasil membuat baseline governance tanpa mengubah capability pentest.
Score baseline tetap sama. Perubahan source satu-satunya pada phase ini adalah
sinkronisasi expectation test dengan local-lab config yang sudah ada; semua
perubahan capability terdahulu tetap dicatat sebagai historical context dan belum
dianggap AI-native proof.

**Verified:**

- `262 passed in 1m55s` pada source regression suite;
- Compose configuration valid;
- `NEXUS_SCORECARD.yaml` valid;
- baseline dan rating tidak dinaikkan.

**Not proven:**

- AI belum menjadi decision-maker pada autonomous full path;
- recon-to-hypothesis closure;
- live validated vulnerability recall;
- multi-step authenticated/business-logic impact;
- senior-review report quality.

**Rating decision:** `unchanged`.

## LIVE-JUICE-SHOP-PHASE1-2026-09-01

**Date:** `2026-09-01`

**Objective:** Validate the Phase 1 execution foundation against one authorized
local OWASP Juice Shop instance: scoped private transport, real worker-owned
execution, truthful partial/failed tool states, and behavior beyond the old
eight-action ceiling.

**Environment:** macOS Docker Compose; target
`http://host.docker.internal:3001` mapped to the local Juice Shop; session scope
contained `allow_private: true`; local model `dolphin3-cyber` returned HTTP 200
from `/health`.

**Result:** Job `a1e92d6c-8cfe-4b80-b735-e7618da0151b` ran for approximately
`723.31s` and ended with durable status `failed` / compatibility status `error`.
There were `16` structured runs, including `14` authoritative tool runs:
`10 succeeded`, `3 partial`, and `1 failed`. No `private_ip_rejected` occurred.
The worker executed real probes including CORS, DOM XSS, GraphQL, LFI/RFI,
SQLi, SSTI, session management, WebSocket, and access-control tooling.

**What passed:** Session-scoped private transport; target reachability from
API and worker; model availability; real tool dispatch; explicit partial and
failed tool records; more than eight structured runs; fail-closed terminal
behavior when an authoritative tool failed.

**What failed:** Browser tools could not navigate
`host.docker.internal` and produced three partial plus one failed run. The
durable job retained no terminal `error_code`, `error_message`, or summary,
because `update_job()` only updates the API process-local `jobs` map while the
worker executes in a separate process. The worker health file also became
stale during the long synchronous handler and temporarily reported unhealthy.

**Finding interpretation:** `0` candidates and `0` validated findings are not
a clean-target result. Several legacy tools emitted heuristic warnings, but
those were not promoted into typed candidates; this run therefore cannot score
vulnerability recall or precision.

**Status:** `live-tested`, `failed-integrity-gate`.

**Rating decision:** `unchanged`. Phase 1 is not live-accepted yet. Next fixes
must address worker/API terminal-state persistence, browser target reachability,
and heartbeat freshness during active jobs before repeating the acceptance run.

## PHASE1-EXECUTION-FOUNDATION-2026-09-01

**Date:** `2026-09-01`

**Targeted gap:** The live loop rejected explicitly scoped private targets,
the previous default produced a fixed eight-action ceiling, and scope/private
authorization behavior was not sufficiently centralized for non-lab targets.

**Changed components:** `core/safety_kernel.py`, `core/scope.py`,
`core/tool_transport.py`, `tools/playwright_tools.py`,
`core/autonomous_web_pentest.py`, `core/authorized_lab_mode.py`,
`core/checkpoint.py`, `config/pentest_config.yaml`,
`core/config_loader.py`, `api.py`, and Phase 1 regression tests.

**Behavior change:** A private target is eligible when its exact session scope
rule explicitly carries `allow_private: true`, regardless of whether it is a
named local lab. The caller flag is not authoritative. Metadata/link-local
destinations remain hard-blocked, scope contexts are session-isolated, provider
addresses are checked, and raw socket attempts count against the durable
budget. The autonomous loop has no default total-action cap; timeout, durable
budget, cancellation, emergency stop, and planner decisions remain controls.

**Verification:**

```text
Phase 1 targeted regression: 37 passed in 17.93s
Full source regression: 281 passed in 115.48s (1m55.48s)
Frontend lint/build: passed
YAML parse, Python compile, and git diff check: passed
Docker API /health/live: 200
Docker API /health/ready: 200; config/supabase/durable_schema: ok
```

**What this proves:** The implementation supports explicitly authorized
private targets outside the local-lab shortcut, removes the implicit eight
action default, and preserves auditable scope/budget/emergency-stop controls.

**What this does not prove:** DNS connection pinning, full browser peer-IP
enforcement, vulnerability recall, or validated finding quality on live labs.
No rating increase is justified before the live matrix is rerun.

**Status:** `implemented-and-regression-tested`; live gate pending.

**Rating decision:** `unchanged`.

## Next planned change

`ARCH-AI-NATIVE-CONTROL-LOOP` adalah phase berikutnya. Targetnya memindahkan
reasoning, hypothesis generation, tool selection, dan adaptation ke model AI,
sementara safety/approval/validation tetap menjadi hard boundary. Phase ini
belum dimulai pada saat ledger dibuat.

Exit criteria minimal:

- full autonomous path benar-benar memanggil model;
- model menerima structured recon snapshot dan hasil action terbaru;
- model mengeluarkan proposal terstruktur yang dapat direplay;
- safety layer hanya menolak aksi yang melanggar policy;
- validator tetap memutuskan status finding;
- ada live test dengan bukti model participation dan tidak ada regression safety.

## Template entry berikutnya

```text
ID:
Date:
Objective/gap:
Changed components:
Expected behavior:
Safety/regression risk:
Test commands:
Environment/target:
Actual result:
Evidence IDs/artifacts:
Not proven:
Exit criteria:
Rating decision:
```

## `ARCH-AI-NATIVE-CONTROL-LOOP-2026-08-31`

**Date:** `2026-08-31`

**Objective/gap:** Memindahkan reasoning, hypothesis generation, tool selection,
dan adaptation pada autonomous web path ke model AI dengan contract dan
telemetry yang dapat direplay, tanpa melewati safety, approval, scope, evidence,
atau deterministic validation boundary.

**Changed components:**

- `core/reasoning_gateway.py` — bounded/redacted JSON gateway, typed result,
  explicit fallback, output limits, digest-only trace;
- `core/autonomous_web_pentest.py` — model-driven cycle dispatch, fresh context,
  model action admission, deterministic diagnostic fallback, stop handling;
- `core/adaptive_planner.py` — strict observed endpoint boundary validation;
- `core/structured_contract.py` — `ModelCallTraceV1`;
- `core/structured_repository.py` — model-call persistence/readback;
- `migrations/023_reasoning_model_calls.sql` — additive provider-attempt ledger;
- `core/interactive_flow.py`, `api.py`, config, and `.env.example` — wiring and
  explicit reasoning model/fallback configuration;
- `tests/test_reasoning_gateway.py`, `tests/test_autonomous_web_pentest.py` —
  gateway, fallback, stop, action-admission, and execution-source coverage.
- Revision 2026-09-01: `core/autonomous_web_pentest.py` now materializes all
  model hypotheses (including model-only/implicit hypotheses), bridges all
  reasoning action types, records bounded branches/evidence gaps, persists a
  model-only cycle before stopping, and enforces true `shadow` versus `strict`
  dispatch semantics.
- Revision 2026-09-01: `core/interactive_flow.py` and
  `core/recon_orchestrator.py` add an AI recon-selection boundary with bounded
  follow-up; shadow/provider-failure paths retain the canonical recon mission.

**Expected behavior:** Pada setiap autonomous cycle, Nexus mengirim snapshot
terstruktur yang dibatasi/redacted ke gateway; model dapat memilih hypothesis,
observation, payload proposal, approval request, stop, dan action terstruktur.
`strict` meneruskan hanya action yang lolos validasi ke safety/execution path;
`shadow` mencatat keputusan AI tanpa dispatch dan memilih deterministic planner
hanya sebagai fallback diagnostik eksplisit. Semua cycle, branch, gap, provider
attempt, dan hypothesis tetap dapat direplay tanpa raw secret/prompt/output.
Deterministic planner tidak dipanggil sebelum AI pada jalur AI-enabled.

**Safety/regression risk:** Model tidak dapat mengeksekusi tool secara langsung,
memberi approval, atau menetapkan validated finding. Mutation/high-risk action
tetap butuh approval/cleanup. Provider failure, malformed JSON, oversized output,
unknown tool, invented evidence, stale evidence, dan hallucinated endpoint fail
closed atau memakai fallback diagnostik.

**Test commands/environment:** macOS workspace, Python `.venv`, Docker Compose
config validation; no live target and no local model endpoint required for the
automated suite.

```text
./.venv/bin/python -m pytest -q tests/test_reasoning_gateway.py tests/test_autonomous_web_pentest.py tests/test_model_registry.py
./.venv/bin/python -m pytest -q
./.venv/bin/python -m compileall -q core api.py tests
docker compose config --quiet
git diff --check
```

**Actual result:** Focused reasoning/autonomous `24 passed in 21.26s`; recon/
interactive regression `44 passed in 16.03s`; full source regression
`277 passed in 1m52.55s`; compile, YAML, Compose, and diff checks passed. Regression
assertion membuktikan deterministic planner tidak dipanggil sebelum AI pada model
path. Backend/worker berhasil rebuild-recreate dan kembali `healthy`; `/health/live`
dan `/health/ready` kembali 200 setelah cold-start.
The implementation was reviewed with ECC subagent `Planck`; its scoped gateway
and test contribution passed the same full regression suite after integration.

**Evidence IDs/artifacts:** `ARCH-AI-NATIVE-CONTROL-LOOP-2026-08-31`,
`migrations/023_reasoning_model_calls.sql`, `tests/test_reasoning_gateway.py`,
`tests/test_autonomous_web_pentest.py`.

**Exit criteria:** Structural gateway, full action bridge, lineage persistence
boundary, shadow/strict semantics, AI recon selection boundary, and
model-to-execution handoff: passed.
Safety/validation regression: passed. Live model participation with successful
provider telemetry: not run. Live lab vulnerability recall, adaptive recovery
quality, business-logic chain, and report quality: not proven.

**Status:** `tested`

**Not proven:** Local/remote provider availability in a full live job; model
creative hypothesis quality; recon-to-hypothesis closure; validated recall and
precision; multi-step authenticated/business-logic impact; senior-review report
quality; migration 023 applied/read back against the live Supabase project; any
world-class capability claim.

**Rating decision:** `unchanged` — no score increase from implementation or
offline/fake-provider tests.

## Next planned change after Phase 1

`LIVE-AI-PARTICIPATION-AND-LAB-COVERAGE` is the next gate. It requires an online
explicit model endpoint, a run against authorized local labs, persisted
successful `model_calls`, model-selected actions, deterministic validation
metrics, and comparison against the immutable baseline. Until those artifacts
exist, the scorecard remains unchanged.

## LIVE-CRAPI-SHADOW-STRICT-2026-09-01

**Date:** `2026-09-01`

**Objective:** Execute a real, bounded full-pentest comparison against an
authorized local crAPI deployment in both `shadow` and `strict` reasoning
modes, using the live local model and recording objective execution evidence.

**Environment:** macOS Docker Compose; crAPI checkout `73d309c`; target
`http://host.docker.internal:8888` mapped only to local `127.0.0.1:8888`;
provider preflight `/models` and `/chat/completions`: HTTP 200.

**Shadow run:** Job `60b03471-137b-4112-8b28-fe25b1d42f8c`, 554.53 seconds,
50 structured tool-runs: 14 succeeded, 6 failed, 30 skipped; 0 candidates;
7 open evidence gaps; terminal status `error` because execution integrity
blocked on `amass_enum`, `browser_extract_surface`,
`browser_find_open_redirect`, `browser_screenshot`,
`detect_subdomain_takeover`, and `human_recon_crawl`.

**Strict run:** Job `84a0c608-ed9d-446b-adc7-a208a5103ceb`, 493.45 seconds,
12 structured tool-runs: 9 succeeded, 3 failed; 0 candidates; 4 persisted
reasoning cycles with `mode=strict`; terminal status `error` because execution
integrity blocked on `browser_find_open_redirect`,
`browser_intercept_requests`, and `param_discovery_get`.

**What this proves:** The provider was reachable and the strict path accepted
live model reasoning and dispatched bounded model-selected actions. Both modes
ran through recon, vulnerability analysis, evidence persistence, and the
execution-integrity gate.

**What this does not prove:** No vulnerability recall/precision, validated
finding, business-logic impact, authenticated multi-identity workflow, or
report-quality claim. `private_ip_rejected` and `NoneType` response failures
show that local-target transport/policy compatibility is currently blocking
parts of the toolchain; zero findings must not be interpreted as a clean crAPI.

**Post-run state:** `reasoning_mode` restored to `shadow`; backend and worker
recreated with the safe default. Score remains unchanged.

**Status:** `live-tested`, `not-proven`.

**Next gap:** Fix the local-lab transport authorization boundary and failure
contracts, then repeat the same runs before changing capability architecture.

## RUNTIME-AUTONOMOUS-MODE-2026-09-01

**Date:** `2026-09-01`

**Targeted gap:** The operational `shadow`/`strict` split prevented the AI
decision path from being the single live execution path and made durable
execution, validation, and reporting behavior depend on configuration mode.

**Changed components:** `config/pentest_config.yaml`, `core/config_loader.py`,
`api.py`, `worker.py`, `core/durable_execution.py`,
`core/autonomous_web_pentest.py`, `core/interactive_flow.py`,
`core/adaptive_planner.py`, `core/detection_validation_v2.py`,
`core/structured_runner.py`, `core/detection_validation_api.py`,
`core/impact_service.py`, `core/business_logic_engine.py`,
`core/production_contract.py`, `frontend-pentest/app/page.tsx`, and related
regression tests.

**Behavior change:** New runtime jobs use one `autonomous` path. Pentest and
browser jobs are worker-owned; model proposals are dispatched after typed
admission; validation/reporting are authoritative; old mode switches no
longer control execution. Legacy labels remain readable only in historical
records and offline benchmark fixtures.

**Verification:**

```text
.venv/bin/python -m pytest -q tests/test_autonomous_web_pentest.py \
  tests/test_config_loader.py tests/test_stage9_detection.py \
  tests/test_stage11_chain.py tests/test_stage19_production_autonomy.py \
  tests/test_execution_integrity.py
58 passed in 28.64s
python -m py_compile <runtime modules>
YAML config reload: assessment_mode=autonomous
```

**What this proves:** The old live branching is removed from the operational
path, AI proposals are dispatched in the loop, durable queue behavior is the
only production path, and candidate validation no longer depends on a
shadow/strict promotion switch.

**What this does not prove:** Full vulnerability recall, business-logic
coverage, destructive lab workflows, local private-IP transport, or
world-class capability. No rating increase is justified from this refactor.

**Status:** `tested`

**Rating decision:** `unchanged`.

## PHASE1-FIVE-GAP-CLOSURE-IMPLEMENTATION-2026-09-01

**Status:** implementation regression passed; live rerun pending.

This checkpoint addresses all five concrete gaps recorded by the Juice Shop
Phase 1 run:

1. Browser SPA navigation now uses a bounded DOM-aware lifecycle fallback, and
   Compose services explicitly map `host.docker.internal` to the Docker host
   gateway.
2. Worker-owned application terminal state is persisted through a durable
   append-only event, so the API can read status, message, summary, logs,
   error details, and report reference across processes.
3. The active lease heartbeat refreshes `/tmp/nexus-worker.health` during a
   long-running job.
4. Compact autonomous cycle/action traces are persisted in phase metrics and
   available from `/sessions/{session_id}/execution/trace`.
5. Legacy structured warning buckets and explicit count blocks are ingested as
   typed suspected candidates with `validation_required`; heuristic text alone
   cannot create validated findings.

The reasoning gateway also no longer silently drops a nine-action response:
the deployment setting is config-driven at `20`, with a parser safety maximum
of `32`, while actual dispatch remains governed by mission/resource controls.

**Verification:** focused five-gap regression `63 passed in 25.58s`; full source
regression `292 passed in 127.35s`; Python compile, YAML parse, Docker Compose
config, and `git diff --check` passed. The
recreated API and worker are healthy; `/health/live` and `/health/ready` return
HTTP 200. The worker reaches `host.docker.internal:3001` with HTTP 200, and a
container Playwright navigation smoke reached Juice Shop with HTTP 200 and the
expected title. A fresh authorized full live rerun is still required. Rating
remains unchanged until live evidence proves the five fixes end-to-end.
## PHASE1-DYNAMIC-AI-BUDGET-IMPLEMENTATION-2026-09-01

**Status:** implementation regression passed; live AI rerun pending provider
preflight.

**Objective:** remove arbitrary default action/proposal ceilings so the model
can propose broadly and the scheduler can choose the admissible batch from the
live mission state. This is a runtime-budget change, not a removal of scope,
approval, cancellation, timeout, resource, or emergency-stop controls.

**ECC review:** Planck audited the gateway, adaptive planner, reasoning cycle,
and autonomous dispatch paths. The audit found separate default/hard-coded
ceilings and a hidden raw-action truncation. The implementation uses one
explicit auto/None convention for an unbounded-by-count default.

**Changed behavior:**

- reasoning.max_model_actions, reasoning.max_actions_per_cycle, and
  autonomous_web_pentest.max_actions_per_cycle default to auto;
- adaptive_planner.max_proposals defaults to auto;
- gateway parsing preserves all schema-valid model actions unless an operator
  explicitly sets a count limit;
- planner validation no longer truncates raw actions at 20;
- autonomous dispatch continues until the live timeout, cancellation, resource
  budget, emergency stop, planner stop, or an explicit operator limit;
- response bytes, schema validation, tool admission, scope, and mutation
  approval remain bounded runtime controls.

**Verification:** targeted dynamic-budget tests and related contracts:
103 passed in 41.41s; full source regression: 294 passed in 100.80s; Python
compile, YAML parse, Docker Compose config, and git diff check passed. Backend
and worker were rebuilt with force-recreate; both are healthy, and the live
and ready health endpoints return HTTP 200.

**Provider preflight:** the configured local-provider URL was queried without
printing credentials; the provider returned ngrok ERR_NGROK_3200 and HTTP 404
for the models endpoint. Live model participation is therefore unproven, and
the live pentest gate must not be started as an AI-success evaluation until the
provider tunnel is restored.

**Rating decision:** unchanged. Removing count ceilings improves execution
flexibility, but implementation tests and a failed provider preflight do not
prove vulnerability recall, precision, validated findings, or report quality.

## LIVE-PHASE1-DYNAMIC-BUDGET-JUICE-SHOP-2026-09-01

**Status:** live-tested; failed acceptance gate; not-proven.

**Environment:** Docker Compose on macOS; authorized local OWASP Juice Shop at
http://host.docker.internal:3001; session scope explicitly allowed
host.docker.internal with allow_private=true; local dolphin3-cyber provider
preflight returned HTTP 200 for health, models, and completion.

**Job:** 1891bbff-f935-4b9f-ac91-af255b4af1f3; session
f8dce27d-51d4-4f14-929d-53f6bc119cd1; durable application status done;
durable execution status succeeded; elapsed 1135.97 seconds; report file
persisted locally.

**Observed live metrics:**

- 73 structured tool runs and 91 compatibility log entries;
- 12 succeeded, 13 partial, and 50 skipped structured runs;
- autonomous trace: 7 cycles, 18 dispatched actions, 5 blocked actions;
- 159 hypotheses, 24 proposals, 6 planner decisions;
- 16 candidates: 5 validated header findings and 11 inconclusive candidates;
- validated types were missing X-XSS-Protection, CSP, HSTS, X-Frame-Options,
  and X-Content-Type-Options;
- 0 private_ip_rejected events in this run;
- 50 skips were explicitly classified as circuit-breaker, provider-query
  disabled, local-lab-not-applicable, raw-network-disabled, or R2-disabled.

**Acceptance failures:**

- 0 durable reasoning_cycles, model_action_traces, and reasoning_model_calls
  rows were persisted for this session. Workflow hypotheses included a small
  number of AI-generation labels and the provider was reachable, but durable
  model participation cannot be credited without those records.
- 11 legacy validation attempts recorded validation_trace_persistence_error:
  validation_runs referenced candidate IDs that were not present in
  candidate_findings. The candidate endpoint therefore showed 5 validated
  statuses while the validation endpoint returned zero validation rows for a
  validated candidate.
- Browser screenshot and human recon were partial due bounded browser timeout.
- The report artifact exists, but the report export endpoint returned HTTP 400
  even though the durable job was done; report delivery is not fully
  consistent across processes.
- No authenticated identity matrix, business-logic chain, retest chain, or
  impact proof was recorded in this run.

**Interpretation:** Dynamic budgeting worked live because the autonomous trace
exceeded the former eight-action ceiling and continued through replanning.
That does not make the pentest pass: skipped applicability is not coverage,
validated status without a durable validation trace is not proof, and job
completion is not vulnerability recall.

**Rating decision:** unchanged. This is a real live result, but it does not
meet the Phase 1 exit criteria.

## PHASE1-BROWSER-RECON-RESILIENCE-2026-09-01

**Status:** implementation verified; scoped live acceptance passed.

**Objective:** fix the two concrete live failures where Browser Screenshot
timed out/returned partial evidence and Human Recon returned an empty or
partial page for a busy SPA. The acceptance scope is execution resilience,
typed outcome truth, and durable browser evidence—not vulnerability recall.

**ECC review:** the relevant vulnerability-scanning workflow skill was used
for evidence-first acceptance criteria. Planck audited the browser and human
recon paths and identified SPA lifecycle over-gating, synchronous model
blocking, raw screenshot transport, missing artifact persistence, and coarse
error/cancellation taxonomy.

**Changes:**

- Browser navigation is commit-first with bounded DOM settle and screenshot
  deadlines; usable DOM is accepted even when a requested SPA lifecycle event
  times out.
- Screenshot PNGs are stored as typed ArtifactV1 records with SHA-256, byte
  size, metadata, timings, and an authenticated content endpoint.
- Supabase Storage upload failure is explicit and falls back to the private
  shared `/app/reports/browser-artifacts` backend; artifact metadata records
  `storage_backend: local_fallback`.
- Human recon uses a bounded DOM probe, preserves network-only page records,
  caches one LLM per crawl, and times out synchronous provider calls without
  killing the crawl.
- Cancellation and browser/recon failure outcomes have typed status/error
  codes, including cross-process durable cancellation visibility.

**Verification:**

```text
Focused browser/recon resilience tests: 17 passed
Full source regression: 302 passed in 386.55s
Python compileall: passed
git diff --check: passed
API/worker ready health: HTTP 200; both containers healthy
```

**Scoped live acceptance:**

- Target: authorized local OWASP Juice Shop at
  `http://host.docker.internal:3001`.
- Session: `59b22f3a-3530-4be0-bb02-8645f360971a`.
- Browser Screenshot run: `run_b675641f9c344b32852f9d3de020a4fb`,
  `succeeded`, screenshot available, no recorded errors.
- Artifact: `art_539d7fc979074b009cebcf945844ab98`, 249315 bytes, PNG content
  endpoint HTTP 200, SHA-256
  `1ea246a99986acbe5442130d3c001fadcc7a705e179e865759ed913c17697ba2`.
- Human Recon run: `run_4a7f4ba7cd3a44d0a0d7718499108fd7`, `succeeded`, one
  `dom_observed` page, six bounded clicks, 43 XHR observations, zero
  navigation timeouts, zero LLM timeouts, one explicit provider-error
  heuristic fallback.

**Known limitations:**

- The broad recon job was stopped after the targeted evidence and is not a
  full-suite pass.
- Supabase Storage still returns HTTP 403 for the configured anon upload
  attempt; the verified artifact path is the private local fallback.
- The outer compatibility wrapper reports `legacy_source=true`; internal
  structured capture and durable metrics are authoritative.
- Browser extraction quality, validation/FK persistence integrity, and
  vulnerability recall remain unproven.

**Rating decision:** unchanged. This is a real scoped pass for browser/recon
execution resilience, not a Phase 1 or world-class capability pass.

## PHASE1-SIX-GAP-CLOSURE-2026-09-01

Status: implementation and regression verified; fresh AI-backed live acceptance
is still pending.

This checkpoint addresses the six blockers recorded after the previous live
Phase 1 gate:

- Reasoning persistence is now strict and typed. Provider-call telemetry is no
  longer silently discarded, and synchronous model invocation has a
  configuration-driven watchdog (`reasoning.invoke_timeout_seconds`).
- Candidate persistence is session-aware and candidate-first. V2 validation
  traces are deferred until the candidate exists; a candidate is staged as
  `inconclusive` and can become `validated` only after a durable successful
  validation run and at least one validation check. Migration
  `024_candidate_validation_integrity.sql` adds a database-level guard.
- Recon skip records now carry `skip_class`, `coverage_required`, denominator
  metrics, and terminal timeout/cancel records. Skip persistence failures
  become `partial` instead of disappearing.
- AI context and final readiness expose two-identity auth prerequisites,
  business workflow/invariant prerequisites, fresh retest evidence, and
  impact-proof results. The model can adapt to explicit missing evidence
  instead of repeatedly proposing blocked actions.
- Report generation no longer treats a historical status-only `validated`
  row as authoritative; durable worker report references and typed
  md/pdf/docx export errors are supported.

Verification:

``@
Focused regression: 76 passed
Full source regression: 326 passed in 141.17s
Python compileall: passed
git diff --check: passed
docker compose config: passed
Docker rebuild/recreate: passed
/health/live: HTTP 200
/health/ready: HTTP 200, mode=autonomous
``@

The rating remains unchanged. This is not yet a live Phase 1 pass: the
Supabase migration must be applied/verified, and a fresh authorized lab run
with the AI provider online is required to prove durable model participation,
validation recall, auth/business chains, retest, and impact evidence.

## PHASE1-ACCEPTANCE-READINESS-GATE-2026-09-01

**Status:** implementation verified; active Supabase migration and AI-backed
live acceptance pending.

**Changes:**

- Added `migrations/025_phase1_acceptance_schema_marker.sql`. It records the
  023/024 markers only after PostgreSQL confirms the required tables and 024
  integrity triggers exist.
- `/health/ready` now fails closed for a missing/invalid Phase 1 marker rather
  than calling an incompletely migrated deployment ready.
- Reasoning cycle, model-call, and model-action-trace writes now require a
  durable query read-back.

**Evidence:**

- Full source regression: `328 passed in 160.39s`.
- PostgreSQL 14 migration/trigger verification passed.
- An invalid `validated` candidate without a durable successful validation run
  was rejected by the 024 trigger.
- Active Supabase probe found the existing acceptance tables but no
  `nexus_schema_migrations` marker table yet.

**Rating decision:** unchanged. This closes the readiness/proof plumbing at
the implementation layer; it does not substitute for applying the migration
or running the fresh AI-backed authorized lab gate.

## PHASE1-ACCEPTANCE-HARDENING-2026-09-01

Status: source and PostgreSQL acceptance checks passed; active Supabase
marker/RPC deployment is pending.

Changes:

- Corrected reasoning persistence read-back to select every field being
  verified, not only the primary key.
- Added a regression for append-only `ignore_duplicates` conflicts so stale
  model-call rows cannot be reported as successfully persisted.
- Strengthened migration 025 with complete acceptance-column checks, enabled
  trigger/function-definition checks, dynamic definition checksums, and the
  `nexus_phase1_acceptance_status()` RPC.
- Rebuilt the API/worker images so the fail-closed readiness behavior is in
  the running containers.

Evidence:

```text
Focused Phase 1 regression: 16 passed
Full source regression: 334 passed in 158.32s
compileall/YAML/compose config/git diff --check: passed
PostgreSQL 14 migration 023->024->025: passed
PostgreSQL status RPC: ready=true
Valid candidate promotion: accepted
Failed-check candidate promotion: rejected and remained inconclusive
Docker rebuild/recreate: passed; API and worker healthy
/health/live: 200
/health/ready: 503, phase1_acceptance_schema=error because active Supabase
  has not received migration 025
```

Interpretation: the implementation no longer hides incomplete database
state, but the live deployment is not yet Phase 1-ready. Apply migrations
023, 024, and 025 in the active Supabase project and rerun the AI-backed
authorized acceptance job. Rating: unchanged.

## PHASE1-CANONICAL-VALIDATION-HARDENING-2026-09-01

The canonical validation lookup no longer has an arbitrary 20-run ceiling,
and a successful validation now requires every persisted check to contain the
real boolean value `true`. This closes the remaining false-success edge in
the application gate and adds a regression for string `"false"` values.

Evidence:

```text
Focused Phase 1 regression: 27 passed
Full source regression: 335 passed in 365.13s
Docker rebuild/recreate: passed; API and worker healthy
/health/live: HTTP 200
/health/ready: HTTP 503 because active Supabase migration 025 is absent
```

Rating remains unchanged. The active Supabase migration and fresh AI-backed
authorized acceptance are still required.

## PHASE1-LIVE-AI-ACCEPTANCE-2026-09-01

Live evidence after the operator applied migrations 023/024/025 and brought
the local model provider online.

```text
Preflight: /health/live 200; /health/ready 200; mode=autonomous
Live lab matrix: 5/5 configured, reachable, surface-ready
Target: local OWASP Benchmark bridge
Session: 51223a6d-8e29-4eba-94a1-9a44a0e0839b
Job: 509da2db-b43b-441b-9545-912409a8c780
Terminal: durable done; 1513.8s; hard errors 0
Durable tool runs: 68 = 51 succeeded, 17 skipped, 0 partial/failed
Reasoning cycles: 5 succeeded; model calls 3 succeeded, 2 failed
Model action traces: 10 = 2 valid, 8 invalid
Observations: 75; candidates: 12 = 5 validated, 7 inconclusive
Validated candidates with durable passed checks/evidence: 5/5
Report quality: ready; 10 grounded claims; redaction leaks 0
Exports before/after API restart: md/pdf/docx HTTP 200
```

The 5 validated records passed the current typed exposure validation policy,
but this run did not provide two authenticated identities, business-state
transitions, fresh retest observations, or impact/cleanup proof. Three
required recon tools were policy-blocked by `r2_active_disabled`; 5 evidence
gaps remained open; no adaptation records were created. The model-generated
narrative also contained unsupported negative/positive wording, so the
structured candidate/validation pipeline remains the authority.

First launch attempt without `POST /sessions` was rejected with
`Session scope context not found`; this was correct fail-closed behavior. The
fresh run used the official session setup plus exact local-lab scope.

Decision: real partial live acceptance; Phase 1 and rating unchanged.

Additional report audit: the latest narrative contained 10 claim IDs, while
four report-generation/read cycles left 40 durable `report_claims` rows under
the same report ID. Export remained restart-safe, but claim upsert/idempotency
needs a follow-up before report persistence can be called fully consistent.

## CANONICAL-CONTEXT-MEMORY-2026-09-01

**Purpose:** Prevent phase-name and project-goal drift when Nexus work resumes
after context compaction or a later run.

**Change:** Added [`NEXUS_CONTEXT_MEMORY.md`](NEXUS_CONTEXT_MEMORY.md) as the
canonical project-memory file. It records the product vision, the official
Phase 0–6 plan, the five Phase 1 sub-phases, locked evaluation decisions,
current status, and the resume protocol. `PROJECT_HANDOFF.md` now points to it.

**Verification:** `git diff --check` passed; the file contains no secrets.

**Rating decision:** `unchanged`. This is context/governance maintenance and
does not claim a capability improvement.

## EVENT-LOG-MAINTENANCE-2026-09-01

The project now maintains [`NEXUS_EVENT_LOG.md`](NEXUS_EVENT_LOG.md) as an
append-only record for every run/testing session, upgrade, bug, gap, fix,
decision, and verification. Each entry must identify the phase/sub-phase,
environment, command or endpoint, result, evidence, rating impact, and
remaining work. This is a memory and auditability rule; it does not change the
capability rating.

## PHASE1-EXECUTION-FOUNDATION-LIVE-2026-09-02

This was a fresh live acceptance verification after the operator restarted the
local AI provider and recreated the API/worker containers. No new source patch
was claimed in this entry; the turn verified the already-landed 1C–1E
hardening and exercised the 1F gate.

Environment and procedure:

- macOS Docker Compose runtime; API and worker rebuilt/recreated from source.
- `/health/ready`: HTTP 200, `mode=autonomous`, Supabase and Phase 1 schema ok.
- Local OWASP Benchmark bridge from inside the API container: HTTP 200.
- Official `POST /sessions` setup with `authorization_confirmed=true`, exact
  `host.docker.internal` allow rule, and `allow_private=true`; then full
  `POST /pentest` with Dolphin3-Cyber and autopilot.

Live result:

- Job `616a8efb-ab44-4da1-af67-437e9bd5fe3e`, session
  `ccaa00a9-f119-4143-ac8c-5f2222f9baa6`.
- Terminal status: `error`; execution-integrity failure on
  `browser_find_open_redirect` with durable `tool_timeout`.
- 16 durable tool runs: 15 succeeded, 1 failed; 5 cycles: 1 succeeded,
  4 failed; 5 model calls: 1 succeeded, 4 failed.
- 13 actions were traced, with 3 blocked actions; 14 candidates were created,
  1 validated and 13 inconclusive. No report/export acceptance was available
  after the fail-closed terminal state.

The earlier launch attempt `f99961fd-3d68-40ff-a281-be82f88d2f3a` was rejected
before execution because a legacy session had no `session_context`. That is a
diagnostic of the old entry path, not a vulnerability result.

Decision: the private-lab transport path is proven when the session carries the
explicit private opt-in, but 1F failed. Rating unchanged. Remaining work is
browser timeout recovery, stable model protocol/action output, and a fresh
acceptance run that reaches report/export without integrity failure.

## PHASE1-EXECUTION-FOUNDATION-HARDENING-2026-09-02

**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F.

Implemented cooperative browser timeout/partial semantics, strict later-success
retry reconciliation for the execution-integrity gate, and durable explicit
failure outcomes for AI-expected actions whose dispatch callback is missing.
Docker regression passed **113 tests**; the API/worker were rebuilt/recreated;
readiness and local Benchmark transport were HTTP 200.

Fresh live job `10394abf-8111-41da-9f2c-3a66f2c28f93` completed `done` in
925.36 seconds. Audit: 64 non-narrative runs (47 succeeded, 1 partial, 0
failed, 16 skipped), zero private-IP rejections, six candidates with five V2
validated evidence-linked records, and Markdown/PDF/DOCX exports all HTTP 200.
The browser timeout remained typed partial and did not abort the job.

The configured Dolphin endpoint returned ngrok HTML 404 for all provider
routes. Both durable reasoning cycles/model calls failed `NotFoundError`, so
zero AI actions/traces were produced and deterministic fallback performed the
scan. 1C/1E behavior is live-proven; 1F remains **failed** and the rating is
unchanged. Next run requires a live provider health/models/completion preflight.

## LIVE-PHASE1-EXECUTION-FOUNDATION-FRESH-AI-2026-09-02

**Type:** live verification / gap discovery  
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1A–1F  
**Environment:** macOS Docker Compose, authorized local OWASP Benchmark
bridge, full/autopilot, Dolphin3-Cyber provider online

Preflight passed: API `/health/ready` HTTP 200 with Supabase and Phase 1 schema
healthy; worker healthy; Benchmark HTTP 200; provider root `/health` HTTP 200,
`/v1/models` HTTP 200, and `/v1/chat/completions` HTTP 200.

Live evidence: session `f05255e6-d7a3-45de-8e6f-6faddb28d2f2`, job
`c1a01b11-09b4-4581-8eeb-d2ba3a1c8b6f`. The job ran 69 durable tool-runs:
46 succeeded, 4 partial, 1 failed, and 18 skipped. No private-IP rejection
occurred. The one failed run was `browser_find_open_redirect`, durable
`tool_timeout`, and it triggered the execution-integrity gate. Its four other
same-tool attempts were typed partial, but no later successful same-target run
closed the failure.

AI telemetry: 5 reasoning cycles and 5 model calls were durable; all five
model calls failed `_GatewayProtocolError` despite the provider smoke preflight
passing. No AI hypotheses, model-selected actions, or model action traces were
created. The execution trace contained 13 actions and 4 blocked actions from
the fallback/analysis path.

Validation/report telemetry: 12 candidates were persisted; 5 had validated
candidate/validation decisions and 7 were inconclusive. Validation decisions
totaled 5 validated and 47 inconclusive across retries/controls. The workflow
report was durable with 5 finding IDs, 10 grounded claims, and zero redaction
leaks. Job-level Markdown/PDF/DOCX exports returned HTTP 409 because the job
was `error`; this is not an export pass.

**Result:** failed 1F; rating unchanged. 1A transport and durable failure /
validation recording are evidenced. AI-native reasoning participation and
retryable browser recovery are not proven. Next work must address the real
Dolphin JSON/protocol contract and timeout recovery, then repeat the same live
gate. Do not treat the five low/info configuration findings as Benchmark
recall or as proof that the target is clean.

## PHASE1-EXECUTION-FOUNDATION-1F-CORRECTED-AI-LIVE-2026-09-02

**Type:** live verification / gap discovery  
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1A–1F  
**Environment:** macOS Docker Compose; authorized local OWASP Benchmark bridge;
full/autopilot; Dolphin3-Cyber provider

Preflight passed: API readiness, worker health, Benchmark HTTP 200, provider
'/health', '/v1/models', and post-run completion all HTTP 200. Session
'247d5603-95b2-46bf-b4cf-c560372cc55c'; job
'13d7e512-7282-4820-936a-2c4b232c7b0a'; terminal 'done'; 1625.30 seconds.

Measured result:

- 70 durable endpoint rows (68 structured runs plus phase markers):
  47 succeeded, 5 partial, 0 failed, and 18 skipped.
- 0 private-IP rejections, 0 missing dispatch outcomes, and 0 validation
  persistence errors.
- Six successful durable reasoning cycles/model calls; 13 execution-trace
  actions and 4 blocked actions; three model-action traces.
- 12 candidates: 5 validated with linked evidence, 7 inconclusive.
- Structured report ready with 5 finding IDs, 10 grounded claims, quality 1.0,
  zero redaction leaks; report and Markdown export HTTP 200.
- Repeated report reads preserved 10 claim rows, proving current report
  idempotency.
- Full regression: 363 passed, 9 warnings.

Remaining gaps:

- Five 'browser_find_open_redirect' runs returned typed partial evidence and
  no later same-target success exercised recovery reconciliation.
- One 'mixed_content_scanner' skipped row had no typed error reason.
- The legacy/CrewAI assessor logged two ngrok gateway errors, although the
  structured report fallback completed and persisted.
- Hidden-label recall/precision and later-phase auth, business-logic, retest,
  and impact proof remain outside this acceptance.

**Decision:** partial live acceptance; 1F is **not passed** under the rule that
partial/inconclusive outcomes cannot be credited as pass. The run materially
proves the prior AI-telemetry, private-transport, validation-FK, report
idempotency, and dispatch-outcome blockers are resolved in this environment,
but rating remains unchanged.

## PHASE1-EXECUTION-FOUNDATION-1C-1F-IMPLEMENTATION-HARDENING-2026-09-02

**Type:** implementation / regression verification  
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F  
**AI provider:** intentionally offline; live acceptance deferred until the
operator starts Dolphin3-Cyber

Implemented the planned gap closure:

- Structured tool results now fail closed with typed diagnostics for failed,
  partial, cancelled, and skipped outcomes; recon skip rows include explicit
  reason/class/coverage metadata and a typed `tool_skipped` error.
- Browser open-redirect probing observes encoded cases through response and
  navigation signals, aborts external canary navigation, accounts for all
  planned parameters adaptively, and returns typed partial/failed diagnostics
  on timeout instead of a bare/ambiguous result.
- Retryable read-only failures can be recovered by a bounded retry. The retry
  stores `metrics.recovery.recovered_from_run_id` and the acceptance evaluator
  reconciles the earlier attempt only when that durable relationship exists.
- Final assessment was moved to the canonical provider-agnostic
  `ReasoningGateway`; model-call/cycle/action telemetry and missing dispatch
  outcomes stay auditable.
- The 1F evaluator is fail-closed for unresolved failures/partials, untyped or
  coverage-required skips, missing AI telemetry, missing recovery proof,
  validation persistence errors, evidence-less validated candidates, report
  quality failures, and legacy assessor errors.
- `auto` reasoning limits preserve valid model hypotheses/actions within the
  explicit resource envelope rather than silently applying an arbitrary count.

Verification:

- Docker build: passed for API and worker images.
- Focused suite: **60 passed**.
- Full worker-image regression: **377 passed, 10 warnings**.
- Recreated API/worker: `/health/live` HTTP 200; `/health/ready` HTTP 200;
  autonomous mode, Supabase, durable schema, and Phase 1 acceptance schema
  all reported healthy.

**Result:** implementation and regression verified. 1F live acceptance remains
pending and the rating is unchanged. The next live run must start the local AI
provider and prove the complete durable gate; no live vulnerability result is
credited by this entry.

## PHASE1-EXECUTION-FOUNDATION-1F-LIVE-2026-09-02

**Type:** live acceptance run  
**Environment:** macOS Docker Compose; Dolphin3-Cyber provider reachable through
Google Colab/ngrok; OWASP Benchmark at
`http://host.docker.internal:8446/benchmark/`  
**Session/job:** `234e2969-265b-4f02-a238-7bd1084e39b8` /
`c356fb34-722b-4bae-b6df-5dcb88fd7644`

The run was executed after correcting the authorized local-lab scope to include
`allow_private: true`. Preflight passed for API, worker, target, and the model
contract (provider `/models` and contract-shaped completion both HTTP 200). The
run lasted `1973.606959` seconds and persisted 66 authoritative tool rows:
47 succeeded, 1 partial, 2 failed, and 18 skipped. No `private_ip_rejected`
occurred in the corrected run. The trace persisted 3 reasoning cycles, 3 model
calls, 2 model action traces, and 11 actions.

The fail-closed 1F evaluator returned **FAIL**. The concrete blockers were:

- `param_discovery_get` and `param_discovery_headers` returned
  `legacy_tool_failed` proxy diagnostics;
- `browser_find_open_redirect` returned a retryable partial timeout;
- `param_discovery_post`, `wp_scanner`, and `dir_bruteforce_scanner` were
  skipped with `coverage_required: true`;
- one reasoning cycle/model call failed, so durable AI telemetry was incomplete;
- no dedicated recovery fixture produced a durable `recovered_from_run_id`;
- report generation was HTTP 200 and quality-ready (score 1.0, 9 grounded
  claims, zero redaction leaks), but Markdown export returned HTTP 409 because
  the job ended in error.

The run produced 9 candidates: 5 validated and 4 inconclusive. All 5 validated
records had evidence IDs, but these are observed Benchmark misconfiguration/
header records—not hidden-label recall or proof that the Benchmark is clean.
Rating remains unchanged. This entry does not claim Phase 1 passed.

## PHASE1-EXECUTION-FOUNDATION-CODE-REVIEW-2026-09-03

**Type:** code review / upgrade / regression verification  
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F  
**Review basis:** Full code-surface inventory plus ECC audits by Carson, Kant,
and Volta. Inventory: 247 code files (240 Python, 7 TypeScript/JavaScript
family) and 58 test files.

### Architectural findings closed

- The canonical `full` and `recon-only` paths no longer construct the legacy
  CrewAI/provider graph; legacy remains an explicit compatibility path only.
- Ambient proxy inheritance was removed from guarded HTTP; only an exact
  operator proxy can be used.
- Parameter-discovery failures, recon skips, browser timeouts, and structured
  runner outcomes preserve typed diagnostics and status semantics.
- Read-only recovery is shared between recon and the AI loop and persists
  `recovered_from_run_id`.
- Browser redirect deadlines derive from actual case workload.
- ReasoningGateway retries only transient provider transport failures once by
  default, with explicit configurable backoff; malformed model output is not
  retried. Retry versus fallback provider metadata is durable and distinct.
- Config overrides are recursively merged and copied into each job snapshot.
- The acceptance evaluator verifies actual recovery and lineage rather than
  trusting arbitrary string links; circuit-breaker skips are operationally
  typed without becoming fake required coverage.

### Verification

- Syntax compilation: passed.
- Focused Execution Foundation suite after final patch: **75 passed**.
- Full repository regression: **387 passed, 9 warnings** in 167.83 seconds.
- `git diff --check`: passed.
- Runtime config and scorecard YAML parse: passed.
- Static raw-transport check: no unguarded requests/httpx imports in tool or
  engine source outside designated boundary modules.

### Decision

Implementation and regression are verified. **Live 1F remains unproven and the
rating is unchanged.** The next step is a fresh authorized OWASP Benchmark
provider-backed run after the operator starts the local Dolphin3-Cyber service.
That run must verify provider preflight, durable AI cycles/calls/traces,
typed tool outcomes, real retry recovery, report/export, and the machine 1F
gate. This entry does not claim vulnerability recall, precision, or a clean
target.

## PHASE1-EXECUTION-FOUNDATION-CODE-VERIFICATION-2026-09-03-R2

**Type:** code hardening / local verification  
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F  
**Provider/target:** intentionally offline; no live provider or target
workflow executed.

### Changes

- Bounded worker RPC and telemetry retries no longer kill the worker on a
  transient persistence failure.
- Legacy cancellation and command errors are typed; partial actions cannot
  yield a successful mission.
- Canonical V2 validation is required for promotion and pending validation
  batches are scoped to their session.
- Acceptance requires durable same-session evidence verification.
- Readiness runs off the async event loop; browser local-lab access uses exact
  origin authorization plus request/response accounting.
- Authorized local-lab discovery defaults cover the previously required
  read-only tools.

### Verification

- Docker build: passed for API and worker images.
- Focused suite: **83 passed**.
- Full regression: **398 passed, 9 warnings**.
- Python compile, YAML parse, and `git diff --check`: passed.
- Recreated runtime: API/worker healthy; `/health/live` 200;
  `/health/ready` 200; all readiness checks `ok`.
- API import boundary: 64.31 seconds; CrewAI, LangChain, and model registry
  were not eagerly imported.

### Decision

Implementation/regression verified; **live 1F remains unproven** because the
provider was offline. Rating unchanged. No vulnerability recall, precision,
target cleanliness, or full autonomous attack-chain capability is credited.

## AI-only live acceptance attempt — 2026-09-04

- Scope: Phase 1 — AI-native architecture; Execution Foundation 1F.
- Change: disabled `reasoning.deterministic_fallback` in the deployed config
  and made canonical recon fail closed when AI produces no admissible tool.
- Environment: macOS Docker Compose; local OWASP Benchmark at
  `http://host.docker.internal:8446/benchmark/`; provider was local
  Dolphin3-Cyber through the operator's Google Colab endpoint.
- Result: **failed; rating unchanged**.
- Evidence: job `1acebf36-718c-448b-b58a-9b48f63a52e2`, session
  `f0454ba4-bdb5-4b37-a549-bb7399720e25`; one durable model call succeeded,
  zero deterministic fallback cycles, zero tool runs, zero candidates, zero
  validated findings.
- Root cause: model emitted a valid-but-non-executable `hypothesize` action
  and put a tool name only in metadata, so recon had no admissible action.
- Secondary bug: phase execution continued to analysis after recon failed,
  creating a phase narrative with no authoritative tool run before the
  integrity gate failed the job.
- Verification: focused **27 passed**; compile and diff checks passed.
- Next work: phase-aware action contract/prompt, invented-evidence rejection,
  and fail-fast phase sequencing before rerunning AI-only 1F.

## PHASE1-EXECUTION-FOUNDATION-AI-CONTRACT-2026-09-04

**Type:** architecture hardening / regression verification
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F
**Live status:** intentionally paused; local AI provider must be started by
the operator before 1F acceptance.

### Changes

- Added phase-aware reasoning requirements: recon must return an exact listed
  `observe`/`run_read_only` tool and an in-response `hypothesis_id`; analysis
  must return an admissible executable decision or an explicit stop.
- Added one same-model semantic correction attempt. This retries AI protocol
  mistakes only; it never creates a deterministic plan.
- Rejected invented evidence IDs, metadata-only tool selection, missing
  `action_type`, invalid stop booleans, and unlinked executable actions.
- Persisted recon reasoning cycles, provider attempts, model action traces, and
  dispatch outcomes through the same durable contract as analysis cycles.
- Made Phase 1 fail fast after a canonical phase exception.
- Isolated offline benchmark fallback configuration from the live config.

### Verification

- Focused reasoning/interactive: **21 passed**.
- Full regression: **400 passed, 9 warnings** using process-only dummy OOB
  variables; no live target/provider was contacted.
- Compile, Compose config, YAML, and diff checks: passed.

### Decision

Implementation/regression verified. **1F is not proven and rating remains
unchanged.** A real provider-backed authorized run is still required.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-2026-09-08

**Type:** live acceptance / failed gate
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1F
**Target:** authorized local OWASP Benchmark
**Provider:** Dolphin3-Cyber through the configured local-model tunnel
**Job/session:** `78342d12-1e7d-404f-a23e-b1412e25b6aa` /
`4c33f21f-dfa6-4302-a1a3-d3df113e6266`

### What this run proved

- Provider `/health` and `/models` were reachable and returned 200.
- Live runtime used AI-first reasoning with `deterministic_fallback=false`.
- Recon model call, latency, action trace, hypothesis linkage, and dispatch
  outcome were persisted durably.
- The model selected the registered canonical `waf_behavior_profile` tool and
  the tool run succeeded.
- No deterministic fallback cycle was recorded.

### What failed

- The canonical assessment cycle failed with `ReasoningPersistenceError`.
- The assessment cycle row existed, but its child hypotheses/actions/decisions/
  model-call/model-trace rows were absent, so the durable assessment lineage is
  incomplete.
- The job ended with `Execution integrity failure`; final report/export was not
  accepted.
- A post-run real inference request timed out after 120 seconds with zero
  response bytes even though `/health` stayed 200. Provider health therefore
  does not prove inference readiness.
- Candidates: **0**. Validated findings: **0**. These values are inconclusive,
  not evidence that the benchmark is clean.

### Decision

AI participation and canonical dispatch are live-proven, but **1F is not
passed** and the rating is unchanged. Next fix is provider restart plus a real
completion preflight, followed by isolating the exact assessment child-row
persistence failure before another live run.

## PHASE1-EXECUTION-FOUNDATION-CODE-FIX-2026-09-08

**Type:** backend fix / regression verification
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F
**Live status:** paused by operator; no provider or target contacted

### Changes

- Assessment persistence now returns a stable `error_code` and bounded
  `persistence_error_detail` containing the failing table, cause type, and
  message instead of only `ReasoningPersistenceError`.
- Terminal job application state now records the structured assessment error
  code/message, making the next live failure diagnosable from the durable job
  record.
- The built-in production LLM factory now passes the reasoning watchdog timeout
  into `ChatOpenAI`. This prevents the backend watchdog from timing out while
  the underlying HTTP request remains unbounded and occupies the local model
  provider.
- Added focused tests for assessment persistence diagnostics and timeout
  propagation.

### Verification

- Focused suite: **36 passed**.
- Full regression: **402 passed, 9 warnings** using process-only dummy OOB
  variables.
- Python compile, YAML parse, Compose config, and `git diff --check`: passed.

### Decision

Code and regression checks pass. **Live 1F is still pending; rating unchanged.**
The operator must rebuild/recreate the backend and worker, restart the same
Dolphin3-Cyber provider, and run the live acceptance before this fix receives
any capability credit.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-2026-09-08-CURRENT

**Type:** live acceptance / failed gate
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1F
**Target:** authorized local OWASP Benchmark
**Provider:** `dolphin3-cyber` through the current configured tunnel
**Job/session:** `f87c3033-e0f1-4ed1-b669-dd6d22721dc3` /
`949b5b63-f75b-4106-9b8f-7e9b48876804`

### Verified

- API and worker readiness passed, including `phase1_acceptance_schema`.
- Provider model listing returned HTTP 200.
- A direct completion preflight returned HTTP 200 and valid Nexus JSON.
- Runtime configuration was `ai_first` with `deterministic_fallback=false`.

### Failed

- Recon stopped before the first authoritative tool run.
- Two durable provider attempts failed with `_GatewayProtocolError`.
- Reproduced provider behavior for a realistic recon request: empty
  hypotheses/actions with `stop.triggered=false`.
- This violates the phase contract requiring an exact registered read-only
  action linked to an in-response hypothesis when the model does not stop.
- Durable result: 1 failed cycle, 2 failed model calls, 0 tool runs, 0
  candidates, 0 validated findings.
- Export correctly returned `409 report_not_ready` because the job was not done.

### Decision

**1F failed; rating unchanged.** This is not evidence that the benchmark is
clean. The remaining blocker is model contract adherence during a real recon
prompt; the HTTP/provider plumbing itself is reachable. Next action is to fix
the provider prompt/template/model behavior so it emits an admissible recon
action, then repeat the same live run.

## PHASE1-EXECUTION-FOUNDATION-PROVIDER-CONTRACT-HARDENING-2026-09-08

**Type:** backend contract fix / regression verification
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1F

### Changes

- Executable-phase response schema now requires non-empty hypotheses/actions
  and the fields needed to link an action to a hypothesis.
- Initial and semantic-retry prompts now include an explicit minimal action
  template and the actual registered tool names.
- Local reasoning clients use temperature `0.0`.
- Deterministic fallback remains disabled.

### Verification

- Focused gateway/model tests: **26 passed**.
- Full regression with process-only OOB variables: **403 passed, 9 warnings**.
- Python compilation: passed.

### Decision

Backend fix verified; live 1F remains pending. The external Kaggle/Colab
provider must apply the same executable schema/grammar when
`require_executable_action=true`; otherwise the model can still emit the
empty-but-JSON-valid response observed in the failed run. Rating unchanged.

## PHASE1-EXECUTION-FOUNDATION-LIVE-QWEN-2026-09-08

**Type:** live acceptance / failed gate with partial progress
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1F
**Target:** authorized local OWASP Benchmark
**Provider:** Qwen3.8 HauhauCS Q4 through configured Kaggle tunnel
**Job/session:** `8e517836-d585-46bb-95a4-2fc4af14f1e0` /
`c1535270-b3cf-490f-a14c-2840ec980e2b`

### Proven

- API/worker readiness, target reachability, provider health/models, and
  executable contract smoke test passed.
- Real recon AI call succeeded.
- AI selected and dispatched `httpx_probe` and `browser_screenshot`.
- Both authoritative tool runs succeeded with durable dispatch outcomes.

### Failed

- The later `ai_reason` cycle timed out twice at the 180-second watchdog.
- Durable result: 3 reasoning cycles, 4 model calls, 2 model-call timeouts,
  2 authoritative tool runs, 0 candidates, 0 validated findings.
- Report remained `blocked` / `review_required` with quality score `0.3333`.

### Decision

**1F remains failed; rating unchanged.** Recon action adherence is live-proven,
but full execution foundation is not. The next blocker is provider inference
latency/reliability under the larger analysis prompt. Zero findings are
inconclusive.

## PHASE1-EXECUTION-FOUNDATION-LIFECYCLE-HARDENING-2026-09-08

**Type:** backend code fix / regression verification
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1C–1F
**Provider/target:** not run by operator request

### Changes

- Phase-aware adaptive reasoning leases separate campaign duration, model
  invocation deadlines, and tool timeouts.
- Streaming progress and explicit stream-to-sync negotiation are supported;
  active-provider serialization and timeout cooldown prevent overlapping local
  inference after an unconfirmed watchdog timeout.
- Same-provider watchdog timeouts are not blindly retried, and SDK-level
  retries are disabled so Nexus remains the single retry authority.
- Oversized prompts preserve recent evidence rows plus a digest/count loss
  manifest instead of becoming digest-only context.
- Reasoning and assessment model calls persist request, phase, transport,
  progress, timeout, and termination telemetry.
- JSON-encoded partial/failed phase results now fail the execution-integrity
  gate before reporting.

### Verification

- Focused lifecycle/AI/execution suite: **86 passed**.
- Full regression: **409 passed, 9 warnings**.
- Python compile, YAML parse, Compose config, and `git diff --check`: passed.

### Decision

Backend implementation and regression gates pass. **Live 1F remains
unproven; rating unchanged.** The operator must recreate API/worker, restart
the provider, run a real completion preflight, and repeat the authorized
OWASP Benchmark acceptance.

## REPOSITORY-ORGANIZATION-2026-09-08

**Type:** repository maintenance / documentation cleanup
**Scope:** source layout, generated artifacts, and project handoff

### Changes

- Canonical context, handoff, scorecard, upgrade ledger, and event log now live
  under `docs/`.
- Generated stage outputs are grouped under `results/stages/`; reviewed final
  artifacts are grouped under `results/final/`.
- The translation utility now lives under `scripts/`, with a documented
  repository-root invocation.
- Added navigation READMEs for `docs/`, `results/`, and `scripts/`.
- Preserved the existing root README product overview and appended the current
  service topology, AI-native execution model, scope, evaluation workflow,
  safety posture, and honest Phase 1F status.
- Updated benchmark output paths, scorecard document paths, and local junk
  ignores. Removed tracked `.DS_Store`.

### Verification and decision

- Stale-path scan and old-directory checks passed.
- Python compile, YAML parse, Compose config, and `git diff --check` passed.
- Full regression: **409 passed, 9 warnings**.
- No provider or target was run. **Rating unchanged**; this maintenance work
  improves reviewability and does not claim a capability increase.

## KAGGLE-QWEN-PROVIDER-2026-09-08

**Type:** provider integration / reproducibility
**Scope:** external local-model provider; no backend runtime change

Added `scripts/kaggle_qwen_provider.py` as the canonical Kaggle setup source.
It contains four ordered notebook sections: secrets/GPU/dependency bootstrap,
Qwen GGUF loading, the OpenAI-compatible Nexus provider with dynamic executable
contract validation and AI-only semantic retries, and the foreground heartbeat.
The provider supports both synchronous completion and SSE streaming, while the
Nexus gateway remains the authority for final parsing, scope, evidence, and
validation.

Python compilation and `git diff --check` passed. No Kaggle GPU or live target
was run; **rating unchanged** until provider preflight and live Phase 1F
acceptance are successful.

## PHASE1-EXECUTION-FOUNDATION-LIVE-QWEN-2026-09-08-RUN2

**Type:** live acceptance / failed gate with partial progress
**Scope:** Phase 1 — AI-native architecture; Execution Foundation 1F

### Evidence

- Target: authorized local OWASP Benchmark bridge at
  `http://host.docker.internal:8446/benchmark`.
- Session: `46600f4f-eb66-4747-898b-05a428eff217`.
- Job: `0208c85b-3f6f-4f55-8956-db3a19c14ead`.
- API/worker readiness, provider health/models, executable contract smoke, and
  target reachability passed.
- `ai_recon` succeeded with two model-selected actions; `httpx_probe` produced
  an authoritative successful run. Recon and analysis phase markers persisted.
- Durable totals: 3 reasoning cycles, 4 model calls, 2 authoritative tool
  runs, 2 model action traces, 0 candidates, 0 validated findings.
- Report: blocked / `review_required`, quality score `0.3333`; Markdown export
  HTTP 200.

### Failure and decision

The canonical `ai_reason` cycle timed out twice at the effective 180-second
watchdog. Both failed calls had zero output bytes and ended as
`all_ai_providers_failed`. The advisory assessment then stopped with
`no_available_capabilities` because analysis had not completed. The zero
findings are inconclusive, not evidence that the benchmark is clean.

**1F remains failed; rating unchanged.** The previous recon-contract gap is
closed in live use. The next fix must reconcile the effective timeout/config
path with phase-aware analysis budgets and improve/verify large analysis
prompt inference, then repeat this exact live protocol.

## PHASE1-EXECUTION-FOUNDATION-PROVIDER-DIAGNOSTICS-2026-09-08

**Type:** live diagnosis plus provider-source hardening
**Scope:** Phase 1 — AI-native architecture — Execution Foundation 1F

### Implemented in Nexus

- Added exact successful tool/input duplicate detection and an explicit
  `no_information_gain` stop reason.
- Preserved explicit local model IDs so Qwen cannot silently route to a stale
  OpenRouter model entry.
- Made configured local notebook transport synchronous by default; real SSE is
  opt-in through `NEXUS_LOCAL_LLM_STREAMING`.

### Implemented in provider source

- Added configurable `NEXUS_PROVIDER_PLAN_MAX_TOKENS` (default 1024),
  `NEXUS_PROVIDER_MAX_REASONING_ATTEMPTS` (default 2), and
  `NEXUS_PROVIDER_MAX_MODEL_VARIANTS` (default 6).
- Kept all retries AI-based; no deterministic action or fabricated evidence is
  created.
- Prefer thinking-disabled structured output on compatible llama.cpp variants,
  and expose effective provider controls through `/health`.

### Verification and live evidence

- Full regression: **411 passed, 9 warnings**; compile, YAML, and diff checks
  passed.
- Live diagnosis closed two Nexus-side blockers in sequence: wrong OpenRouter
  routing, then unsupported local streaming assumption.
- The next sync run reached the local Qwen provider but received
  `InternalServerError` after about 307.6 seconds with zero output bytes and no
  tool run.

### Decision

The remaining blocker is provider/model-side Qwen inference for the larger
analysis prompt. **Phase 1F remains failed and the rating is unchanged.** A
fresh provider deployment from the updated script is required before the next
live acceptance; `/models` or health alone is not sufficient.

## PHASE1-EXECUTION-FOUNDATION-PROVIDER-COMPATIBILITY-2026-09-09

**Type:** provider compatibility hardening
**Scope:** Kaggle llama.cpp structured-output invocation

Cell 3 showed that variant 1, which included `chat_template_kwargs`, was
rejected with `TypeError`, while the executable JSON smoke test still passed.
The provider now caches that capability result, avoids repeating the known
unsupported variant, and reports `chat_template_kwargs_supported` through
`/health`. Grammar/JSON enforcement remains AI-based; no deterministic action
or fabricated evidence was added.

Python compilation, YAML parsing, and `git diff --check` passed. This is not a
live Phase 1F improvement until the updated script is deployed in a fresh
Kaggle runtime. Rating remains unchanged.

## Live acceptance rerun — Phase 1 Execution Foundation — 2026-09-13

**Status:** `live-tested` / `partial`; rating `unchanged`

**Scope:** AI-only foundation acceptance against the authorized local OWASP
Benchmark bridge at `https://host.docker.internal:8444/benchmark/`. This was
not a full pentest or vulnerability-detection evaluation.

**Verification:** 411 full container regression tests passed with 9 existing
warnings; live/readiness endpoints returned 200; local provider health,
models, and executable completion preflight returned 200.

**Live evidence:**

- Forced read-only `httpx_probe`: succeeded.
- Unconstrained AI selection: one reasoning cycle persisted, but the model
  selected optional `Active Recon Target`; the dispatch was typed-skipped with
  `recon_raw_network_disabled` / `raw_network_disabled`.
- Constrained AI selection: session
  `bdd862a6-745c-4570-868a-a501df6dee15`, job
  `1432df1c-f120-4e29-9f18-309497a55bd7`, tool run
  `run_560690e0030c483496c7d1f3e3427eba`; one model call, one reasoning cycle,
  one model action trace, accepted action, and successful `httpx_probe`.

**Decision:** AI-to-dispatch foundation behavior is live-proven for the
exercised read-only path. The overall Phase 1 gate remains partial because
recovery/cancellation/evidence acceptance was not re-run in this short test
and the unconstrained capability selection needs a policy-aware test. Zero
findings were not interpreted as target cleanliness. No rating increase.

## Post-fix live attempt — provider endpoint unavailable — 2026-09-13

**Status:** `blocked` / `unproven`; rating `unchanged`

The policy-aware recon capability filtering patch was rebuilt into the API and
worker. Focused tests passed (50) and the full container regression passed (411
with 9 existing warnings). The subsequent AI-only live acceptance attempt
could not reach model action selection because the container's configured local
provider endpoint (`6598-35-221-56-51.ngrok-free.app`) returned HTTP 404 for
health, models, and completion.

Durable evidence recorded `NotFoundError`, zero output bytes, zero selected
actions, and zero tool runs. This run cannot evaluate the new filtering logic.
It is an external provider URL availability blocker, not a vulnerability result
and not a rating change. Redeploy the provider, update
`NEXUS_LOCAL_LLM_BASE_URL`, recreate API/worker, pass provider preflight, then
repeat the unconstrained AI recon acceptance.

## PHASE1-EXECUTION-FOUNDATION-AI-DISPATCH-2026-09-13-RERUN

**Type:** live acceptance / partial pass for the changed path
**Scope:** Phase 1 — Execution Foundation / policy-aware AI recon dispatch
**Target:** authorized local OWASP Benchmark bridge at
`https://host.docker.internal:8444/benchmark/`
**Provider:** updated local Qwen endpoint; synchronous transport; AI-only
(`deterministic_fallback=false`)

Evidence: session `739ad5b0-ec51-4dd6-9aa8-43117b8521d0`, job
`2dd940e7-197b-4f73-bdc0-b3f27717e3a2`, cycle
`ai_recon_2dd940e7-197b-4f73-bdc0-b3f27717e3a2`, model action trace
`mtrace_5c885f92553b4830bdb246f71ecd0e6f`, and tool run
`run_2533886dc0934364b99c8023dddbca98`.

The provider preflight passed. AI selected the eligible `httpx_probe`; the
action linked to `h1` was admitted, dispatched, and completed with target HTTP
200. No private-IP or raw-network policy rejection occurred.

The updated provider and policy-aware filtering are live-proven for this
bounded read-only case. The complete 1A–1F acceptance remains **not passed**:
recovery/cancellation, dynamic multi-action proof, validation/evidence
acceptance, and report readiness were not exercised. Rating unchanged; zero
findings are inconclusive.

## PHASE1-EXECUTION-FOUNDATION-1F-FULL-RUN-2026-09-13

- Scope: full AI-only Phase 1F acceptance against the authorized local OWASP
  Benchmark bridge.
- Evidence: session `6ac53422-90a3-4218-9c9f-850de87f39f9`; job
  `25609f6e-8d90-4b29-8111-bee6ac5ea436`.
- Provider preflight: passed; Qwen endpoint reachable; deterministic fallback
  disabled.
- Runtime: 807.5 seconds; 22 reasoning cycles (21 succeeded, 1 failed after
  operator cancellation); 19 tool runs (7 succeeded, 12 cancelled).
- Observed tools: HTTPX probe, SQL injection scanner, LFI/RFI scanner, header
  injection tester, SSL/TLS analyzer, and directory bruteforce scanner.
- Durable outcome: job `error`, `phase execution failed: analis`; 0
  candidates; 0 validated findings; report `review_required`, quality
  `0.3333`.
- Root causes exposed: directory-bruteforce approval heuristic falsely blocks
  a local-lab read-only capability; analysis advertises an API tester whose
  `api_url` input cannot be safely bound; SSL/TLS wraps a network error in a
  success-shaped result; planner branch termination after repeated rejection
  is insufficient.
- Safety action: cancelled the run after repeated rejected directory
  bruteforce selections to prevent runaway execution. The final cancellation
  error is not evidence of provider instability.
- Decision: full 1F failed/not passed; rating unchanged; zero findings are
  inconclusive.

## PHASE1-EXECUTION-FOUNDATION-CROSS-LAYER-AUDIT-2026-09-13

- Type: read-only architecture and execution-contract audit; no provider or
  target was run.
- Scope: model output -> planner -> public tool registry -> input binder ->
  local-lab policy -> structured runner -> worker/recovery ->
  validation/evidence -> report gate.
- Static evidence: 411 tests passed with 9 existing warnings; compileall
  passed; 103/103 registered tools audited without registry duplicates or
  missing entries.
- Decision: cross-layer gate **failed** despite the deterministic suite being
  green; live 1F remains blocked and rating is unchanged.
- Findings: three planner/public-registry naming mismatches; capability
  advertisements lack required-input/precondition metadata and expose
  unbindable generic actions; multiple legacy error strings normalize as
  successful observations; the directory-bruteforce approval heuristic
  falsely rejects the configured local-lab read-only capability; rejected or
  unbindable actions can repeat because their signatures are not suppressed;
  and `run_phase1` returns success after recording a phase exception.
- Required order before live testing: canonical capability IDs, executable
  input/precondition descriptors and filtering, typed legacy-failure
  normalization, rejection-loop termination/backtracking, explicit phase
  failure propagation, static regression, provider preflight, then full 1F.

## PHASE1-EXECUTION-FOUNDATION-SIX-GAP-FIX-2026-09-13

- Scope: six cross-layer execution-foundation gaps identified by the
  read-only audit.
- Changes: canonical planner/registry vocabulary; state-aware capability input
  contracts and preconditions; typed legacy failure normalization; precise
  local-lab brute-force classification; terminal suppression of repeated
  rejected/unbindable actions; explicit Phase 1 failure propagation.
- Files: `core/tool_registry.py`, `core/adaptive_planner.py`,
  `core/autonomous_web_pentest.py`, `core/authorized_lab_mode.py`,
  `core/structured_contract.py`, `core/interactive_flow.py`, `api.py`, plus
  focused regression tests.
- Verification: focused **85 passed**; full **424 passed** with 9 existing
  report-export deprecation warnings; compileall, Compose, YAML, registry, and
  diff checks passed; 103 registry entries and 0 registry issues.
- Runtime: API/worker images rebuilt and recreated healthy. No provider or
  target was run in this pass.
- Decision: code/contract gate **passed**; live 1F **not proven**; rating
  unchanged. Provider preflight and full live acceptance remain the next gate.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-2026-09-13

- Type: real AI-only live acceptance against the authorized local OWASP
  Benchmark; fail-closed.
- Session: `a88adce6-1fcd-4c38-bd28-35c1214ffe78`.
- Job: `3e3c5221-bf35-43a7-9ab2-acf0eece32e6`.
- Target: `http://host.docker.internal:8446/benchmark/`, a temporary
  host-local HTTP bridge to the running Benchmark HTTPS container. Bridge
  stopped after the run.
- Provider: configured local Qwen provider, model id `dolphin3-cyber`.
- Result: job `error`; canonical phase `analis` returned `partial`.
- Runtime: 2408.713588 seconds; 49 reasoning cycles (48 succeeded, 1 failed
  with `all_ai_providers_failed`); 57 tool runs (54 succeeded, 3 failed).
- Tools exercised: browser surface extraction, HTTPX, web crawler, SQLi,
  LFI/RFI, header injection, LDAP, XPath, API security, and SSL/TLS.
- Findings: 15 candidates, all `inconclusive`; 0 validated findings; 48 open
  baseline evidence gaps; 0 report claims.
- Report gate: quality `0.3333`, claim grounding `0.0`, validated evidence
  rate `0.0`, redaction passed; markdown/export returned `409
  report_not_ready`.
- Failure detail: final provider failure was persisted only as
  `all_ai_providers_failed`; post-run provider `/models` and executable
  completion both returned `200`, so the exact transient cause is unresolved.
- Additional observed gaps: `/execution/trace` contained only the initial
  recon phase with zero cycles/actions despite durable cycle/tool-run rows;
  candidate evidence IDs were only in metadata and validation rows were not
  linked. SSL/TLS failures were caused by applying TLS analysis to the HTTP
  bridge and were recorded as failures.
- Decision: Phase 1F **failed/not passed**; rating unchanged. Zero findings
  are inconclusive and do not imply the Benchmark is clean.

## Execution-foundation code gate — 2026-09-13

- Scope: close the six audited execution-foundation gaps and the follow-up
  integrity defects found by the prior live run.
- Changes: canonical planner/registry names; bindable capability inputs and
  preconditions; typed legacy failure normalization; precise local-lab
  directory approval; terminal suppression for repeated rejected actions;
  explicit phase-failure propagation; durable execution-trace projection;
  candidate/evidence/validation FK readback; TLS applicability handling; and
  report/export artifact gates.
- Verification: focused execution-foundation/report suite **80 passed**;
  full regression **452 passed** in an isolated 4 GB runner; 9 existing
  `fpdf2` deprecation warnings remain. Compileall, Compose validation, and
  `git diff --check` passed.
- Runtime: final backend and worker images were rebuilt and recreated; both
  are healthy. `/health/live` and `/health/ready` returned `200`, with all
  readiness checks `ok`.
- Note: the 1 GB service test runner exited `137` under full-suite memory
  pressure; the isolated 4 GB run completed successfully. This does not
  change the production service memory limits.
- Decision: code gate passed; no provider or target was started in this gate.
  Phase 1F live acceptance remains pending and the rating is unchanged.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-QWEN-RERUN-2026-09-13

- Type: real AI-only live acceptance; authorized local OWASP Benchmark;
  temporary HTTP bridge used for browser/tool compatibility and stopped after
  completion.
- Session: `4915176c-b445-4e84-bd0d-435677b59364`.
- Job: `893224e2-5533-4bde-ae2f-9d1835a28775`.
- Provider: configured local Qwen/HauhauCS endpoint, model id
  `dolphin3-cyber`; synchronous transport; deterministic fallback disabled.
- Result: job `done` / `Complete`; duration `2522.236908` seconds; job error
  count `0`.
- AI evidence: `13` reasoning cycles, `13` model calls, and `13` reasoning
  model calls, all succeeded; `27` model-action traces; `27` actions; dispatch
  outcomes `17 completed`, `2 accepted`, `8 blocked`.
- Tool evidence: `28` session tool-runs, all succeeded; HTTPX `1`, browser
  surface `11`, SQLi `7`, LFI/RFI `7`, and two phase-marker rows. No
  `private_ip_rejected`, provider, TLS, or typed tool failure occurred on the
  bridge rerun.
- Integrity evidence: execution trace `complete`, empty integrity/query error
  lists, candidate projection `ok`; `28` observations; `12` open evidence
  gaps.
- Findings/report: `0` candidates, `0` validation runs, `0` validated findings;
  report artifact `complete` but `review_required`, quality `0.3333`, claim
  grounding `0.0`, validated evidence rate `0.0`, redaction passed; report.md
  and markdown export both HTTP `200`.
- Decision: execution-foundation path is live-proven for the exercised
  transport/AI/trace/report contracts, but complete Phase 1F remains
  **not proven** because no candidate was produced and the candidate-validation
  path was not exercised. Zero findings do not imply a clean target; rating
  unchanged.

### Post-run diagnosis — zero-candidate root cause

- The Benchmark index was reachable and a raw read-only check found 11 category
  anchors; the first browser extraction agreed. Category pages were also
  extracted with 59–100 testcase links.
- The AI planner nevertheless retained a generic `h1` and repeatedly ran
  root-level SQLi/LFI/RFI actions. It did not close discovered category/testcase
  URLs into endpoint/parameter-specific hypotheses.
- SQLi returned `SAFE`; LFI returned no LFI findings; RFI `200` canary warnings
  lacked remote-content/OOB proof, so deterministic validation correctly did not
  promote them.
- XSS/CSRF and command-injection proposals remained blocked by the available
  approval/precondition path. The final command-injection rejection was
  `capability requires explicit approval`.
- Later root browser observations reported 0 links despite the initial 11,
  exposing a recon actionability/reproducibility inconsistency.

Conclusion: zero candidates came from missing Benchmark testcase traversal and
recon-to-hypothesis/action closure, compounded by repetitive low-information
AI selections—not from candidate projection loss. Candidate projection was
`ok`; zero findings remain inconclusive and rating stays unchanged.

## PHASE1-EXECUTION-FOUNDATION-COVERAGE-HANDOFF-CODE-GATE-2026-09-14

- Scope: close the recon-to-action coverage gap found in the latest real Qwen
  run while preserving AI-only planning and deterministic validation.
- Root cause addressed: concrete recon surface was persisted, but there was no
  durable target-scoped work queue requiring category/testcase/endpoint surface
  to become actionable hypotheses and exact executable bindings.
- Changes: durable `CoverageWorkQueue`; recovery from endpoints, coverage,
  request templates, attack-surface nodes, browser observations, and nested
  locators; exact AI `endpoint_ref` binding; controller-side queue IDs and
  lifecycle/outcome persistence; retry/requeue/terminal accounting; acceptance
  metrics for unresolved and unaccounted work; synchronized Kaggle provider
  contract and executable smoke test.
- Verification: focused suite **70 passed**; full regression **461 passed**;
  9 existing `fpdf2` deprecation warnings; compileall, Compose config, and
  `git diff --check` passed; backend and worker Docker images built
  successfully.
- Live boundary: no provider or target was run in this code gate. Phase 1F
  remains pending live acceptance and rating unchanged.
- Known limits: this validates execution-foundation handoff mechanics, not
  vulnerability detection/recall, authenticated or business-logic chains,
  exploitation/impact, or hidden-label comparison.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-DIRECT-BENCHMARK-2026-09-14

- Type: real AI-only live acceptance; authorized local OWASP Benchmark; direct
  HTTPS container endpoint used because the configured `8446` bridge was not
  listening.
- Preflight: local provider `/models` HTTP `200`; direct Benchmark endpoint
  HTTP `200` from both host and API container; Docker API and worker healthy.
- First job `0d7ac8c0-07ea-4628-814c-e796b8abbd03` was rejected because the
  submission had no session scope context. It is recorded as a procedure
  failure, not a product acceptance result.
- Officially scoped rerun: session
  `29bed80a-8700-4d6f-bf85-66639fa4d50d`; job
  `7ed4dca7-7770-4995-bc7a-7834d34d094a`; `authorization_confirmed=true`,
  explicit private allow rule, `full` preset, autopilot.
- Result: job `error`; `47.698725` seconds; `3` tool errors; canonical recon
  status `partial`; analysis and validation were not entered.
- AI evidence: `1` reasoning cycle and `1` model call succeeded; `1` valid
  model action was persisted and selected `SSL/TLS Analyzer`.
- Tool evidence: the same SSL/TLS action was retried three times and each
  attempt returned `legacy_tool_transport_error` with
  `[Errno 101] Network is unreachable`. Candidate projection was `ok`.
- Findings/report: `0` candidates, `0` validation runs, `0` validated findings;
  report artifact `complete`, `review_required`, quality `0.3333`, claim
  grounding `0.0`. Zero findings are inconclusive.
- Diagnosis: `tools/custom_tools.py` sends the legacy analyzer to port `443`
  via raw `socket.create_connection`, while the authorized Benchmark is on
  `8444`. The AI provider was reachable and produced a valid action; this is
  a local HTTPS capability/transport mismatch plus fail-closed recon
  termination, not evidence of a clean target.
- Decision: Phase 1F **not passed**; rating unchanged. Fix port-aware local TLS
  execution or remove the incompatible legacy capability from the AI contract,
  then rerun the acceptance.

## PHASE1-EXECUTION-FOUNDATION-OUTCOME-REDUCTION-CODE-GATE-2026-09-14

- Type: code gate | execution outcome and acceptance separation.
- Scope: optional tool/phase gaps, hard integrity failures, explicit recovery
  lineage, durable Phase 1F acceptance, and workflow-action finalization.
- Implementation: added the pure `core/execution_outcome.py` reducer; made
  `completed_with_gaps` inspectable without treating it as accepted; kept
  provider/control-plane/persistence failures fail-closed; required recovery
  parent run, target, tool, and session identity to match; routed acceptance
  persistence through the worker repository; finalized dispatched actions for
  partial jobs; retained coverage queue and evidence/report gates.
- Verification: focused **43 passed**; full regression **493 passed**; 9
  existing `fpdf2` deprecation warnings; compileall, YAML, Compose config, and
  `git diff --check` passed; API and worker Docker builds passed.
- Live boundary: no provider or target was executed in this code gate. Phase
  1F remains pending fresh authorized live acceptance; rating unchanged.
- Known limitations: this proves execution and accounting mechanics only. It
  does not prove vulnerability recall, candidate/validation recall,
  authenticated or business-logic coverage, exploitation/impact, or hidden
  ground-truth accuracy.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-FULL-DIRECT-BENCHMARK-2026-09-14

- Type: authorized AI-only live acceptance; full preset; deterministic
  fallback disabled.
- Session/job: `406cad07-bc26-499b-a419-86b07b5bc3f6` /
  `2c448c64-d685-4ffc-8383-4e76b122f087`.
- Target: direct allowlisted HTTPS Benchmark endpoint on port `8444`; the
  configured `8446` bridge was unavailable. Provider `/models` and completion
  preflight returned HTTP `200`.
- Result: job `partial`, acceptance `fail`, with no hard tool errors. Durable
  evidence: 15 successful AI reasoning cycles/model calls, 16 model-action
  traces, 13 successful tool-runs, and complete trace projection.
- Exercised tools: `httpx_probe`, port-aware `SSL/TLS Analyzer`, browser surface
  extraction, and `API Security Tester` on a concrete testcase.
- Candidates: 3 (`Missing Rate Limiting`, `Missing Authentication`,
  `Self-Signed Certificate`); all `inconclusive`; 0 validated findings.
  Validation rows existed, but all had `canonical_validation=false` and no
  canonical validation trace.
- Acceptance failures: recovery fixture/link absent; coverage queue had 270
  items with 269 unresolved/queued; 12 repeated command-injection proposals
  were blocked by approval requirements; 15 evidence-link gaps remained open;
  report was `review_required` with quality `0.3333` and grounding `0.0`.
- Consistency issue: generic coverage readback showed 164 tested rows while
  the acceptance queue still showed 269 unresolved items. Queue state is the
  authoritative gate until this mismatch is resolved.
- Decision: Phase 1F **not passed**; rating unchanged. Provider reachability
  and execution-foundation mechanics improved, but coverage closure and
  grounded canonical validation are still unproven.

## PHASE1-EXECUTION-FOUNDATION-BLOCKER-CLOSURE-CODE-GATE-2026-09-15

- Type: code gate only; live provider and target explicitly not run.
- Root causes addressed: queue status/count mismatch; pre-dispatch rejection
  invisibility; repeated approval-blocked proposal spin; and recovery gate
  incorrectly requiring a recovery fixture when no retryable failure occurred.
- Implementation: separated `unaccounted` from unresolved debt; persisted
  dispatch-rejection diagnostics on the target-scoped queue; fed rejection
  class/reason/signature into the next AI context; allowed one bounded replan
  after a new rejection and stopped on a repeated identical suppression; made
  the recovery acceptance check not-applicable when no retryable failure exists.
- Validation: **73 targeted tests passed**; **497 full-regression tests
  passed**; 9 existing `fpdf2` deprecation warnings; Python compile, YAML
  parsing, `docker compose config`, `docker compose build
  pentest-ai-backend nexus-worker`, and `git diff --check` passed.
- Live boundary: Phase 1F remains pending. This code gate does not prove queue
  closure, canonical candidate validation, report readiness, vulnerability
  recall, or a clean target. Rating unchanged.

## PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-DIRECT-BENCHMARK-2026-09-15

- Type: authorized live acceptance attempt; full preset; AI-first; deterministic
  fallback disabled.
- Session/job: `b93cdbda-3fc7-4a52-b63d-74d459687ca2` /
  `267aba7e-2270-4566-bfc6-4717ec7d8391`.
- Target: direct `https://host.docker.internal:8444/benchmark/`; configured
  `8446` bridge unavailable. Direct target returned HTTP `200` from the
  available local Benchmark service.
- Provider: local provider was reachable; `47` durable model calls used model
  `dolphin3-cyber`; no deterministic planner fallback was used.
- Outcome: cancelled after a confirmed no-progress loop. The controller
  recorded `47` reasoning cycles, `46` model-action traces, `46` dispatch
  outcomes, and `47` tool runs. One tool run was only the `phase:recon`
  narrative; `46` tool runs failed with `private_ip_rejected`.
- Candidates/validation: `0` candidates, `0` validation runs, `0` validation
  checks, `0` validation traces, and `0` acceptance events. Trace integrity was
  complete and candidate projection was OK. The result is inconclusive, not a
  clean-target result.
- Report: unavailable by design for the cancelled status (`409
  report_not_ready`).
- Root cause: the local-lab authorization did not propagate to the safety-kernel
  boundary for `host.docker.internal` (`local_lab_bounds_applied=false`), so
  real tools were rejected before producing evidence. The AI model was
  participating; provider contract failure was not the blocker here.
- Additional code signal: repeated terminal non-retryable tool failures still
  allowed the AI loop to select further actions, demonstrating that the
  no-progress stop path is incomplete for this failure path.

Decision: Phase 1F **not passed**; rating unchanged. This is evidence of
durable AI participation and typed failure accounting, not evidence of
vulnerability absence or successful coverage.

## PHASE1-SCOPE-PROPAGATION-UNIFICATION-P0-CODE-GATE-2026-09-15

- Type: code gate only; live provider and target explicitly not run. Docker
  image built (`nexus-p0-verify`); running containers not recreated.
- Root causes addressed (all from EVENT-029 live evidence):
  1. Split lab-authorization definitions: `issue_preapproval` approved on
     yaml origin alone while the kernel and recon mission required an
     explicit session rule with `allow_private:true` — half-authorized runs
     with `local_lab_bounds_applied=false` and 46x `private_ip_rejected`.
  2. Dead caller-side `allow_private` flag in `StructuredToolRunner` and
     Playwright browser guard, silently ignored by the kernel anti-SSRF path.
  3. TS `isLocalLabTarget` narrower than backend `_is_local_lab_target`
     (missing `.local/.test/.internal/.invalid`).
  4. `phase:recon` narrative persisted as `succeeded` while underlying tools
     failed.
  5. No fast stop for repeated terminal policy/scope failures (47-cycle loop).
- Implementation:
  - `core/authorized_lab_mode.py`: `is_local_lab_scope()` +
    `is_authorized_lab_target()` single truth; `issue_preapproval`
    fail-closed without the explicit session rule.
  - `core/recon_orchestrator.py`: mission gate delegates to the shared scope.
  - `core/structured_runner.py`, `tools/playwright_tools.py`: caller flag
    removed; kernel is the sole egress authority.
  - `frontend-pentest/app/page.tsx`: hostname definition aligned.
  - `core/session_store.py`: `create()` fail-fast for local targets without
    the private opt-in.
  - `api.py`: phase narrative inherits authoritative status.
  - `core/autonomous_web_pentest.py`: consecutive terminal-failure stop
    (threshold 5 via `terminal_failure_stop_threshold`), idle resets only
    on success, streak resets on evidence/coverage progress.
  - New config knob: `autonomous_web_pentest.terminal_failure_stop_threshold`.
- Validation: focused suites green; **500 full-regression tests passed, 0
  failed**; 9 existing `fpdf2` warnings; compile, YAML, `git diff --check`
  passed; backend image built.
- Live boundary: Phase 1F remains pending. This code gate does not prove
  queue closure, canonical candidate validation, report readiness,
  vulnerability recall, or a clean target. Rating unchanged. Next live run
  must use a fresh session carrying the explicit lab rule.

## PHASE1-P1-HARDENING-CODE-GATE-2026-09-15

- Type: code gate only; live provider and target explicitly not run. Docker
  image built (`nexus-p1-verify`); running containers not recreated.
- P1-6 transport: 56-file audit found zero raw egress; 3 DNS call sites
  moved to `guarded_dns.resolver` (`shodan_censys_tools` x2,
  `auth_recon_tools` ASN mapper); `GuardedResolver.gethostbyname_ex` added;
  new AST gate `test_tools_use_only_guarded_transport`.
- P1-7 TLS/ports: `analyze_ssl_tls` verified port-aware (no change);
  `scan_port` returns `raw_network_gated:<port>` for non-80/443 without the
  raw-network worker; `recon_target` reports the gated list honestly.
- P1-8 preflight: `describe_model_routing()` + cycle-1
  `model_routing_unresolved` adaptation event on fallthrough.
- P1-9 E2E: `tests/test_local_lab_scope_end_to_end.py` — ephemeral fixture
  + real runner + real kernel + real mission gates, both polarities.
- Validation: **506 full-regression tests passed, 0 failed** (500 prior + 6
  new: 5 E2E + 1 AST gate); 9 existing `fpdf2` warnings; `git diff --check`
  clean; backend image built.
- Live boundary: Phase 1F remains pending; rating unchanged. P0+P1 audit
  code work is complete; next is the live 1F run per the handoff checklist.

## PHASE1-P2-GATE-REALISM-CODE-GATE-2026-09-15

- Type: code gate only; live provider and target explicitly not run. Docker
  image built (`nexus-p2-verify`); running containers not recreated.
- P2-10: `dynamic_execution_proven` requires information gain (session +
  per-phase), not volume. Simulation-proven on both shapes.
- P2-11: queue closure no longer permanently blocked by one flaky
  failed/blocked item; closure measured feasible (~35 bounded vs ~300
  unbounded). New closure tests (pass with accounted debt, fail with
  runnable remaining).
- Validation: **508 full-regression tests passed, 0 failed** (506 prior + 2
  new); 9 existing `fpdf2` warnings; `git diff --check` clean; backend
  image built.
- Live boundary: Phase 1F remains pending; rating unchanged. P0+P1+P2 audit
  code work is complete; next is the live 1F run per the handoff checklist.

## PHASE1-CONTRACT-CEILING-FIX-2026-09-15

- Type: post-live bugfix from run `de7d94cd` (101 cycles, zero rejections,
  crash on `search_depth=101`). No live execution in this pass; image built.
- Fix: depth/attempt/fallback/latency/score clamps, sentinel exclusion,
  telemetry caps, bounded live config (40 cycles / 2700s / threshold 5).
- Validation: **511 passed, 0 failed**; diff/YAML/compose clean; image
  `nexus-p1fix-verify` built.
- Live boundary: Phase 1F remains pending; rating unchanged. Next is a
  fresh bounded live 1F rerun.

## PHASE1-EXECUTION-FOUNDATION-LIVE-PASS-2026-09-15

- Type: live acceptance PASS, run by codex (`3dca1c21` / `cfad0931`),
  independently verified via Supabase readback in this session.
- Evidence: job `succeeded` + attempt `succeeded`; 43/43 tool runs
  succeeded with zero error codes; 42 cycles/calls, 41 traces/actions;
  90 observations; 6 inconclusive candidates; 94 inconclusive validation
  runs; queue 3/3 completed; report artifact present; durable acceptance
  event status `pass` with all 16 checks PASS.
- Scope honesty: narrow surface (4 tools, 3 queue items). Foundation pass
  only; Phases 2–7 unproven.
- Decision: **Phase 1 Execution Foundation PASSED**. Capability scores
  unchanged pending phase-specific evidence.

## PHASE2-AI-NATIVE-ARCHITECTURE-CODE-GATE-2026-09-16

- Type: code gate only; no provider, target, or live job was started.
- Implemented P2-A/P2-B: role-aware routing and allowlists, dynamic context
  and completion budgets, semantic retry, structured reasoning, and durable
  role/model/action traces.
- Implemented P2-C/P2-D: scan/attack/mission/session context, AJAX/passive/
  technology/insertion-point wiring, typed identity differential, business
  logic, race, OOB, retest, proof, and validation projections. Dedicated
  XPath/LDAP/NoSQL policies reject title/summary-only signals.
- Implemented P2-E/P2-F/P2-G: repeat/mentor/reflector/summarizer controls,
  per-cycle role budgets, plan patches, runtime adaptation,
  cancel-to-waiting, fixed-order XML envelope, registry, config, and harness.
- Verification: **560 full-regression tests passed, 9 existing warnings**;
  proof/injection subset **17 passed** and complete Phase 2 focused suite
  **30 passed**; compile, YAML, Compose config, and `git diff --check` passed.
  Full collection caught and verified
  a missing `Any` import during the pass.
- Docker builds for `pentest-ai-backend` and `nexus-worker` passed after the
  local daemon became available.
- Runtime preflight after recreate: backend and worker healthy, restart count
  0; `/health/live` 200 and `/health/ready` 200 with config, Supabase,
  durable schema, and Phase 1 acceptance schema `ok`.
- Decision: Phase 2 live acceptance is not proven; rating unchanged. Next is
  provider/authorized-lab preflight followed by the dedicated live gate.
- Audit scaffold: `docs/audits/phase2/` prepared and marked
  `TEMPLATE_NOT_EVIDENCE`; it will be filled only from the fresh live run and
  independently verified afterward.

## PHASE2-PUNCHLIST-CLOSURE-2026-09-16

- Type: code fixes for 10 audit deviations vs `docs/PHASE2_PLAN_RATA_KANAN.md`.
- Surface: naabu/log/csv restored, denied-list back to 26, `_infer` cleanup fix.
- Runtime: validator/refiner bindable, admit fail-closed (stamped/legacy/unstamped
  paths), oob_policy wired, YAML blocks restored, graphql/param budgets live,
  AI-backed reflector, gateway role+fewshot+retry variant, 6 role-lock tests,
  matrix check scoped to harness roles.
- Validation: **566 passed, 0 failed**; diff/YAML clean.
- Live boundary: Phase 2 live acceptance not run; rating unchanged.