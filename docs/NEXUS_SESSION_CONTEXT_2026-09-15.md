# Nexus Session Context Archive — 2026-09-15

## Purpose

This file is a durable, structured archive of the Nexus discussion and work
record available in the current chat session. It is intended to prevent loss
of context between runs, clients, model restarts, and future upgrades.

It records decisions, requirements, architecture terminology, code-side work,
provider deployment history, test evidence, errors, live-run identifiers,
diagnoses, and the remaining work. It is a context archive, not a replacement
for source code, the scorecard, or the durable execution trace in Supabase.

## Security and fidelity note

- Secret values, API keys, Hugging Face tokens, ngrok auth tokens, and bearer
  credentials are intentionally omitted. The chat contained code that reads
  these values from notebook secrets/environment variables, but not their
  values. Never copy secret values into this file.
- Ephemeral public tunnel URLs are omitted or described as redacted. They are
  runtime endpoints, not stable project configuration.
- Exact live IDs, target ports, statuses, error codes, and measured counts are
  retained because they are needed for reproducibility and diagnosis.
- This archive summarizes the complete available working context rather than
  duplicating every pasted notebook line verbatim. The pasted notebooks remain
  deployment input; the canonical implementation remains in the repository.

## 1. User intent and working agreements

The project goal is an AI-native autonomous web/API penetration-testing system
called Nexus. The intended experience is closer to an experienced pentester:
the AI receives a goal, understands the target and the objective, performs
reconnaissance, creates hypotheses, selects tools dynamically, interprets
results, adapts its strategy, retests interesting behavior, and only reports
findings when evidence and impact are reproducible.

The user repeatedly clarified these priorities:

- Maximum useful coverage is preferred over a minimum acceptance checklist.
- Testing must be real, not only smoke tests, surface runs, or successful job
  status checks.
- AI creativity and dynamic reasoning must not be replaced by a large
  hardcoded deterministic pentest engine.
- Safety, scope, auditability, crash protection, timeout/deadline handling,
  and emergency stop are still operational requirements. User approval alone
  must not silently authorize an unintended target.
- Candidate findings are not validated findings. A tool success is not a
  finding. A completed job is not a passing acceptance gate.
- A zero-finding run is inconclusive unless the evaluator proves that the
  target surface was adequately covered and the finding/validation pipeline
  was exercised.
- No sugarcoating: a score changes only after the written exit criteria and
  live evidence pass. Code volume, a model HTTP 200, or a successful smoke
  test never increases the score automatically.
- Every upgrade, test, bug, gap, decision, and result must be written to the
  project handoff, upgrade ledger, scorecard, event log, and persistent
  context where appropriate.

## 2. Canonical roadmap

The canonical phase names were corrected during the conversation after several
earlier naming mix-ups:

| Phase | Meaning |
| --- | --- |
| Phase 0 | Create and freeze the written scorecard baseline |
| Phase 1 | Change the architecture to AI-native |
| Phase 2 | Test reconnaissance |
| Phase 3 | Test vulnerability analysis |
| Phase 4 | Test exploitation and impact |
| Phase 5 | Test final reporting |
| Phase 6 | Compare the final result with the frozen baseline |

Phase 1 is the large architecture-change phase. Its first sub-phase is
**Phase 1 — Execution Foundation**, divided into 1A–1F:

- **1A — Transport and scope:** the authorized local lab can be reached by the
  actual tool boundary; target scope is canonical and no unintended
  private_ip_rejected occurs for an explicitly authorized lab.
- **1B — Dynamic execution:** no arbitrary fixed eight-action ceiling; the
  controller uses dynamic action/budget/deadline handling.
- **1C — Tool execution semantics:** failures, partial results, cancellations,
  skips, and pre-dispatch rejections are typed and durably observable.
- **1D — AI observability:** reasoning cycles, model calls, model action traces,
  hypotheses, and dispatch outcomes survive durable readback.
- **1E — Validation and evidence integrity:** candidate status, validation rows,
  canonical validation traces, evidence linkage, and report status agree.
- **1F — Live acceptance:** the complete Execution Foundation acceptance run
  with the AI provider and authorized target is executed and scored.

The current authoritative conclusion is that Execution Foundation is **not
passed**. Some code gates are green and AI participation is proven in the
latest attempt, but 1A/1F live tool execution and acceptance are not proven.

## 3. Evaluation rules and scorecard decisions

The written scorecard is the source of truth for ratings. Its rules include:

- baseline is immutable;
- run records are append-only;
- gold labels stay hidden from Nexus and are used only by the evaluator;
- code changes do not automatically raise a score;
- partial, inconclusive, and unproven states are not passes;
- validated recall/precision, false positives, coverage, evidence quality,
  adaptive recovery, impact proof, and report quality must be measured with
  actual evidence;
- if new evidence contradicts an earlier score, the score may decrease;
- runs with different target classes, model availability, scope, or evaluator
  versions are not directly comparable.

The scorecard files and baseline history were maintained throughout the work.
The current run did not change the rating.

## 4. OWASP Benchmark and lab-test discussion

The conversation compared OWASP Benchmark, crAPI, Juice Shop, DVWA, and
WebGoat:

- OWASP Benchmark was identified as the most structured calibration target for
  objective precision, recall, false-positive, and false-negative measurement.
- crAPI was identified as a better autonomous-pentester test for API auth,
  identity, object ownership, multi-step workflows, and business logic.
- The user ultimately used the OWASP Benchmark local service for the current
  Execution Foundation acceptance attempt.
- OWASP Benchmark is not enough to measure the entire autonomous pentester
  vision; authenticated workflows, business logic, impact, browser behavior,
  and attack-chain coverage need later phases.

The test target used in the latest live attempt was the direct local Benchmark
endpoint:

~~~text
https://host.docker.internal:8444/benchmark/
~~~

The configured local bridge was:

~~~text
http://host.docker.internal:8446/benchmark/
~~~

The bridge was unavailable, so the direct 8444 endpoint was used. The direct
target returned HTTP 200, but the actual Nexus tool boundary rejected it.

## 5. Architecture concepts discussed

### AI-native versus deterministic planning

The user questioned whether deterministic planning should exist at all. The
settled distinction is:

- the AI should own goal interpretation, task/subtask generation, hypotheses,
  tool selection, payload ideas, result interpretation, adaptation, and
  retesting;
- deterministic code should enforce scope, approvals, tool contracts,
  evidence identity, validation, accounting, deadlines, cancellation, and
  crash protection;
- deterministic fallback is disabled for the AI-only live acceptance path;
- deterministic safety and evidence boundaries are not intended to replace AI
  reasoning.

The user also discussed task-centric versus proof-centric behavior. The
desired controller is task-centric for exploration and adaptive execution,
but proof-centric for promoting a candidate to a validated finding. An initial
task list must not prevent the AI from discovering and pursuing a better route
when new observations change the plan.

### Full pentest behavior

The intended eventual chain is:

~~~text
goal -> recon -> surface/graph -> hypotheses -> tool actions
     -> observations -> adaptive replanning -> retest
     -> reproducible evidence -> validation -> impact -> report
~~~

The latest live attempt did not reach the evidence stage because the safety
kernel rejected tool dispatches before tools could interact with the target.

## 6. Code-side upgrades recorded before the latest live run

The repository underwent multiple architecture and execution-foundation
passes. The major changes discussed and recorded include:

- dynamic AI-first reasoning gateway and model registry integration;
- AI action contracts with action type, tool name, hypothesis ID, target,
  evidence references, risk, side-effect class, and expected observations;
- no deterministic fallback in the AI-only path;
- durable reasoning cycles, model calls, model action traces, hypotheses,
  adaptations, dispatch outcomes, tool runs, evidence gaps, and validation
  traces;
- typed execution outcomes for succeeded, failed, partial, skipped, and
  cancelled actions;
- worker-owned terminal job status and durable application-terminal events;
- dynamic action/budget handling rather than a silent fixed eight-action loop;
- adaptive reasoning timeout/deadline handling, provider slot locking,
  cooldown, disabled blind retries, and stream-to-sync behavior;
- prompt compaction that preserves recent and evidence-bearing context;
- candidate persistence before validation persistence;
- canonical validation requiring durable successful validation evidence/checks;
- session-scoped evidence and cross-session candidate identity checks;
- coverage work queue accounting separating unresolved debt from unaccounted
  work and avoiding double-counting inconclusive items;
- durable diagnostics for admission, precondition, tool-resolution,
  input-binding, coverage-handoff, and other pre-dispatch rejections;
- runtime rejection feedback to the next AI cycle;
- report generation that fails closed when evidence or phase integrity is not
  sufficient;
- live and offline benchmark configurations kept separate.

The relevant implementation areas include, among others:

- api.py
- core/autonomous_web_pentest.py
- core/reasoning_gateway.py
- core/model_registry.py
- core/coverage_work_queue.py
- core/phase1_acceptance.py
- core/execution_outcome.py
- core/interactive_flow.py
- config/pentest_config.yaml
- the durable Supabase migrations and execution repositories

## 7. Code-gate verification history

The code-only gate immediately before the latest live run recorded:

- targeted queue/autonomous/acceptance/evidence suite: **73 passed**;
- full regression: **497 passed**;
- existing warnings: **9 fpdf2 deprecation warnings**;
- Python compilation: passed;
- YAML parse: passed;
- docker compose config: passed;
- Docker images for pentest-ai-backend and nexus-worker: built;
- git diff --check: passed;
- no provider or target was run during that code-only gate.

Earlier code-side records also reported 398, 400, 409, 493, and 497 passing
regression counts at different checkpoints. Those counts are historical and
must not be conflated with the latest live acceptance result.

The code gate proves local implementation/regression contracts. It does not
prove live scope propagation, vulnerability recall, evidence production,
canonical validation, coverage closure, or report quality.

## 8. Local AI-provider deployment history

The user deployed local models from Kaggle and Google Colab and exposed them
through an OpenAI-compatible FastAPI provider and an ephemeral tunnel. The
provider was expected to serve Nexus reasoning JSON, not to decide validation.

### Provider contract requirements

The provider code was repeatedly adjusted to:

- return exactly one JSON object with hypotheses, actions, and stop;
- reject Markdown and <think> blocks;
- require non-empty hypothesis claims;
- require executable actions to include action_type, tool_name, and
  hypothesis_id;
- use only tools listed by Nexus in the request;
- use only supplied observations/evidence references;
- never invent endpoints, evidence IDs, severity, impact, or validated status;
- parse the request contract dynamically (available_tools,
  available_capabilities, required_action_types, and
  require_executable_action);
- require a non-empty executable plan when the request demands one;
- ensure each action hypothesis ID matches a hypothesis in the same response;
- use grammar-constrained JSON where supported, then compatible structured
  output variants, without deterministic pentest planning;
- keep model output parsing strict enough that invalid JSON is visible rather
  than silently treated as a valid plan;
- support stream=True/SSE where the current provider build allows it, with
  synchronous fallback for compatible builds;
- compact prompts to fit model context while preserving useful recent/tool
  observations;
- keep inference serialized with a provider slot lock.

### Model and runtime issues observed

The notebook deployment history included these concrete errors and fixes:

- missing os/imports and notebook Markdown artifacts in pasted cells;
- Kaggle/Colab package resolver conflict warnings involving preinstalled
  bigframes, google-adk, google-colab, pandas, requests, numpy, numba,
  moviepy, decorator, gradio, and related packages;
- nvidia-smi: command not found when the notebook runtime had no GPU;
- libcudart.so.12: cannot open shared object file;
- libcuda.so.1: cannot open shared object file;
- ModuleNotFoundError: No module named llama_cpp;
- ModuleNotFoundError: No module named diskcache;
- long source builds for llama-cpp-python when a compatible CUDA wheel was
  not immediately available;
- successful CUDA recovery showing two Tesla T4 GPUs and GPU offload ready;
- model download/load of the HauhauCS Qwen GGUF Q4 file, approximately 17.9G;
- context configurations discussed between 8192, 12288, and 16384 tokens;
- max completion values discussed between 512, 1024, 2048, and 4096;
- TypeError for an unsupported chat_template_kwargs invocation variant;
- HTTP 404 for a tunnel /health check when the tunnel/server lifecycle was
  stale or mismatched;
- provider output with hypotheses_not_array;
- provider output with stop_triggered_not_boolean;
- model_output_not_valid_nexus_json;
- malformed JSON with Expecting ',' delimiter because the model omitted a
  comma between fields;
- eventual successful smoke tests with HTTP 200 for health, models, and
  completion, including an executable action linked to httpx_probe.

The successful provider smoke test proved that the local model could answer
the Nexus contract. It did not prove that the provider could find or validate
a vulnerability, and it did not prove that the Nexus tool safety boundary
would accept the local target.

### Model identity note

The provider notebook exposed different model aliases during iteration,
including Dolphin/Qwen-compatible IDs. In the latest durable live trace the
effective model ID was dolphin3-cyber; the actual local weights were not
inferred from the trace and should not be guessed from the alias. The provider
was reachable enough to produce durable AI decisions in the latest run.

## 9. Historical live-testing findings

Several earlier runs were discussed before the current attempt:

- Earlier crAPI shadow/strict runs exercised bounded workflows but produced
  zero candidates/validated findings because local private-target transport,
  browser/tool contract failures, and non-destructive policy applicability
  prevented useful evidence.
- A prior direct Benchmark run on 2026-09-14 reached the provider and AI path,
  produced 15 successful reasoning cycles, 16 model-action traces, 13
  successful tool runs, and 3 candidates. All 3 candidates were inconclusive;
  canonical validation was false, and validated findings were zero.
- That prior run also reported a coverage queue with 270 items, only 1
  completed and 269 queued/unresolved, repeated blocked command-injection
  proposals, open evidence gaps, report review_required, quality 0.3333,
  and claim grounding 0.0.
- A readback mismatch existed between a generic coverage endpoint and the
  authoritative queue. This led to the queue-accounting code work recorded in
  the code gate.

These historical results were never interpreted as evidence that the target
was clean. They were evidence of incomplete execution, evidence, or
validation.

## 10. Latest live run — authoritative record

### Preflight

Before starting the latest run:

- API /health/live: HTTP 200;
- API /health/ready: HTTP 200;
- API container: healthy;
- worker container: healthy;
- direct Benchmark target on host port 8444: HTTP 200;
- configured 8446 bridge: unavailable/connection refused;
- local provider endpoint and completion preflight: reachable;
- effective reasoning configuration: AI-first with deterministic fallback
  false;
- no credentials, mutation permissions, or authenticated identity matrix were
  supplied in this run.

### Identifiers and scope

- Session ID: b93cdbda-3fc7-4a52-b63d-74d459687ca2
- Job ID: 267aba7e-2270-4566-bfc6-4717ec7d8391
- Target: https://host.docker.internal:8444/benchmark/
- Goal: full authorized OWASP Benchmark Execution Foundation acceptance;
  traverse discovered surface, choose admissible AI actions, preserve durable
  traces/evidence, and validate only reproducible findings.
- Preset: full; auto_pilot=true; assessor enabled; local-lab authorization
  requested; deterministic fallback disabled.

### Measured durable result

The run began at approximately 2026-09-14T18:10:51Z and was cancelled at
approximately 2026-09-14T18:35:33Z, around 24 minutes 42 seconds later.
The local calendar date was 2026-09-15.

- Job status: cancelled;
- cancellation was requested through the durable job cancellation endpoint
  after a repeated no-progress pattern was confirmed;
- reasoning cycles: 47;
- reasoning model calls: 47;
- model action traces: 46;
- dispatch outcomes: 46;
- tool runs: 47;
- successful tool runs: 1;
- failed tool runs: 46;
- observations: 1;
- candidates: 0;
- validation runs: 0;
- validation checks: 0;
- validation traces: 0;
- candidate/evidence links: 0;
- Phase 1 acceptance events: 0;
- trace integrity: complete;
- candidate projection: ok;
- persistence/query errors: 0.

The one successful tool run was the phase:recon narrative. It was not an
evidence-producing recon tool success. The actual selected tool runs were
blocked before reaching the target.

Tool-name distribution included:

- API Security Tester: 29;
- browser_extract_surface: 10;
- browser_screenshot: 3;
- httpx_probe: 2;
- browser_check_security_headers: 1;
- misconfiguration_scanner: 1;
- phase:recon: 1.

All 46 failed tool runs carried:

~~~text
private_ip_rejected
~~~

The last AI cycle failed with all_ai_providers_failed during the cancellation
window, which accounts for 47 model calls versus 46 model action traces. The
dominant run failure was still the tool-boundary rejection, not invalid model
JSON or lack of durable AI participation.

### Report/export behavior

The report and export endpoints returned HTTP 409 with report_not_ready after
the cancellation. This was correct for a cancelled, non-reportable job; no
report was treated as a passing report result.

## 11. Latest live diagnosis

The direct target was reachable from the host/container environment, but the
authorized local-lab scope did not propagate to the same safety-kernel
boundary used by the actual tools. The durable recon handoff recorded:

~~~text
local_lab_bounds_applied=false
~~~

Therefore the execution sequence was effectively:

~~~text
AI model chooses action
        -> Nexus admits action
        -> safety kernel sees host.docker.internal as private/local
        -> private_ip_rejected
        -> no request/response evidence
        -> no candidate or validation
~~~

This is primarily a Nexus scope/transport integration problem, not a proof
that the local model is incapable. The model successfully participated in 47
durable calls and produced 46 durable action traces.

A second issue was exposed by the live run: after repeated non-retryable
private_ip_rejected results, the controller continued allowing the AI to
select more actions instead of terminating or forcing a materially different
route. The earlier code intended to suppress this class, but the live evidence
shows that the runner-level failure path still bypasses the intended
no-progress stop behavior.

A third issue is semantic: phase:recon was recorded as succeeded while its
underlying httpx_probe failed. A phase narrative must inherit or aggregate
the real tool outcome; otherwise a phase can appear successful without usable
evidence.

## 12. Current Phase 1 status

| Area | Current evidence | Status |
| --- | --- | --- |
| 1A transport/scope | Direct target HTTP 200, but 46 tool dispatches rejected and local_lab_bounds_applied=false | Not passed |
| 1B dynamic execution | Code/regression evidence exists; latest live run did not establish useful coverage | Not fully accepted |
| 1C tool semantics | Typed private_ip_rejected failures durably recorded | Code/live partial, not full acceptance |
| 1D AI observability | 47 durable model calls and 46 action traces | Proven for this run |
| 1E validation/evidence | No candidates, validation rows, or evidence links reached | Not proven |
| 1F live acceptance | Cancelled before acceptance event; report not ready | Not passed |

Overall: **Phase 1 Execution Foundation remains not passed.** The rating is
unchanged. Zero findings are inconclusive.

## 13. Work done in the current turn

The user requested a live test after updating the provider URL and recreating
the Docker backend/worker. The following actions were performed:

1. Reused the existing live session/job; no duplicate job was created.
2. Polled the job, trace, tool runs, candidates, events, report, and export
   endpoints.
3. Confirmed AI participation, typed failures, durable trace integrity, and
   the repeated no-progress pattern.
4. Requested durable job cancellation to prevent a runaway 120-minute loop.
5. Re-read final job/trace/candidate/event/report state.
6. Verified API live/ready health remained HTTP 200 and the worker/backend
   containers remained healthy.
7. Appended the live result to the project handoff, upgrade ledger, event log,
   context memory, and scorecard.
8. Verified scorecard YAML parsing and git diff --check.

No code fix was applied in this current turn. The live run was an evaluation
of the existing code after the previous code-gate changes.

## 14. Remaining blockers and next work

Before starting another Phase 1F live run, the next code pass must address:

1. **Local-lab scope propagation**
   - Carry the explicit session/local-lab authorization from API/job config
     through the worker, runner, target normalization, and safety kernel.
   - Make the same canonical target identity (scheme, host, port, and path)
     available to scope validation and every tool adapter.
   - Ensure host.docker.internal:8444 is treated as an authorized lab only
     when the session allow rule explicitly matches it.
   - Keep unapproved private/link-local targets rejected.
   - Add a live-like regression that proves the actual runner, not only a pure
     helper, reaches a local-lab tool.

2. **Terminal non-retryable failure handling**
   - A private_ip_rejected policy failure is not retryable.
   - Feed the rejection into the queue and AI context once, then either stop
     the affected branch or require a materially different admissible target
     strategy.
   - Do not allow fresh action IDs to evade suppression when the tool, target,
     failure class, and evidence state are unchanged.
   - Prove with a live-like test that the controller terminates/replans rather
     than looping dozens of cycles.

3. **Phase narrative integrity**
   - Derive phase:recon status from the authoritative underlying tool/phase
     result.
   - A narrative row may summarize a phase, but must not convert a failed
     required tool into a successful phase.

4. **Fresh acceptance rerun**
   - Repair or intentionally bypass the unavailable 8446 bridge only through
     an explicit scope/config decision; do not silently change targets.
   - Restart/recreate the provider and backend/worker only after code changes.
   - Run the full Phase 1F acceptance with the provider online.
   - Require real tool evidence, queue accounting, canonical candidate
     validation, and report readiness before evaluating the score.

5. **Model decision**
   - Do not change the model first based on this run. The provider participated
     successfully enough to produce durable decisions.
   - Reassess model quality only after tool transport and scope are fixed and
     the model receives real observations. A model cannot discover findings
     from a target it is never allowed to reach.

## 15. Canonical artifacts

The project records related context in:

- docs/PROJECT_HANDOFF.md — operational handoff and current state;
- docs/NEXUS_UPGRADE_LEDGER.md — append-only upgrade decisions and evidence;
- docs/NEXUS_EVENT_LOG.md — append-only event/test/bug/fix log;
- docs/NEXUS_CONTEXT_MEMORY.md — persistent architecture and roadmap memory;
- docs/NEXUS_SCORECARD.yaml — frozen baseline and append-only score records;
- this file — session-level context archive for 2026-09-15.

The latest live record is represented by:

~~~text
PHASE1-EXECUTION-FOUNDATION-LIVE-ACCEPTANCE-DIRECT-BENCHMARK-2026-09-15
EVENT-2026-09-15-029
session=b93cdbda-3fc7-4a52-b63d-74d459687ca2
job=267aba7e-2270-4566-bfc6-4717ec7d8391
~~~

## 16. Resume protocol for the next session

When resuming Nexus work, read this file and the five canonical artifacts
above before changing code or starting a live test. Then:

1. Confirm the current working directory and Git branch.
2. Read the current source/config/test state; do not trust an old chat claim
   over current code and durable readback.
3. Verify whether the provider and Benchmark target are currently online.
4. Check that the current job/session IDs are not still running before creating
   a new job.
5. Fix the local-lab scope boundary and terminal rejection loop first.
6. Run focused regression and full regression.
7. Recreate backend/worker and run health/readiness checks.
8. Perform a fresh live 1F acceptance run.
9. Record actual counts and acceptance outcome; do not raise the rating merely
   because the code or model changed.

## Final standing conclusion

Nexus is materially further along than a smoke-test-only system: the latest
run proves live AI participation, durable model/action telemetry, typed tool
failure persistence, and healthy API/worker infrastructure. It is still not a
passing autonomous pentester acceptance because the actual tool boundary cannot
reach the authorized local Benchmark, no evidence or validation was produced,
and the failure loop did not stop promptly. The next result must be based on a
fresh post-fix live run, not on this archive or on the prior green code gate.
