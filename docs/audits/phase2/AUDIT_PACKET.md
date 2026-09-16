# Nexus Phase 2 live acceptance audit packet

| Field | Value |
|---|---|
| Packet status | `TEMPLATE_NOT_EVIDENCE` |
| Phase | `Phase 2 — AI-native architecture` |
| Evaluation status | `NOT_EVALUATED` |
| Run ID | `<fill after live run>` |
| Job ID | `<fill after live run>` |
| Session ID | `<fill after live run>` |
| Commit SHA | `<fill after live run>` |
| Working-tree state | `<fill after live run>` |
| Provider/model | `<fill after live preflight>` |
| Target lab | `<fill after authorization and preflight>` |
| Generated at | `<fill after packet is final>` |

This packet is a template. It becomes evidence only after every placeholder is
replaced with data from one fresh, reproducible live run and the manifest plus
checksums are regenerated.

## 1. Reproduction

- Exact commands: see `commands.txt`.
- Environment: see `environment.json`.
- Machine-readable result: see `result.json`.
- Evidence inventory: see `evidence_manifest.json`.
- Integrity file: `checksums.sha256` (generated at close).

## 2. Scope and authorization

| Check | Result | Evidence reference |
|---|---|---|
| Target is an explicitly authorized lab | `NOT_EVALUATED` | `<ref>` |
| Fresh session used | `NOT_EVALUATED` | `<ref>` |
| Provider reachable and identified | `NOT_EVALUATED` | `<ref>` |
| Gold labels hidden from Nexus | `NOT_EVALUATED` | `<ref>` |
| No out-of-scope target request | `NOT_EVALUATED` | `<ref>` |

## 3. Phase 2 acceptance gates

| Gate | Result | Evidence reference |
|---|---|---|
| AI hypothesis is durable | `NOT_EVALUATED` | `<ref>` |
| AI-selected tool/action is durable | `NOT_EVALUATED` | `<ref>` |
| Role/model routing is durable | `NOT_EVALUATED` | `<ref>` |
| AI adapts after a tool failure or changed result | `NOT_EVALUATED` | `<ref>` |
| Retest uses fresh evidence | `NOT_EVALUATED` | `<ref>` |
| Repeat detector/mentor/reflector behavior is accounted | `NOT_EVALUATED` | `<ref>` |
| Identity differential or explicit capability gap is recorded | `NOT_EVALUATED` | `<ref>` |
| OOB correlation has control and fresh reproduction | `NOT_EVALUATED` | `<ref>` |
| Insertion points include required locations | `NOT_EVALUATED` | `<ref>` |
| Passive, technology, session, mission, and scan-policy IDs persist | `NOT_EVALUATED` | `<ref>` |
| Coverage queue closes without unaccounted work | `NOT_EVALUATED` | `<ref>` |
| Report is generated without bypassing evidence gates | `NOT_EVALUATED` | `<ref>` |

## 4. Metrics

Copy the authoritative values from `result.json`; do not estimate them from
logs or the UI.

```text
reasoning_cycles: <fill>
model_calls: <fill>
role_traces: <fill>
action_traces: <fill>
tool_runs: <fill>
successful_tool_runs: <fill>
failed_tool_runs: <fill>
partial_tool_runs: <fill>
skipped_tool_runs: <fill>
runtime_failures: <fill>
adaptation_events: <fill>
mentor_events: <fill>
reflector_events: <fill>
repeat_events: <fill>
retest_runs: <fill>
identity_contexts: <fill>
oob_correlations: <fill>
insertion_points: <fill>
coverage_total: <fill>
coverage_completed: <fill>
candidates: <fill>
validated_findings: <fill>
false_positives: <fill>
evidence_gaps: <fill>
```

## 5. Findings and evidence

Validated findings must reference reproducible evidence IDs. Candidate-only,
unsupported, inconclusive, or metadata-only results must remain in their
original status.

| Finding/candidate ID | Status | Evidence IDs | Validation/proof reference |
|---|---|---|---|
| `<fill>` | `NOT_EVALUATED` | `<fill>` | `<fill>` |

## 6. Errors, skips, and limitations

| Type | Code/reason | Count | Artifact reference |
|---|---|---:|---|
| Error | `<fill>` | `<fill>` | `<fill>` |
| Partial | `<fill>` | `<fill>` | `<fill>` |
| Skipped | `<fill>` | `<fill>` | `<fill>` |
| Timeout | `<fill>` | `<fill>` | `<fill>` |

Known limitations:

- `<fill from actual run>`

## 7. Independent audit decision

```text
auditor: <agent/person>
audit_timestamp: <fill>
recomputed_result: NOT_EVALUATED
discrepancies: <fill>
phase2_decision: NOT_EVALUATED
rating_change: unchanged
```
