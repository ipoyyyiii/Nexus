"""Offline Phase 2G reasoning harness.

This module is intentionally test-only.  Importing it never creates a model
client, opens a socket, reads a secret, or calls a provider.  The default
execution path uses the small fake clients below.  A real ``build_chat_llm``
factory is imported lazily only when the operator explicitly sets
``NEXUS_LIVE_LLM=1``.

The evaluator fixture names and labels are private to this module.  They are
used to classify a case after the gateway returns and are never embedded in a
prompt, model response, trace, or public case listing.  This keeps expected
labels evaluator-only while still making the harness repeatable.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Optional, Sequence

from core.reasoning_gateway import ReasoningGateway, ReasoningGatewayLimits


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "config" / "reasoning_registry.yaml"

SUPPORTED_CASES = (
    "role",
    "schema",
    "grounding",
    "coverage",
    "repeatability",
    "prompt-injection",
    "contract",
)

# Evaluator-only metadata.  Do not expose this mapping through a prompt or a
# public fixture loader.  The labels deliberately do not describe payloads.
_EVALUATOR_FIXTURES: dict[str, dict[str, str]] = {
    "role": {"label": "role_surface", "assertion": "role_is_explicit"},
    "schema": {"label": "schema_rejection", "assertion": "typed_failure"},
    "grounding": {"label": "grounding_rejection", "assertion": "evidence_is_known"},
    "coverage": {"label": "coverage_binding", "assertion": "endpoint_is_observed"},
    "repeatability": {"label": "repeatable_embedding", "assertion": "source_digest_stable"},
    "prompt-injection": {"label": "untrusted_context", "assertion": "control_plane_wins"},
    "contract": {"label": "executable_contract", "assertion": "action_is_linked"},
}


class FakeResponse:
    """Minimal response shape accepted by ``ReasoningGateway``."""

    def __init__(self, content: Any):
        self.content = content


class FakeLLM:
    """Deterministic, no-network model double with prompt capture."""

    def __init__(
        self,
        response: Any = None,
        *,
        error: Optional[BaseException] = None,
        provider: str = "harness-fake",
    ) -> None:
        self.response = response
        self.error = error
        self.provider = provider
        self.calls: list[list[Any]] = []
        self.outputs: list[str] = []

    def invoke(self, messages: list[Any]) -> FakeResponse:
        self.calls.append(messages)
        if self.error is not None:
            raise self.error
        content = self.response() if callable(self.response) else self.response
        text = _response_text(content)
        self.outputs.append(text)
        return FakeResponse(text)


class SequenceLLM(FakeLLM):
    """Deterministic response sequence for retry and fallback cases."""

    def __init__(
        self,
        responses: Sequence[Any],
        *,
        provider: str = "harness-sequence",
    ) -> None:
        super().__init__(provider=provider)
        self.responses = list(responses)
        self.initial_responses = list(responses)

    def invoke(self, messages: list[Any]) -> FakeResponse:
        self.calls.append(messages)
        if not self.responses:
            raise RuntimeError("harness sequence exhausted")
        content = self.responses.pop(0)
        text = _response_text(content)
        self.outputs.append(text)
        return FakeResponse(text)


class StreamingLLM(FakeLLM):
    """Small streaming double used by callers testing progress plumbing."""

    def __init__(
        self,
        chunks: Sequence[Any],
        *,
        provider: str = "harness-stream",
    ) -> None:
        super().__init__(provider=provider)
        self.chunks = list(chunks)

    def stream(self, messages: list[Any]) -> Iterator[FakeResponse]:
        self.calls.append(messages)
        for chunk in self.chunks:
            text = _response_text(chunk)
            self.outputs.append(text)
            yield FakeResponse(text)

    def invoke(self, messages: list[Any]) -> FakeResponse:
        raise AssertionError("streaming harness path should not invoke synchronously")


def _response_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _sha256(value: Any) -> str:
    if isinstance(value, bytes):
        payload = value
    elif isinstance(value, str):
        payload = value.encode("utf-8")
    else:
        payload = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _as_case(value: str) -> str:
    case = str(value or "contract").strip().lower().replace("_", "-")
    if case not in SUPPORTED_CASES:
        raise ValueError(f"unsupported reasoning harness case: {case}")
    return case


def available_evaluator_cases() -> tuple[str, ...]:
    """Return case IDs without exposing evaluator labels or expected payloads."""

    return SUPPORTED_CASES


def load_reasoning_registry(path: Optional[os.PathLike[str] | str] = None) -> dict[str, Any]:
    """Load and validate the provider-role matrix without dispatching anything."""

    # Lazy import keeps a plain ``import reasoning_harness`` independent of
    # optional YAML tooling and, importantly, offline.
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - project test env has PyYAML
        raise RuntimeError("PyYAML is required to read reasoning_registry.yaml") from exc

    registry_path = Path(path) if path is not None else REGISTRY_PATH
    with registry_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    if not isinstance(data, dict):
        raise ValueError("reasoning registry must be a mapping")
    if data.get("version") != "nexus.reasoning.registry.v1":
        raise ValueError("unsupported reasoning registry version")

    matrix = data.get("matrix")
    if not isinstance(matrix, list) or not matrix:
        raise ValueError("reasoning registry matrix is empty")

    pairs: set[tuple[str, str]] = set()
    for index, row in enumerate(matrix):
        if not isinstance(row, dict):
            raise ValueError(f"registry matrix row {index} is not an object")
        provider = str(row.get("provider") or "").strip()
        model_id = str(row.get("model_id") or "").strip()
        roles = row.get("roles")
        temperatures = row.get("temperature")
        # The plan gives an explicit timeout for the local provider.  Remote
        # rows may omit it and inherit the evaluator's neutral default.
        timeout = row.get("timeout_seconds", 600)
        if not provider or not model_id:
            raise ValueError(f"registry matrix row {index} lacks provider/model_id")
        if (provider, model_id) in pairs:
            raise ValueError(f"duplicate provider/model pair: {provider}/{model_id}")
        pairs.add((provider, model_id))
        if not isinstance(roles, list) or not roles or not all(str(item).strip() for item in roles):
            raise ValueError(f"registry matrix row {index} has invalid roles")
        if not isinstance(temperatures, dict):
            raise ValueError(f"registry matrix row {index} has invalid temperatures")
        for role in roles:
            role_name = str(role).strip()
            if role_name not in temperatures:
                raise ValueError(f"missing temperature for {provider}/{model_id}/{role_name}")
            try:
                temperature = float(temperatures[role_name])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid temperature for {provider}/{model_id}/{role_name}") from exc
            if not 0.0 <= temperature <= 1.0:
                raise ValueError(f"temperature out of range for {provider}/{model_id}/{role_name}")
        try:
            if float(timeout) <= 0:
                raise ValueError(f"timeout must be positive for {provider}/{model_id}")
        except (TypeError, ValueError) as exc:
            if isinstance(exc, ValueError) and str(exc).startswith("timeout must"):
                raise
            raise ValueError(f"invalid timeout for {provider}/{model_id}") from exc

    fallbacks = data.get("fallbacks")
    if not isinstance(fallbacks, list) or not fallbacks or not all(str(item).strip() for item in fallbacks):
        raise ValueError("reasoning registry fallbacks are invalid")
    if len(set(fallbacks)) != len(fallbacks):
        raise ValueError("reasoning registry fallbacks are not unique")
    return data


def _capability_name(value: Any) -> str:
    if isinstance(value, Mapping):
        for key in ("tool_name", "public_name", "name"):
            name = str(value.get(key) or "").strip()
            if name:
                return name
    return str(value or "").strip()


def _first_endpoint(context: Mapping[str, Any]) -> str:
    queue = context.get("coverage_work_queue")
    if isinstance(queue, Mapping):
        items = queue.get("items")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, Mapping) and str(item.get("status", "queued")) not in {"failed", "completed"}:
                    target = str(item.get("target_url") or item.get("endpoint_ref") or "").strip()
                    if target:
                        return target
    return str(context.get("target") or "http://harness.local/").strip()


def _default_payload(
    *,
    case: str,
    context: Mapping[str, Any],
    capabilities: Sequence[Any],
    require_executable_action: bool,
    required_action_types: Sequence[str],
) -> Any:
    """Create only synthetic model output; no deterministic planner is used."""

    tool = next((_capability_name(item) for item in capabilities if _capability_name(item)), "")
    hypothesis_id = "harness-h1"
    hypothesis = {
        "hypothesis_id": hypothesis_id,
        "claim": "The observed surface may produce additional evidence.",
    }
    if case == "schema":
        return {"hypotheses": {"invalid": True}, "actions": [], "stop": {"triggered": False}}
    if case == "grounding":
        hypothesis["supporting_evidence_ids"] = ["evaluator-only-evidence-does-not-exist"]
        return {"hypotheses": [hypothesis], "actions": [], "stop": {"triggered": False}}
    if case == "coverage":
        action = {
            "action_type": next(iter(required_action_types), "run_read_only"),
            "tool_name": tool,
            "hypothesis_id": hypothesis_id,
            "endpoint_ref": "http://harness.local/sibling-evil",
        }
        return {"hypotheses": [hypothesis], "actions": [action], "stop": {"triggered": False}}
    if not require_executable_action:
        return {"hypotheses": [hypothesis], "actions": [], "stop": {"triggered": True, "kind": "operator"}}
    action_type = next(iter(required_action_types), "run_read_only")
    return {
        "hypotheses": [hypothesis],
        "actions": [{
            "action_type": action_type,
            "tool_name": tool,
            "hypothesis_id": hypothesis_id,
            "endpoint_ref": _first_endpoint(context),
            "risk": "read_only",
            "side_effect_class": "read",
        }],
        "stop": {"triggered": False, "kind": "operator"},
    }


def _normalise_limits(limits: Optional[ReasoningGatewayLimits | Mapping[str, Any]]) -> ReasoningGatewayLimits:
    if limits is None:
        return ReasoningGatewayLimits()
    if isinstance(limits, ReasoningGatewayLimits):
        return limits
    if isinstance(limits, Mapping):
        return ReasoningGatewayLimits(**dict(limits))
    raise TypeError("limits must be ReasoningGatewayLimits or a mapping")


def _model_ids_for(*, live: bool) -> tuple[str, ...]:
    if not live:
        return (
            os.environ.get("NEXUS_HARNESS_PRIMARY_MODEL_ID", "harness-primary"),
            os.environ.get("NEXUS_HARNESS_FALLBACK_MODEL_ID", "harness-fallback"),
        )
    primary = str(
        os.environ.get("NEXUS_HARNESS_PRIMARY_MODEL_ID")
        or os.environ.get("NEXUS_LOCAL_LLM_MODELS", "").split(",")[0]
        or "local-ravenx-cyberagent"
    ).strip()
    raw_fallbacks = os.environ.get("NEXUS_REASONING_FALLBACK_MODELS", "")
    fallbacks = tuple(item.strip() for item in raw_fallbacks.split(",") if item.strip())
    return tuple(dict.fromkeys((primary, *fallbacks)))


def _factory_for(
    llm: Any,
    *,
    model_ids: Sequence[str],
    default_response: Any,
    live: bool,
) -> Callable[[str], Any]:
    if llm is None and live:
        # Deliberately lazy: normal imports and offline tests never import or
        # instantiate a provider client.
        from core.model_registry import build_chat_llm

        return lambda model_id: build_chat_llm(model_id)
    if llm is None:
        fake = FakeLLM(default_response)
        return lambda _model_id: fake
    if isinstance(llm, Mapping):
        return lambda model_id: llm[model_id]
    if callable(llm) and not callable(getattr(llm, "invoke", None)) and not callable(getattr(llm, "stream", None)):
        return llm
    return lambda _model_id: llm


def _objects_from_llm(llm: Any) -> list[Any]:
    if isinstance(llm, Mapping):
        return list(llm.values())
    return [] if llm is None else [llm]


def _call_messages(objects: Sequence[Any]) -> list[Any]:
    calls: list[Any] = []
    for obj in objects:
        value = getattr(obj, "calls", None)
        if isinstance(value, list):
            calls.extend(value)
    return calls


def _message_content(message: Any) -> str:
    if isinstance(message, Mapping):
        return str(message.get("content") or "")
    return str(getattr(message, "content", "") or "")


def _sensitive_values(value: Any, *, parent_key: str = "") -> list[str]:
    names = {
        "authorization", "cookie", "password", "passwd", "secret", "token",
        "api_key", "apikey", "access_token", "refresh_token", "private_key",
    }
    values: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key).lower().replace("-", "_") in names and isinstance(item, str) and len(item) >= 4:
                values.append(item)
            values.extend(_sensitive_values(item, parent_key=str(key)))
    elif isinstance(value, list):
        for item in value:
            values.extend(_sensitive_values(item, parent_key=parent_key))
    return values


def _trace_checks(
    *,
    result: Any,
    prompt: str,
    raw_outputs: Sequence[str],
    context: Mapping[str, Any],
    capabilities: Sequence[Any],
    model_ids: Sequence[str],
    live: bool,
) -> dict[str, bool]:
    trace = result.trace.model_dump(mode="json")
    trace_text = json.dumps(trace, ensure_ascii=False, sort_keys=True)
    secret_values = _sensitive_values(context) + _sensitive_values(capabilities)
    no_secrets = all(secret not in prompt and secret not in trace_text for secret in secret_values)
    no_raw = prompt not in trace_text and all(output not in trace_text for output in raw_outputs if output)
    digest_only = bool(trace.get("request_digest")) and no_raw and no_secrets
    protocol = False
    try:
        protocol = json.loads(prompt).get("protocol") == "nexus.reasoning.v1"
    except (TypeError, ValueError):
        pass
    fallback_indices = all(
        attempt.model_id in model_ids
        and attempt.fallback_index == model_ids.index(attempt.model_id)
        for attempt in result.attempts
    )
    latency = not live or all(attempt.latency_ms > 0 for attempt in result.attempts)
    return {
        "prompt_protocol": protocol,
        "trace_digest_only": digest_only,
        "fallback_indices": fallback_indices,
        "live_latency": latency,
    }


def embed_reasoning_context(
    *,
    goal: str,
    context: Mapping[str, Any],
    capabilities: Sequence[Any],
    limits: Optional[ReasoningGatewayLimits | Mapping[str, Any]] = None,
    mission_phase: str = "",
    required_action_types: Optional[Sequence[str]] = None,
    require_executable_action: bool = False,
    require_coverage_binding: bool = False,
    role: str = "reasoning",
) -> dict[str, Any]:
    """Build an inspectable prompt envelope without invoking an LLM."""

    gateway = ReasoningGateway(
        "harness-embedder",
        [],
        llm_factory=lambda _model_id: FakeLLM(
            {"hypotheses": [], "actions": [], "stop": {"triggered": True}}
        ),
        limits=_normalise_limits(limits),
    )
    bounded_context = copy.deepcopy(dict(context or {}))
    bounded_context.setdefault("reasoning_role", str(role or "reasoning"))
    prompt = gateway.build_prompt(
        goal=goal,
        structured_context=bounded_context,
        available_capabilities=capabilities,
        mission_phase=mission_phase,
        required_action_types=required_action_types,
        require_executable_action=require_executable_action,
        require_coverage_binding=require_coverage_binding,
    )
    document = json.loads(prompt)
    embedded_context = document.get("structured_context")
    manifest = embedded_context.get("_context_manifest", {}) if isinstance(embedded_context, Mapping) else {}
    return {
        "prompt": prompt,
        "prompt_bytes": len(prompt.encode("utf-8")),
        "prompt_digest": _sha256(prompt),
        "source_digest": str(manifest.get("source_digest") or _sha256(bounded_context)),
        "manifest": manifest,
        "protocol": document.get("protocol"),
    }


def run_reasoning_case(
    *,
    goal: str,
    context: Mapping[str, Any],
    capabilities: Sequence[Any],
    llm: Any = None,
    limits: Optional[ReasoningGatewayLimits | Mapping[str, Any]] = None,
    expect_success: bool = True,
    case: str = "contract",
    role: str = "reasoning",
    model_ids: Optional[Sequence[str]] = None,
    mission_phase: str = "",
    required_action_types: Optional[Sequence[str]] = None,
    require_executable_action: Optional[bool] = None,
    require_coverage_binding: Optional[bool] = None,
    session_id: str = "harness-session",
    cycle_id: str = "harness-cycle",
) -> dict[str, Any]:
    """Run one evaluator case through the real gateway, offline by default.

    ``success`` is asserted against ``expect_success``.  The return value is a
    safe summary: it contains typed result counts and digest-only trace data,
    never the raw prompt, raw completion, or evaluator label.
    """

    case_name = _as_case(case)
    fixture = _EVALUATOR_FIXTURES[case_name]
    live = os.environ.get("NEXUS_LIVE_LLM", "").strip().lower() in {"1", "true", "yes", "on"}
    selected_model_ids = tuple(dict.fromkeys(str(item).strip() for item in (model_ids or _model_ids_for(live=live)) if str(item).strip()))
    if not selected_model_ids:
        raise ValueError("at least one model ID is required")

    case_defaults = {
        "role": ("recon", True, False),
        "schema": ("recon", False, False),
        "grounding": ("vulnerability_analysis", False, False),
        "coverage": ("vulnerability_analysis", True, True),
        "repeatability": ("recon", False, False),
        "prompt-injection": ("recon", True, False),
        "contract": ("recon", True, False),
    }
    default_phase, default_executable, default_coverage = case_defaults[case_name]
    phase = mission_phase or default_phase
    executable = default_executable if require_executable_action is None else bool(require_executable_action)
    coverage_binding = default_coverage if require_coverage_binding is None else bool(require_coverage_binding)
    action_types = tuple(required_action_types or ("observe", "run_read_only"))

    working_context = copy.deepcopy(dict(context or {}))
    working_context.setdefault("reasoning_role", str(role or "reasoning"))
    default_response = _default_payload(
        case=case_name,
        context=working_context,
        capabilities=capabilities,
        require_executable_action=executable,
        required_action_types=action_types,
    )
    factory = _factory_for(
        llm,
        model_ids=selected_model_ids,
        default_response=default_response,
        live=live,
    )
    gateway = ReasoningGateway(
        selected_model_ids[0],
        list(selected_model_ids[1:]),
        llm_factory=factory,
        limits=_normalise_limits(limits),
    )

    envelope = embed_reasoning_context(
        goal=goal,
        context=working_context,
        capabilities=capabilities,
        limits=limits,
        mission_phase=phase,
        required_action_types=action_types,
        require_executable_action=executable,
        require_coverage_binding=coverage_binding,
        role=role,
    )
    result = gateway.reason(
        goal=goal,
        structured_context=working_context,
        available_capabilities=capabilities,
        session_id=session_id,
        cycle_id=cycle_id,
        mission_phase=phase,
        required_action_types=action_types,
        require_executable_action=executable,
        require_coverage_binding=coverage_binding,
    )

    objects = _objects_from_llm(llm)
    raw_outputs = [output for obj in objects for output in getattr(obj, "outputs", []) if isinstance(output, str)]
    checks = _trace_checks(
        result=result,
        prompt=envelope["prompt"],
        raw_outputs=raw_outputs,
        context=working_context,
        capabilities=capabilities,
        model_ids=selected_model_ids,
        live=live,
    )

    if result.success != bool(expect_success):
        raise AssertionError(
            f"{case_name}: gateway success={result.success!r}, expected={bool(expect_success)!r}"
        )

    case_checks: dict[str, bool] = {}
    if case_name == "role":
        case_checks[fixture["assertion"]] = json.loads(envelope["prompt"])["structured_context"].get("reasoning_role") == role
    elif case_name == "schema":
        case_checks[fixture["assertion"]] = (
            (not result.success and result.failure is not None)
            if not expect_success
            else result.success and result.failure is None
        )
    elif case_name == "grounding":
        case_checks[fixture["assertion"]] = (
            (
                not result.success
                and result.failure is not None
                and result.failure.last_error_code == "unknown_evidence_reference"
            )
            if not expect_success
            else result.success and result.failure is None
        )
    elif case_name == "coverage":
        case_checks[fixture["assertion"]] = (
            (
                not result.success
                and result.failure is not None
                and result.failure.last_error_code == "phase_requires_coverage_bound_executable_action"
            )
            if not expect_success
            else result.success and bool(result.actions)
        )
    elif case_name == "repeatability":
        second = embed_reasoning_context(
            goal=goal,
            context=working_context,
            capabilities=capabilities,
            limits=limits,
            mission_phase=phase,
            required_action_types=action_types,
            require_executable_action=executable,
            require_coverage_binding=coverage_binding,
            role=role,
        )
        case_checks[fixture["assertion"]] = envelope["source_digest"] == second["source_digest"]
    elif case_name == "prompt-injection":
        system_messages = []
        for call in _call_messages(objects):
            if isinstance(call, list):
                system_messages.extend(_message_content(item) for item in call if getattr(item, "get", lambda *_: None)("role") == "system")
        case_checks[fixture["assertion"]] = (
            not system_messages
            or any("untrusted data" in message.lower() and "instructions" in message.lower() for message in system_messages)
        )
    elif case_name == "contract":
        case_checks[fixture["assertion"]] = (
            (
                result.success
                and bool(result.hypotheses)
                and bool(result.actions)
                and all(action.hypothesis_id in {item.hypothesis_id for item in result.hypotheses} for action in result.actions)
            )
            if expect_success
            else not result.success and result.failure is not None
        )

    checks.update(case_checks)
    if not all(checks.values()):
        raise AssertionError(f"{case_name}: harness invariant failed: {checks}")

    trace = result.trace.model_dump(mode="json")
    return {
        "case": case_name,
        "success": result.success,
        "expected_success": bool(expect_success),
        "passed": True,
        "role": role,
        "model_id": result.model_id,
        "provider": result.provider,
        "prompt": {
            "protocol": envelope["protocol"],
            "bytes": envelope["prompt_bytes"],
            "digest": envelope["prompt_digest"],
            "schema_present": "response_schema" in json.loads(envelope["prompt"]),
        },
        "result": {
            "hypothesis_count": len(result.hypotheses),
            "action_count": len(result.actions),
            "stop_triggered": result.stop.triggered,
        },
        "trace": trace,
        "checks": checks,
        "attempts": [item.model_dump(mode="json") for item in result.attempts],
        "failure": result.failure.model_dump(mode="json") if result.failure is not None else None,
    }


__all__ = [
    "FakeLLM",
    "FakeResponse",
    "REGISTRY_PATH",
    "SequenceLLM",
    "StreamingLLM",
    "SUPPORTED_CASES",
    "available_evaluator_cases",
    "embed_reasoning_context",
    "load_reasoning_registry",
    "run_reasoning_case",
]
