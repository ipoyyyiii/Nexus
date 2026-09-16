# Repository scripts

Small maintenance utilities that are not part of the Nexus runtime live here.

The Kaggle local-provider source is also kept here for reproducible operator
setup: `kaggle_qwen_provider.py`. It exposes the Qwen3.8 HauhauCS GGUF as
`qwen3.8-hauhaucs`. It is divided into four notebook sections:
bootstrap, model loading, provider startup/smoke test, and heartbeat.

Run the translation helper from the repository root with:

```bash
python scripts/translate_to_english.py
```

The Kaggle provider is intended to be copied into a Kaggle notebook and run
in order. It requires two T4 GPUs, the configured Kaggle secrets, and the
authorized Nexus environment URL.

Optional provider tuning variables are read before the model is loaded:

- `NEXUS_PROVIDER_PLAN_MAX_TOKENS` (default `1024`) limits one AI action-plan
  completion while remaining below the model's global completion ceiling.
- `NEXUS_PROVIDER_MAX_REASONING_ATTEMPTS` (default `2`) controls AI semantic
  repair attempts; it never enables a deterministic planner.
- `NEXUS_PROVIDER_MAX_MODEL_VARIANTS` (default `6`) controls compatibility
  variants used when a llama.cpp build rejects a structured-output option.

The provider exposes these effective values through `/health`. A provider
smoke test must pass with a non-empty executable action before live acceptance
is started; `/models` returning HTTP 200 alone is not sufficient.

On the Nexus side, set `NEXUS_LOCAL_LLM_MODELS=qwen3.8-hauhaucs` and keep
`NEXUS_LOCAL_LLM_STREAMING=false` unless a provider endpoint has independently
passed the streaming preflight. The provider URL is intentionally private
deployment state and must not be committed.

The executable smoke contract also includes a concrete `endpoint_ref` when
`require_coverage_binding` is true. In a live run this corresponds to a
concrete item in Nexus's target-scoped coverage work queue; the provider must
not invent a root URL or a tool outside the supplied capability list.

## Google Colab provider

`colab_qwen_provider.py` is the Colab equivalent of the provider above. Copy
its four `# %% CELL` sections into a Google Colab notebook and run them in
order:

1. Cell 1 reads Colab secrets, checks CUDA, installs the CUDA llama.cpp wheel,
   and installs the `diskcache` dependency.
2. Cell 2 downloads the same HauhauCS Qwen GGUF into `/content/nexus-hf-cache`
   and loads it with llama.cpp.
3. Cell 3 starts the OpenAI-compatible FastAPI provider, creates the ngrok
   tunnel, and runs the executable Nexus smoke test.
4. Cell 4 keeps the notebook and tunnel alive.

Create these Colab secrets before running Cell 1:

- `NGROK_AUTH_TOKEN`
- `NEXUS_LOCAL_LLM_API_KEY`
- `HF_TOKEN` (optional, only if the Hugging Face repository requires it)

The provider intentionally uses synchronous completions, matching the proven
Kaggle setup. Keep Nexus configured with `NEXUS_LOCAL_LLM_STREAMING=false`;
the printed `Base URL` is the value to place in the live provider URL env and
then recreate the backend/worker containers.

The Qwen 27B Q4 file is about 18 GB. Kaggle's two T4 GPUs are the reliable
configuration. Colab commonly provides one T4, so the script warns instead of
pretending that one GPU has the same capacity; a single-T4 runtime may fail to
load the model or may spill to CPU and become impractically slow. If the
runtime must require two GPUs, set `NEXUS_REQUIRE_TWO_GPUS=1` before Cell 1.

The Colab cache is ephemeral: a disconnected or reset runtime requires the
model download again. The script does not print secrets. For quieter provider
logs, set `NEXUS_PROVIDER_DEBUG=0` before Cell 3.
