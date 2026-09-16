import os
import re
from typing import Any, Dict, List, Optional

from core.tool_transport import provider_http_client
from langchain_openai import ChatOpenAI
from crewai import LLM

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
OPENROUTER_HEADERS = {
    "HTTP-Referer": "http://localhost:3000",
    "X-Title": "Nexus Pentest AI",
}


def _local_completion_limit() -> int:
    """Return the configured local provider completion ceiling."""

    # The current Kaggle/Colab provider validates max_tokens <= 2048. Keep
    # that as the safe default while allowing a compatible provider to opt in
    # explicitly through the environment.
    raw = os.environ.get("NEXUS_LOCAL_LLM_MAX_COMPLETION_TOKENS", "2048")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 2048
    return max(128, min(32_768, value))


def _local_chat_options(timeout_seconds: Optional[float] = None) -> Dict[str, Any]:
    """Return explicit local transport/completion options for ChatOpenAI."""

    options: Dict[str, Any] = {
        "http_client": provider_http_client(timeout_seconds),
        "max_completion_tokens": _local_completion_limit(),
    }
    if timeout_seconds is not None:
        options["timeout"] = max(1.0, float(timeout_seconds))
    return options

def _or(model_slug: str, temperature: float = 0.2) -> ChatOpenAI:
    """Helper bikin ChatOpenAI instance via OpenRouter."""
    return ChatOpenAI(
        model=model_slug,
        api_key=os.environ.get("OPENROUTER_API_KEY"),
        base_url=OPENROUTER_BASE,
        temperature=temperature,
        max_retries=0,
        default_headers=OPENROUTER_HEADERS,
    )


# ============================================================
# DAFTAR MODEL
# ============================================================
MODEL_REGISTRY = [
    # ── PAID ──────────────────────────────────────────────────
    {
        "id": "claude-opus-4.8",
        "label": "Claude Opus 4.8",
        "provider": "Anthropic",
        "tier": "paid",
        "slug": "openrouter/anthropic/claude-opus-4-8",
        "description": "Most capable. Best for analysis & reports.",
    },
    {
        "id": "gpt-5.5",
        "label": "GPT-5.5",
        "provider": "OpenAI",
        "tier": "paid",
        "slug": "openrouter/openai/gpt-5.5", 
        "description": "Frontier reasoning. Strong tool use.",
    },
    {
        "id": "glm-5.2",
        "label": "GLM 5.2",
        "provider": "Z.ai",
        "tier": "paid",
        "slug": "openrouter/z-ai/glm-5.2", 
        "description": "1M context. 5–7× cheaper than Opus. Agent workflows.",
    },
    {
        "id": "deepseek-v4-pro",
        "label": "DeepSeek V4 Pro",
        "provider": "DeepSeek",
        "tier": "paid",
        "slug": "openrouter/deepseek/deepseek-v4-pro",
        "description": "Raja reasoning dan coding. Sangat tajam for analisis vulnerability dan patuh 100% on parameter tool-calling.",
    },
    {
        "id": "mimo-v2.5-pro",
        "label": "MiMo V2.5 Pro",
        "provider": "Xiaomi",
        "tier": "paid",
        "slug": "openrouter/xiaomi/mimo-v2.5-pro",
        "description": "Ultra long-context. Sangat pas kalau lo butuh agen that bertugas membaca tumpukan dokumentasi kode atau log pentest raksasa.",
    },
    {
        "id": "minimax-m3",
        "label": "MiniMax M3",
        "provider": "MiniMax",
        "tier": "paid",
        "slug": "openrouter/minimax/minimax-m3",
        "description": "Super cepat dan responsif. Good for live-streaming chat interface di dashboard, tapi perlu guardrail ketat di prompt tools.",
    },
    {
        "id": "qwen-3.7-max",
        "label": "Qwen 3.7 Max",
        "provider": "Qwen",
        "tier": "paid",
        "slug": "openrouter/qwen/qwen3.7-max",
        "description": "The Agent Frontier. Flagship model terbaik for multi-step long workflow, rajanya terminal execution dan anti-hallucination.",
    },
    {
        "id": "tokenhub-glm-5v-turbo",
        "label": "GLM 5V Turbo (TokenHub)",
        "provider": "Tencent-TokenHub",
        "tier": "paid",
        "slug": "openai/glm-5v-turbo",  
        "description": "1M Free Tokens. Model coding multimodal from Zhipu via Tencent Cloud. Anti rate-limit!",
    },
    {
        "id": "tokenhub-glm-5.2",
        "label": "GLM 5.2 (TokenHub)",
        "provider": "Tencent-TokenHub",
        "tier": "paid",
        "slug": "openai/glm-5.2", 
        "description": "1M context. Versi TokenHub via Tencent Cloud. Sangat efisien for Agent workflows.",
    },
    {
        "id": "tokenhub-deepseek-v4-pro",
        "label": "DeepSeek V4 Pro (TokenHub)",
        "provider": "Tencent-TokenHub",
        "tier": "paid",
        "slug": "openai/deepseek-v4-pro-202606",  
        "description": "Raja reasoning dan coding versi TokenHub. Sangat tajam for analisis vulnerability dan patuh parameter tool-calling.",
    },
    {
        "id": "tokenhub-minimax-m3",
        "label": "MiniMax M3 (TokenHub)",
        "provider": "Tencent-TokenHub",
        "tier": "paid",
        "slug": "openai/minimax-m3",  
        "description": "Super cepat dan responsif versi TokenHub. Good for live-streaming chat interface di dashboard.",
    },
    {
        "id": "tokenhub-mimo-v2.5-pro",
        "label": "Mimo v2.5 Pro (TokenHub)",
        "provider": "Tencent-TokenHub",
        "tier": "paid",
        "slug": "openai/mimo-v2.5-pro",  
        "description": "Super cepat dan responsif versi TokenHub. Good for live-streaming chat interface di dashboard.",
    },

    # ── FREE ──────────────────────────────────────────────────
    {
        "id": "qwen3-coder-free",
        "label": "Qwen3 Coder 480B",
        "provider": "Qwen",
        "tier": "free",
        "slug": "openrouter/qwen/qwen3-coder:free",
        "description": "Raja coding tier gratisan. 480B parameter MoE, sangat disiplin for structured JSON dan tool-calling.",
    },
    {
        "id": "tencent-hy3-free",
        "label": "Tencent Hy3",
        "provider": "Tencent",
        "tier": "free",
        "slug": "openrouter/tencent/hy3:free",
        "description": "295B MoE. Sangat kuat di reasoning, punya grounded behavior tinggi for nekan halusinasi.",
    },
    {
        "id": "llama-3.3-70b-free",
        "label": "Llama 3.3 70B Instruct",
        "provider": "Meta",
        "tier": "free",
        "slug": "openrouter/meta-llama/llama-3.3-70b-instruct:free", 
        "description": "Sangat tertib urusan stop-token. Pengendali eror parsing paling aman dan patuh format.",
    },
    {
        "id": "hermes-3-405b-free",
        "label": "Hermes 3 405B Instruct",
        "provider": "Nous Research",
        "tier": "free",
        "slug": "openrouter/nousresearch/hermes-3-llama-3.1-405b:free",
        "description": " Giant model 405B versi uncensored. Good for pentesting scenarios without guardrail rejection barriers.",
    },
    {
        "id": "nemotron-3-ultra-free",
        "label": "NVIDIA Nemotron 3 Ultra",
        "provider": "NVIDIA",
        "tier": "free",
        "slug": "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free", 
        "description": "550B MoE with 1M context window. Didesain kuat for multi-step planning agen.",
    },
    {
        "id": "gpt-oss-120b-free",
        "label": "GPT-OSS 120B",
        "provider": "OpenAI (OSS)",
        "tier": "free",
        "slug": "openrouter/openai/gpt-oss-120b:free", 
        "description": "Model andalan OpenAI open-weight. Kapasitas nalar tinggi tapi rawan rate-limit upstream.",
    },
    {
        "id": "gpt-oss-20b-free",
        "label": "GPT-OSS 20B",
        "provider": "OpenAI (OSS)",
        "tier": "free",
        "slug": "openrouter/openai/gpt-oss-20b:free",
        "description": "Varian ringan from gpt-oss, gesit for pengetesan format awal.",
    },
    {
        "id": "glm-4.5-air-free",
        "label": "GLM 4.5 Air",
        "provider": "Z.ai",
        "tier": "free",
        "slug": "openrouter/z-ai/glm-4.5-air:free", 
        "description": "Ringan dan responsif for tugas ringkasan teks cepat.",
    },
]


# Phase 2 role routing is explicit.  Keeping this matrix in the model registry
# gives the gateway one provider-neutral source for defaults while YAML/env
# values can still override it per deployment.  ``refiner`` intentionally
# inherits the vulnerability-planner route so a semantic repair cannot drift
# to a different model family.
REASONING_ROLE_MODEL_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "recon_selector": {
        "primary": "qwen3-coder-free",
        "fallbacks": ["glm-4.5-air-free", "tencent-hy3-free"],
        "temperature": 0.0,
    },
    "vuln_planner": {
        "primary": "deepseek-v4-pro",
        "fallbacks": ["qwen-3.7-max", "qwen3-coder-free"],
        "temperature": 0.2,
    },
    "executor_reasoning": {
        "primary": "llama-3.3-70b-free",
        "fallbacks": [],
        "temperature": 0.0,
    },
    "validator_assist": {
        "primary": "tencent-hy3-free",
        "fallbacks": ["llama-3.3-70b-free"],
        "temperature": 0.0,
    },
    "reporter": {
        "primary": "mimo-v2.5-pro",
        "fallbacks": ["nemotron-3-ultra-free"],
        "temperature": 0.3,
    },
    "mentor": {
        "primary": "minimax-m3",
        "fallbacks": ["glm-4.5-air-free"],
        "temperature": 0.3,
    },
    "refiner": {
        "primary": "__inherit_vuln_planner__",
        "fallbacks": ["__inherit_vuln_planner__"],
        "temperature": 0.0,
    },
    "browser_operator": {
        "primary": "qwen-3.7-max",
        "fallbacks": ["gpt-5.5", "qwen3-coder-free"],
        "temperature": 0.0,
    },
    # Helper roles never receive an executable capability surface.  They are
    # kept in the routing matrix so mentor/reflection/summarisation traces are
    # still attributable to an explicit model route instead of silently using
    # the generic planner route.
    "reflector": {
        "primary": "__inherit_vuln_planner__",
        "fallbacks": ["__inherit_vuln_planner__"],
        "temperature": 0.2,
    },
    "summarizer": {
        "primary": "mimo-v2.5-pro",
        "fallbacks": ["nemotron-3-ultra-free"],
        "temperature": 0.3,
    },
}

REASONING_TEMPERATURES: Dict[str, float] = {
    "reasoning": 0.0,
    "mentor": 0.2,
    "reflector": 0.2,
    "summarizer": 0.3,
    "planner_fallback": 0.0,
}


def _normalise_reasoning_role(role: Any) -> str:
    value = str(role or "").strip().lower()
    return value if value in REASONING_ROLE_MODEL_DEFAULTS else ""


def _reasoning_role_config(role: str) -> Dict[str, Any]:
    """Read the optional YAML role stanza without creating import cycles."""

    try:
        from core.config_loader import get_config

        reasoning = get_config().get("reasoning", {}) or {}
        roles = reasoning.get("roles", {}) or {}
        value = roles.get(role, {}) if isinstance(roles, dict) else {}
        return dict(value) if isinstance(value, dict) else {}
    except Exception:
        return {}


def _csv_env(name: str) -> List[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


def resolve_reasoning_route(role: str) -> Dict[str, Any]:
    """Resolve one role's model, fallbacks, and temperature deterministically."""

    normalized = _normalise_reasoning_role(role)
    if not normalized:
        return {"role": "", "primary": "", "fallbacks": [], "temperature": REASONING_TEMPERATURES["reasoning"]}

    if normalized in {"refiner", "reflector"}:
        inherited = resolve_reasoning_route("vuln_planner")
        base: Dict[str, Any] = {
            "role": normalized,
            "primary": inherited["primary"],
            "fallbacks": list(inherited["fallbacks"]),
            "temperature": 0.0 if normalized == "refiner" else 0.2,
        }
    else:
        defaults = REASONING_ROLE_MODEL_DEFAULTS[normalized]
        base = {
            "role": normalized,
            "primary": str(defaults.get("primary") or ""),
            "fallbacks": list(defaults.get("fallbacks") or []),
            "temperature": float(defaults.get("temperature", 0.0)),
        }

    config = _reasoning_role_config(normalized)
    # Environment is the deployment override.  Empty values intentionally do
    # not erase a safe YAML/default route.
    env_suffix = normalized.upper()
    env_primary = os.environ.get(f"NEXUS_REASONING_MODEL_ID_{env_suffix}", "").strip()
    configured_primary = str(config.get("primary_model_id") or "").strip()
    if env_primary:
        base["primary"] = env_primary
    elif configured_primary and configured_primary not in {"__inherit_vuln_planner__", "inherit"}:
        base["primary"] = configured_primary

    env_fallbacks = _csv_env(f"NEXUS_REASONING_FALLBACK_MODELS_{env_suffix}")
    configured_fallbacks = config.get("fallback_model_ids")
    if env_fallbacks:
        base["fallbacks"] = env_fallbacks
    elif isinstance(configured_fallbacks, (list, tuple)):
        configured = [str(item).strip() for item in configured_fallbacks if str(item).strip()]
        if configured and configured != ["__inherit_vuln_planner__"]:
            base["fallbacks"] = configured

    if normalized in {"refiner", "reflector"} and not env_primary and not configured_primary:
        inherited = resolve_reasoning_route("vuln_planner")
        base["primary"] = inherited["primary"]
        base["fallbacks"] = list(inherited["fallbacks"])

    global_primary = os.environ.get("NEXUS_REASONING_MODEL_ID", "").strip()
    if not env_primary and not configured_primary and global_primary:
        base["primary"] = global_primary
    global_fallbacks = _csv_env("NEXUS_REASONING_FALLBACK_MODELS")
    if not env_fallbacks and not configured_fallbacks and global_fallbacks:
        base["fallbacks"] = global_fallbacks

    try:
        if config.get("temperature") is not None:
            base["temperature"] = max(0.0, min(1.0, float(config["temperature"])))
    except (TypeError, ValueError):
        pass
    unique = []
    for item in [base["primary"], *base["fallbacks"]]:
        value = str(item or "").strip()
        if value and value not in unique and value not in {"__inherit_vuln_planner__", "inherit"}:
            unique.append(value)
    base["primary"] = unique[0] if unique else ""
    base["fallbacks"] = unique[1:]
    return base


def _is_local_enabled() -> bool:
    return os.environ.get("NEXUS_LOCAL_LLM_ENABLED", "").lower() in ("1", "true", "yes", "on")


def _local_base_url() -> str:
    raw = os.environ.get("NEXUS_LOCAL_LLM_BASE_URL", "")
    raw = raw.strip().strip('"').strip("'")
    if not raw:
        return ""
    if not raw.rstrip("/").endswith("/v1"):
        raw = raw.rstrip("/") + "/v1"
    return raw


def _local_api_key() -> str:
    return os.environ.get("NEXUS_LOCAL_LLM_API_KEY") or "EMPTY"


def _local_model_ids() -> List[str]:
    raw = os.environ.get("NEXUS_LOCAL_LLM_MODELS", "")
    return [m.strip() for m in raw.split(",") if m.strip()]


def _local_registry() -> List[dict]:
    if not _is_local_enabled():
        return []
    ids = _local_model_ids()
    if not ids:
        return []
    out = []
    for mid in ids:
        slug = mid.strip()
        id_clean = "local-" + re.sub(r"[^a-z0-9-]", "-", slug.lower().replace("/", "-").replace("_", "-"))
        label_base = slug.split("/")[-1] if "/" in slug else slug
        out.append({
            "id": id_clean,
            "label": f"{label_base} (Local)",
            "provider": "Local",
            "tier": "local",
            "slug": slug,
            "description": "Local model via Kaggle/Colab ngrok - pilih manual saat credit habis.",
        })
    return out


def _default_local_model() -> Optional[dict]:
    """Return the explicitly configured local model for default routing.

    When an operator enables a Kaggle/Colab provider, it must not be silently
    bypassed just because an old OpenRouter key is still present.  The local
    provider is therefore the default for new sessions; OpenRouter remains an
    explicit fallback only when local routing is disabled or unavailable.
    """
    if not _is_local_enabled() or not _local_base_url():
        return None
    models = _local_registry()
    return models[0] if models else None


def _all_models() -> List[dict]:
    return MODEL_REGISTRY + _local_registry()


def list_available_models() -> List[dict]:
    has_openrouter = bool(os.environ.get("OPENROUTER_API_KEY"))
    has_local = _is_local_enabled() and bool(_local_base_url())
    has_tokenhub = bool(os.environ.get("TOKENHUB_API_KEY") and os.environ.get("TOKENHUB_API_BASE"))
    if not has_openrouter and not has_local and not has_tokenhub:
        return []

    models = []
    for m in _all_models():
        if m["id"].startswith("local-") and not has_local:
            continue
        if m["id"].startswith("tokenhub-") and not has_tokenhub:
            continue
        if not m["id"].startswith("local-") and not m["id"].startswith("tokenhub-") and not has_openrouter:
            continue
        models.append({
            "id": m["id"],
            "label": m["label"],
            "provider": m["provider"],
            "tier": m["tier"],
            "description": m["description"],
        })
    return models


def _local_preference_id(model_id: Optional[str]) -> Optional[str]:
    """Resolve both UI IDs and provider model IDs to the local registry ID.

    The UI advertises ``local-ravenx-cyberagent`` while OpenAI-compatible
    clients naturally send ``ravenx-cyberagent``.  Treating the latter as an
    unknown model used to silently select the OpenRouter fallback chain, which
    is unsafe when the operator explicitly configured a local provider.
    """
    candidate = str(model_id or "").strip()
    if not candidate:
        return None
    for item in _local_registry():
        aliases = {
            item["id"],
            item["slug"],
            item["slug"].split("/")[-1],
            item["id"][len("local-"):],
        }
        if candidate in aliases:
            return item["id"]
    return None


def _unknown_local_model_slug(model_id: Optional[str]) -> Optional[str]:
    """Return an explicit provider model ID that is not in our static registry.

    Local OpenAI-compatible providers can expose a model ID that is only known
    to the running notebook (for example a Qwen GGUF alias).  Treating that
    ID as an unknown OpenRouter model silently routed live runs to OpenRouter.
    If local routing is enabled, preserve the operator's explicit raw ID and
    send it to the configured local endpoint.  Known Nexus/OpenRouter IDs are
    deliberately excluded so an explicit remote selection keeps its meaning.
    """
    candidate = str(model_id or "").strip()
    if not candidate or not _is_local_enabled() or not _local_base_url():
        return None
    if _local_preference_id(candidate):
        return None
    if any(item["id"] == candidate for item in MODEL_REGISTRY):
        return None
    return candidate


def _find(model_id: str) -> Optional[dict]:
    exact = next((m for m in _all_models() if m["id"] == model_id), None)
    if exact:
        return exact
    local_id = _local_preference_id(model_id)
    if local_id:
        return next((m for m in _local_registry() if m["id"] == local_id), None)
    return None


def _role_selected_model(preferred_model_id: Optional[str], role: str) -> tuple[str, Dict[str, Any]]:
    """Return the explicit model or the resolved role primary."""

    requested = str(preferred_model_id or "").strip()
    route = resolve_reasoning_route(role) if role else {
        "role": "", "primary": "", "fallbacks": [], "temperature": REASONING_TEMPERATURES["reasoning"],
    }
    if requested:
        return requested, route
    # An explicitly enabled local notebook is an operator-selected provider.
    # It must win over a role's remote default even when an old OpenRouter key
    # remains in the worker environment.  The role route is still returned for
    # auditability and temperature/fallback metadata.
    local_default = _default_local_model()
    if local_default is not None:
        return str(local_default["id"]), route
    return str(route.get("primary") or ""), route


def describe_model_routing(
    preferred_model_id: Optional[str] = None,
    context: Optional[dict] = None,
    *,
    role: str = "",
) -> dict:
    """Describe where a reasoning request would actually be routed.

    Silent provider switches burned operator credit before: a local-intended
    run fell through to OpenRouter when a local env var was missing from the
    worker container. Callers log this at cycle 1 and fail fast when the
    resolved provider is not the requested one.
    """
    normalized_role = _normalise_reasoning_role(role)
    requested = str(preferred_model_id or "").strip()
    if not requested and isinstance(context, dict):
        requested = str(
            context.get("model_id")
            or (context.get("agent_models") or {}).get("analis")
            or ""
        ).strip()
    role_route = resolve_reasoning_route(normalized_role) if normalized_role else {
        "role": "", "primary": "", "fallbacks": [], "temperature": REASONING_TEMPERATURES["reasoning"],
    }
    role_model_id = str(role_route.get("primary") or "")
    if not requested:
        local_default = _default_local_model()
        if local_default is not None:
            requested = str(local_default["id"])
        elif role_model_id:
            requested = role_model_id
    info = _find(requested) if requested else None
    local_id = _local_preference_id(requested) if requested else None
    raw_local = _unknown_local_model_slug(requested) if requested else None
    local_ready = bool(_is_local_enabled() and _local_base_url())
    if info is not None and str(info.get("id", "")).startswith("local-"):
        resolved = "local"
    elif info is not None and str(info.get("id", "")).startswith("tokenhub-"):
        resolved = "tokenhub"
    elif local_id or raw_local or (not requested and _default_local_model()):
        resolved = "local" if local_ready else "unresolved_local_not_configured"
    elif info is not None:
        resolved = "openrouter"
    elif requested:
        resolved = "openrouter" if os.environ.get("OPENROUTER_API_KEY") else "unresolved_no_provider"
    elif os.environ.get("OPENROUTER_API_KEY"):
        resolved = "openrouter_default_fallback"
    elif os.environ.get("TOKENHUB_API_KEY"):
        resolved = "tokenhub_default_fallback"
    else:
        resolved = "unresolved_no_provider"
    return {
        "requested_model_id": requested,
        "reasoning_role": normalized_role,
        "role_model_id": role_model_id,
        "resolved_model_id": requested,
        "resolved_provider": resolved,
        "fallback_chain": list(role_route.get("fallbacks") or []),
        "temperature": float(role_route.get("temperature", REASONING_TEMPERATURES["reasoning"])),
        "local_configured": local_ready,
        "local_endpoint_configured": bool(_local_base_url()),
        "openrouter_key_present": bool(os.environ.get("OPENROUTER_API_KEY")),
    }


def build_llm(
    preferred_model_id: Optional[str] = None,
    *,
    role: str = "",
):
    """
    Return CrewAI LLM instance with fallback chain.

    CrewAI's LLM class properly passes api_key & base_url ke litellm,
    solving the issue where ChatOpenAI's credentials were ignored.
    """
    selected_model_id, role_route = _role_selected_model(preferred_model_id, role)
    if (
        not os.environ.get("OPENROUTER_API_KEY")
        and not _is_local_enabled()
        and not os.environ.get("TOKENHUB_API_KEY")
        and not role_route.get("primary")
    ):
        raise RuntimeError("OPENROUTER_API_KEY / NEXUS_LOCAL_LLM_BASE_URL not set di .env.")

    # Direct local path - no fallback mixing.  Accept the raw provider model
    # ID as a backwards-compatible alias for the UI's local-* ID.
    local_preference = _local_preference_id(selected_model_id)
    if local_preference:
        base_url = _local_base_url()
        if not base_url:
            raise RuntimeError("NEXUS_LOCAL_LLM_BASE_URL belum diisi untuk model local.")
        info = _find(local_preference)
        slug = info["slug"] if info else local_preference.replace("local-", "")
        return LLM(
            model=slug,
            api_key=_local_api_key(),
            base_url=base_url,
            temperature=0.0,
            max_tokens=_local_completion_limit(),
            # CrewAI forwards unknown keyword arguments into the provider
            # constructor. Passing a nested ``additional_params`` mapping
            # makes it leak into OpenAI's completion request as an unsupported
            # request field. ``default_headers`` is a provider-level option
            # and keeps the ngrok header out of the JSON payload.
            default_headers={"ngrok-skip-browser-warning": "true"},
        )

    local_raw_preference = _unknown_local_model_slug(selected_model_id)
    if local_raw_preference:
        return LLM(
            model=local_raw_preference,
            api_key=_local_api_key(),
            base_url=_local_base_url(),
            temperature=0.0,
            max_tokens=_local_completion_limit(),
            default_headers={"ngrok-skip-browser-warning": "true"},
        )

    # If local inference is enabled and no model was explicitly selected,
    # route the entire agent chain to that provider.  This prevents a stale
    # OpenRouter fallback list from stealing a run while the operator's local
    # model is live.
    default_local = _default_local_model()
    if not preferred_model_id and default_local:
        return LLM(
            model=default_local["slug"],
            api_key=_local_api_key(),
            base_url=_local_base_url(),
            temperature=0.0,
            max_tokens=_local_completion_limit(),
            default_headers={"ngrok-skip-browser-warning": "true"},
        )

    ordered: List[dict] = []

    # 1. Model pilihan user
    if selected_model_id:
        preferred = _find(selected_model_id)
        if preferred:
            ordered.append(preferred)

    normalized_role = _normalise_reasoning_role(role)
    if normalized_role:
        # A role is an explicit routing boundary. Never silently append the
        # unrelated global paid/free pool to a role's fallback chain.
        for fallback_id in role_route.get("fallbacks") or []:
            fallback = _find(str(fallback_id))
            if fallback:
                ordered.append(fallback)
    else:
        # Legacy, role-less callers retain the historical registry chain.
        for m in MODEL_REGISTRY:
            if m["tier"] == "paid" and m not in ordered:
                ordered.append(m)
        for m in MODEL_REGISTRY:
            if m["tier"] == "free" and m not in ordered:
                ordered.append(m)

    # Dedup
    seen, final_chain = set(), []
    for m in ordered:
        if m["id"] not in seen:
            final_chain.append(m)
            seen.add(m["id"])

    # ── ROUTING ENGINE: CREWAI LLM CLASS ──

    is_tokenhub = final_chain[0]["id"].startswith("tokenhub-") if final_chain else False

    if is_tokenhub:
        # TokenHub: return langsung TANPA fallback ke OpenRouter
        return LLM(
            model=final_chain[0]["slug"],
            api_key=os.getenv("TOKENHUB_API_KEY"),
            base_url=os.getenv("TOKENHUB_API_BASE"),
            temperature=float(role_route.get("temperature", 0.2)),
            max_tokens=4096,
        )

    # Untuk OpenRouter: pass only OpenRouter models to fallback list
    instances: List[LLM] = []
    fallback_names: List[str] = []
    for m in final_chain:
        if m["id"].startswith("local-") or m["id"].startswith("tokenhub-"):
            continue
        instances.append(
            LLM(
                model=m["slug"],
                api_key=os.environ.get("OPENROUTER_API_KEY"),
                base_url="https://openrouter.ai/api/v1",
                temperature=float(role_route.get("temperature", 0.2)),
                max_tokens=4096,
            )
        )
        fallback_names.append(m["slug"])

    if not instances:
        raise RuntimeError("No available OpenRouter models configured.")

    if len(instances) == 1:
        return instances[0]

    # Fallback antar OpenRouter models - pass model names, not LLM objects
    primary = instances[0]
    return LLM(
        model=primary.model,
        api_key=os.environ.get("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1",
        temperature=float(role_route.get("temperature", 0.2)),
        max_tokens=4096,
        fallbacks=fallback_names[1:],
    )


def build_chat_llm(
    preferred_model_id: Optional[str] = None,
    *,
    timeout_seconds: Optional[float] = None,
    temperature: Optional[float] = None,
    role: str = "reasoning",
):
    """Return a chat model instance (OpenRouter, TokenHub, or Local).

    ``timeout_seconds`` is optional for backwards compatibility.  Browser
    workflows use it so a slow remote/local provider cannot hold the browser
    event loop until the whole crawl expires.
    """
    normalized_role = _normalise_reasoning_role(role)
    role_route = resolve_reasoning_route(normalized_role) if normalized_role else {
        "role": str(role or "").strip(),
        "primary": "",
        "fallbacks": [],
        "temperature": REASONING_TEMPERATURES.get(str(role or "").strip(), 0.0),
    }
    selected_model_id = str(preferred_model_id or "").strip()
    if not selected_model_id:
        # An enabled local notebook is an operator-selected provider. Keep it
        # ahead of the remote role default; the gateway still records the
        # role route and never mixes local and remote fallback endpoints.
        local_default = _default_local_model()
        if local_default is not None:
            selected_model_id = str(local_default["id"])
        elif normalized_role and role_route.get("primary"):
            selected_model_id = str(role_route["primary"])
    try:
        effective_temperature = (
            float(temperature)
            if temperature is not None
            else float(role_route.get("temperature", 0.0))
        )
    except (TypeError, ValueError):
        effective_temperature = float(role_route.get("temperature", 0.0))
    effective_temperature = max(0.0, min(1.0, effective_temperature))
    timeout_kwargs = {}
    if timeout_seconds is not None:
        timeout_kwargs["timeout"] = max(1.0, float(timeout_seconds))

    # Local prefix takes priority - direct routing
    local_preference = _local_preference_id(selected_model_id)
    if local_preference:
        base_url = _local_base_url()
        if not base_url:
            raise RuntimeError("NEXUS_LOCAL_LLM_BASE_URL belum diisi untuk model local.")
        info = _find(local_preference)
        slug = info["slug"] if info else local_preference.replace("local-", "")
        return ChatOpenAI(
            model=slug,
            api_key=_local_api_key(),
            base_url=base_url,
            # Canonical reasoning uses a strict JSON/action contract. A
            # non-zero temperature makes small local models much more likely
            # to emit an empty or semantically incomplete plan.
            temperature=0.0,
            max_retries=0,
            default_headers={"ngrok-skip-browser-warning": "true"},
            **_local_chat_options(timeout_seconds),
        )

    local_raw_preference = _unknown_local_model_slug(selected_model_id)
    if local_raw_preference:
        return ChatOpenAI(
            model=local_raw_preference,
            api_key=_local_api_key(),
            base_url=_local_base_url(),
            temperature=0.0,
            max_retries=0,
            default_headers={"ngrok-skip-browser-warning": "true"},
            **_local_chat_options(timeout_seconds),
        )

    default_local = _default_local_model()
    if not selected_model_id and default_local:
        return ChatOpenAI(
            model=default_local["slug"],
            api_key=_local_api_key(),
            base_url=_local_base_url(),
            temperature=0.0,
            max_retries=0,
            default_headers={"ngrok-skip-browser-warning": "true"},
            **_local_chat_options(timeout_seconds),
        )

    selected = _find(selected_model_id) if selected_model_id else None
    model = selected or next((item for item in _all_models() if item["tier"] in ("free", "local")), MODEL_REGISTRY[0])

    if model["id"].startswith("local-"):
        base_url = _local_base_url()
        if not base_url:
            raise RuntimeError("NEXUS_LOCAL_LLM_BASE_URL belum diisi untuk model local.")
        return ChatOpenAI(
            model=model["slug"],
            api_key=_local_api_key(),
            base_url=base_url,
            temperature=0.0,
            max_retries=0,
            default_headers={"ngrok-skip-browser-warning": "true"},
            **_local_chat_options(timeout_seconds),
        )

    if model["id"].startswith("tokenhub-"):
        return ChatOpenAI(
            model=model["slug"],
            api_key=os.environ.get("TOKENHUB_API_KEY"),
            base_url=os.environ.get("TOKENHUB_API_BASE"),
            temperature=effective_temperature,
            max_retries=0,
            **timeout_kwargs,
        )

    if not os.environ.get("OPENROUTER_API_KEY"):
        # Jika tidak ada key OpenRouter tapi local aktif, pakai local
        if _is_local_enabled() and _local_base_url():
            local_models = _local_registry()
            if local_models:
                m = local_models[0]
                return ChatOpenAI(
                    model=m["slug"],
                    api_key=_local_api_key(),
                    base_url=_local_base_url(),
                    temperature=0.0,
                    max_retries=0,
                    default_headers={"ngrok-skip-browser-warning": "true"},
                    **_local_chat_options(timeout_seconds),
                )
        raise RuntimeError("OPENROUTER_API_KEY not set in the backend environment.")

    return ChatOpenAI(
        model=model["slug"],
        api_key=os.environ.get("OPENROUTER_API_KEY"),
        base_url=OPENROUTER_BASE,
        temperature=effective_temperature,
        max_retries=0,
        default_headers=OPENROUTER_HEADERS,
        **timeout_kwargs,
    )


def chain_summary(preferred_model_id: Optional[str] = None) -> List[str]:
    """Return urutan model di chain - for logging di api.py."""
    ordered: List[dict] = []
    if preferred_model_id:
        preferred = _find(preferred_model_id)
        if preferred:
            ordered.append(preferred)
    for m in MODEL_REGISTRY:
        if m["tier"] == "paid" and m not in ordered:
            ordered.append(m)
    for m in MODEL_REGISTRY:
        if m["tier"] == "free" and m not in ordered:
            ordered.append(m)
    for m in _local_registry():
        if m not in ordered:
            ordered.append(m)
    seen, result = set(), []
    for m in ordered:
        if m["id"] not in seen:
            result.append(m["label"])
            seen.add(m["id"])
    return result
