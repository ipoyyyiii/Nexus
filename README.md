# Nexus — AI-Assisted Web Security Testing Platform (In Development)

> **Status: In Development / Research Prototype.** The core API, worker, scope/egress guardrails, sandboxed tool wrappers, and regression tests are implemented, while live autonomous end-to-end acceptance and final report benchmarking remain in progress. See [`docs/NEXUS_SCORECARD.yaml`](docs/NEXUS_SCORECARD.yaml) for current ratings and limitations.
>
> **Authorization & Responsible Use:** Use Nexus only against systems you own or have explicit written authorization to test.

## Overview

Nexus is an AI-assisted web security testing platform built with FastAPI, a durable Supabase/PostgreSQL execution worker, and a Next.js operator UI. The canonical execution path routes planning and risk assessment through `ReasoningGateway` in a three-phase interactive workflow:

1. **Phase 1 — Automated discovery & analysis loop** (`ReconOrchestrator` + `AutonomousWebPentestLoop`)
2. **Phase 2 — Interactive co-pilot checkpoint** (operator review/follow-up; skipped only when `AUTO_PILOT=1` and risk is `read_only`)
3. **Phase 3 — Assessment & reporting** (`run_gateway_assessment` + evidence-linked export)

> A legacy four-stage CrewAI CLI (`agent.py`) remains in the repository for compatibility only and is bypassed by the FastAPI/worker runtime.

### Key Features

- **Tooling Catalog** — 103 registered `@tool` functions across `tools/` + 21 sandboxed external CLI binaries (plus headless Playwright Chromium and a passive mitmproxy addon)
- **Fail-Closed Scope & Egress Controls** — deny-wins target scoping (`core/scope.py`) and SSRF/cloud-metadata/private-IP blocking (`core/safety_kernel.py`)
- **Sandboxed Tool Execution** — allowlisted CLI runner (`core/sandbox_runner.py`, `core/tool_transport.py`) with `shell=False`, resource limits, timeouts, output redaction, and an AST import-boundary test
- **Human-in-the-Loop Approvals** — approval gates for high-risk actions; `AUTO_PILOT=1` skips `read_only` pauses only
- **Auto-Login & Browser Flows** — login wall detection and Playwright-based browser workflows
- **WAF Heuristics & Stealth Mode** — signature-based WAF detection, rate limiting, random delays, and UA rotation
- **Evidence-Linked Reports** — export to Markdown, PDF, and DOCX

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.11, FastAPI, LangChain (legacy CrewAI compatibility in `agent.py`) |
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS |
| **Database** | Supabase (PostgreSQL) |
| **Browser / Proxy** | Playwright (headless Chromium) + passive mitmproxy addon |
| **AI Models** | OpenRouter / OpenAI-compatible local LLM (Kaggle/Colab) |
| **Infrastructure** | Docker, Docker Compose |

## External Tools Integrated

21 CLI entries configured in `core/sandbox_runner.py` (`COMMANDS`), plus Playwright and a passive mitmproxy addon:

| Tool | Function | Integrated In |
|---|---|---|
| **nuclei** | Template-based vulnerability scanning | `tools/nuclei_tool.py` |
| **sqlmap** | SQL injection detection & confirmation | `tools/custom_tools.py` |
| **commix** | Command injection confirmation | `tools/command_injection.py` |
| **dalfox** | XSS detection & confirmation | `tools/xss_advanced.py` |
| **tplmap** | SSTI confirmation | `tools/ssti_tester.py` |
| **gobuster** | Directory brute-force | `tools/dir_bruteforce.py` |
| **ffuf** | Web fuzzing | `tools/dir_bruteforce.py` |
| **testssl.sh** | SSL/TLS testing | `tools/ssl_scanner.py` |
| **arjun** | Parameter discovery | `tools/param_discovery.py` |
| **hydra** | Credential testing | `tools/auth_recon_tools.py` |
| **katana** | Web crawling | `tools/web_crawler.py` |
| **graphql-cop** | GraphQL security testing | `tools/graphql_tester.py` |
| **wpscan** | WordPress security scanning | `tools/wp_scanner.py` |
| **subfinder** | Subdomain enumeration | `tools/recon_advanced.py` |
| **nmap** | Port and service scanning (`raw-network` profile) | `tools/recon_advanced.py` |
| **httpx-pd** | Live host probing | `tools/hunter_pipeline.py` |
| **naabu** | Fast port scanning (`raw-network` profile) | `tools/hunter_pipeline.py` |
| **gowitness** | Screenshot capture | `tools/hunter_pipeline.py` |
| **gau** | Historical URL gathering | `tools/hunter_pipeline.py` |
| **hakrawler** | JS/endpoint crawling | `tools/hunter_pipeline.py` |
| **amass** | Passive asset discovery | `tools/hunter_pipeline.py` |
| **playwright** | Headless Chromium browser automation | `tools/playwright_tools.py` |
| **mitmproxy** | Passive traffic capture addon (not subprocess-spawned) | `tools/mitm_passive.py` |

*Note: `tools/auth_testing.py` currently performs pure-Python JWT decoding/claim inspection; the external `jwt_tool` binary is not installed in the container image.*

## Installation

### Docker (Recommended)

```bash
# Clone repository
git clone https://github.com/ipoyyyiii/Nexus.git && cd Nexus

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Build and run
docker compose up --build

# Backend: http://localhost:8000
# Frontend: http://localhost:3000
```

### Manual Installation

```bash
# Backend (Python 3.11)
pip install -r requirements.txt
playwright install chromium
playwright install-deps

# External tools
apt install nmap hydra -y
pip install sqlmap arjun
git clone https://github.com/sqlmapproject/sqlmap.git /opt/sqlmap
git clone https://github.com/commixproject/commix.git /opt/commix
# ... (see Dockerfile for the pinned build and complete tool list)

# Run backend
uvicorn api:app --host 0.0.0.0 --port 8000

# Frontend
cd frontend-pentest
npm install
npm run dev
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | API key for LLM access |
| `SUPABASE_URL` | Yes | Supabase project URL |
| `SUPABASE_KEY` | Yes | Supabase key |
| `NEXUS_API_KEY` | Yes | API authentication key |
| `SHODAN_API_KEY` | No | Shodan API key (OSINT) |
| `CENSYS_PAT` | No | Censys Personal Access Token |
| `GITHUB_TOKEN` | No | GitHub token for secret dorking |
| `TOKENHUB_API_KEY` | No | Tencent TokenHub API key |
| `NEXUS_LOCAL_LLM_ENABLED` | No | `true` to enable local model |
| `NEXUS_LOCAL_LLM_BASE_URL` | No | Current Kaggle/Colab ngrok URL; `/v1` is added automatically |
| `NEXUS_LOCAL_LLM_API_KEY` | No | Shared bearer key for the local provider |
| `NEXUS_LOCAL_LLM_MODELS` | No | Current local model slug, e.g. `qwen3.8-hauhaucs` |
| `NEXUS_LOCAL_LLM_STREAMING` | No | Keep `false` for synchronous Kaggle/Colab providers |
| `NEXUS_LOCAL_LLM_MAX_COMPLETION_TOKENS` | No | Local provider completion ceiling; default `2048` |
| `STEALTH_MODE` | No | `1` for slower evasive rate-limiting mode (0.5 req/s) |
| `AUTO_PILOT` | No | `1` to skip `read_only` HITL pauses only (mutation, credential, upload, and raw-network actions still require approval) |
| `NEXUS_AUTH_VAULT_KEY` | For identity secrets | Random base64/hex key for encrypted engagement-scoped auth material |

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/pentest` | Start new pentest scan |
| `GET` | `/job/{job_id}` | Poll job status |
| `GET` | `/job/{job_id}/stream` | SSE real-time stream |
| `GET/POST` | `/sessions/{session_id}/identities` | Manage isolated authorization identities |
| `POST` | `/sessions/{session_id}/authorization/discover` | Persist runtime request/resource discovery |
| `POST` | `/sessions/{session_id}/authorization/replays` | Run evidence-linked differential replay |
| `POST` | `/job/{job_id}/cancel` | Cancel running job |
| `POST` | `/job/{job_id}/continue` | Continue to next phase |
| `POST` | `/sessions/{session_id}/workflow/plan` | Recompute evidence-driven hypotheses and next-test proposals |
| `GET` | `/sessions/{session_id}/workflow/hypotheses` | Inspect belief, status, evidence, and test budget per hypothesis |
| `GET` | `/sessions/{session_id}/workflow/planner-decisions` | Inspect deterministic ranking and skip/stop reasons |
| `GET` | `/job/{job_id}/report.md` | Download report |
| `GET` | `/job/{job_id}/export` | Export (md/pdf/docx) |
| `POST` | `/checkpoint/respond` | Approve/reject HITL checkpoint |
| `POST` | `/auth/respond` | Submit credentials |
| `GET` | `/sessions` | List sessions |
| `POST` | `/sessions` | Create setup wizard session |
| `GET` | `/sessions/{session_id}/context` | Load target, goal, scope, and TargetState |
| `POST` | `/sessions/{session_id}/messages` | Send a natural-language chat message |
| `POST` | `/scope-rules` | Create scope rule |
| `GET` | `/sessions/{session_id}/workflow` | Load workflow state |
| `POST` | `/sessions/{session_id}/workflow/actions/{action_id}/approve` | Approve a proposed action |
| `POST` | `/sessions/{session_id}/workflow/actions/{action_id}/reject` | Reject a proposed action |
| `GET` | `/sessions/{session_id}/workflow/progress` | Read objective progress |
| `POST` | `/sessions/{session_id}/workflow/evidence` | Store redacted evidence |
| `POST` | `/sessions/{session_id}/workflow/cleanup` | Register cleanup work |
| `POST` | `/sessions/{session_id}/workflow/retest` | Start finding retest |
| `POST` | `/sessions/{session_id}/workflow/retest/result` | Record bounded retest result |
| `POST` | `/sessions/{session_id}/workflow/impact-proof` | Propose bounded impact proof |
| `POST` | `/sessions/{session_id}/workflow/impact-proof/result` | Record impact-proof evidence |
| `GET` | `/sessions/{session_id}/workflow/report` | Generate evidence-linked report |
| `GET` | `/sessions/{session_id}/jobs/latest` | Restore latest durable job |

## Architecture

```text
Next.js UI
    │
    ▼
FastAPI API ───────────────► Supabase/PostgreSQL
    │                         durable sessions, jobs,
    │                         evidence, validation, telemetry
    ▼
Durable execution worker (`worker.py`)
    │
    ├── AI Reasoning Gateway
    │      hypotheses, next actions, adaptation, retest proposals
    ├── Scope / authorization / lifecycle controls (`core/scope.py`, `core/safety_kernel.py`)
    ├── Sandboxed CLI & browser tools (`core/sandbox_runner.py`, `core/tool_transport.py`)
    └── Evidence → validation → report pipeline
```

The AI model is the reasoning and planning layer. It proposes hypotheses and actions, while scope enforcement, action accounting, evidence integrity, validation, cancellation, cleanup, and durable audit records remain outside the model. A successful provider health check is not the same as a validated finding.

Current Docker services:

| Service | Role | Default port |
|---|---|---:|
| `pentest-ai-backend` | FastAPI control plane and API | `8000` |
| `nexus-worker` | Durable background execution | internal |
| `nexus-frontend` | Next.js operator UI | `3000` |

## Stealth Mode

Enable via frontend toggle or environment variable:

```bash
STEALTH_MODE=1
```

**Stealth mode activates:**
- Rate limit: 0.5 req/s (down from 2.0 req/s)
- Random delay: 1.5–6s between requests
- Random User-Agent rotation
- External tool flags such as `--random-agent`, `--delay=1`, `--threads=1` where supported
- Nuclei: `-rl 10`, `-bs 3`, `-delay 1s`

## Auto-Pilot Mode

```bash
AUTO_PILOT=1
```

In `core/checkpoint.py`, `AUTO_PILOT=1` only auto-approves `read_only` pauses. Mutation, credential, upload, and raw-network actions always require explicit operator approval.

## False Positive Reduction Techniques

The platform implements the following checks to reduce false positives (live benchmark reduction percentages have not yet been formally measured):

- Tightened error patterns and baseline exclusion
- Body-change gating and entropy analysis
- Safe-payload confirmation steps and multi-request consistency checks
- Semantic response diffing and application fingerprinting
- External tool verification (`sqlmap`, `dalfox`, `commix`)

## Report Format

Reports can be exported in 3 formats:
- **Markdown** (GFM) — default, with severity badges and collapsible sections
- **PDF** — via `fpdf2`
- **DOCX** — via `python-docx`

## Current Implementation and Evaluation Status

The local provider is OpenAI-compatible and can run on an authorized Kaggle or Colab GPU runtime through `NEXUS_LOCAL_LLM_BASE_URL`. The current repository provider scripts expose the Qwen3.8 HauhauCS GGUF as `qwen3.8-hauhaucs` and use synchronous completions by default. After a provider restart, replace the URL in the private `.env` and recreate the backend/worker containers. Provider availability is separate from backend readiness.

### Repository layout

```text
core/                   orchestration, reasoning, validation, persistence
tools/                  security-tool adapters and structured runners
engines/                reusable analysis engines
benchmarks/             benchmark fixtures and evaluators
tests/                  regression and acceptance tests
config/                 runtime and toolchain configuration
migrations/             additive database migrations
frontend-pentest/       Next.js operator interface
docs/                   handoff, memory, ledger, event log, and scorecard
results/                reviewed benchmark and stage artifacts
scripts/                repository maintenance utilities
stored_reports/         local runtime reports; ignored by Git
```

### Evaluation commands

Repeatable stage results are kept under `results/stages/`:

```bash
python -m core.evaluation_cli run \
  --suite stage27-recon-closure \
  --mode deterministic \
  --trials 3 \
  > results/stages/stage27-result.json
```

For an explicitly authorized local-lab matrix:

```bash
python -m core.live_lab_matrix --confirm
```

This matrix proves reachability and surface only; it is not a substitute for full vulnerability detection, authenticated workflows, or hidden-label benchmark evaluation.

### Project records

- [`docs/PROJECT_HANDOFF.md`](docs/PROJECT_HANDOFF.md) — architecture, scope, decisions, and current handoff.
- [`docs/NEXUS_CONTEXT_MEMORY.md`](docs/NEXUS_CONTEXT_MEMORY.md) — persistent Phase 0–6 roadmap and resume context.
- [`docs/NEXUS_UPGRADE_LEDGER.md`](docs/NEXUS_UPGRADE_LEDGER.md) — upgrade history, evidence, and limitations.
- [`docs/NEXUS_EVENT_LOG.md`](docs/NEXUS_EVENT_LOG.md) — append-only project event log.
- [`docs/NEXUS_SCORECARD.yaml`](docs/NEXUS_SCORECARD.yaml) — evaluation criteria and rating decisions.
- [`results/README.md`](results/README.md) — generated-artifact policy.

The current scorecard keeps unproven areas—such as authenticated identity matrices, deep business-logic chains, impact proof, and full live-lab recall—separate from code-only test results. Phase 1F live acceptance remains an explicit evidence gate and is not marked passed until a live provider run proves durable reasoning, dispatch, tool outcomes, and validation integrity together.
