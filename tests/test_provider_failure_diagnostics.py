"""Provider-resilience contract tests for the reasoning gateway.

These tests deliberately use local fakes.  They verify that a real provider
failure remains distinguishable from a protocol/compatibility issue and that
the gateway never manufactures a successful reasoning result.
"""

import json

from core.reasoning_gateway import ReasoningGateway, ReasoningGatewayLimits


def _payload() -> dict:
    return {
        "hypotheses": [{
            "hypothesis_id": "h1",
            "claim": "The target exposes an observable surface.",
        }],
        "actions": [{
            "action_type": "observe",
            "tool_name": "surface_probe",
            "hypothesis_id": "h1",
        }],
        "stop": {"triggered": False},
    }


class _Response:
    def __init__(self, content):
        self.content = content


class _ErrorLLM:
    provider = "diagnostic-provider"
    base_url = "https://provider.example/v1"

    def __init__(self, error):
        self.error = error
        self.calls = 0

    def invoke(self, _messages):
        self.calls += 1
        raise self.error


class _SequenceLLM:
    provider = "recovering-provider"
    base_url = "https://provider-recovery.example/v1"

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def invoke(self, _messages):
        self.calls += 1
        value = self.responses.pop(0)
        if isinstance(value, BaseException):
            raise value
        return _Response(value)


class _StreamRejectedLLM:
    provider = "stream-provider"
    base_url = "https://stream-fallback.example/v1"

    def __init__(self):
        self.calls = []

    def stream(self, _messages):
        self.calls.append("stream")
        raise TypeError("stream unsupported by this provider")

    def invoke(self, _messages):
        self.calls.append("invoke")
        return _Response(json.dumps(_payload()))


class _PartialStreamLLM:
    provider = "partial-stream-provider"
    base_url = "https://partial-stream.example/v1"

    def stream(self, _messages):
        yield {"choices": [{"delta": {"content": '{"hypotheses":'}}]}
        raise ConnectionError("provider socket closed")

    def invoke(self, _messages):
        raise AssertionError("a real stream failure must not become sync success")


def _gateway(factory, *, limits=None, models=None):
    return ReasoningGateway(
        (models or ["diagnostic-model"])[0],
        (models or ["diagnostic-model"])[1:],
        llm_factory=factory,
        limits=limits or ReasoningGatewayLimits(
            provider_retry_attempts=0,
            semantic_retry_attempts=0,
            progress_poll_seconds=0.05,
        ),
    )


def _reason(gateway):
    return gateway.reason(
        goal="Inspect the authorized lab",
        structured_context={"target": "https://lab.example"},
        available_capabilities=[{"tool_name": "surface_probe", "risk": "read_only"}],
        session_id="session-diagnostics",
        cycle_id="cycle-diagnostics",
        mission_phase="recon",
    )


def test_failed_provider_attempt_has_correlated_redacted_actionable_diagnostics():
    secret = "Bearer super-secret-provider-token-123456789"
    llm = _ErrorLLM(RuntimeError(
        f"provider crashed Authorization: {secret} at https://provider.example/v1"
    ))

    result = _reason(_gateway(lambda _model_id: llm))

    assert result.success is False
    assert result.failure is not None
    assert len(result.attempts) == 1
    attempt = result.attempts[0]
    assert attempt.provider == "diagnostic-provider"
    assert attempt.model_id == "diagnostic-model"
    assert attempt.variant == "sync"
    assert attempt.failure_class == "runtime"
    assert attempt.error_code == "provider_runtime_error"
    assert attempt.request_id
    assert attempt.correlation_id == result.trace.correlation_id
    assert attempt.error_detail
    assert secret not in attempt.error_detail
    assert "provider.example" not in attempt.error_detail
    assert result.failure.last_error_code == "provider_runtime_error"
    assert result.failure.last_failure_class == "runtime"
    assert result.failure.correlation_id == result.trace.correlation_id
    assert result.failure.diagnostic_digest == result.trace.diagnostic_digest
    assert result.trace.diagnostic_digest


def test_compatibility_failure_is_not_classified_as_provider_runtime_failure():
    llm = _ErrorLLM(TypeError("unexpected keyword argument chat_template_kwargs"))

    result = _reason(_gateway(lambda _model_id: llm))

    assert result.success is False
    attempt = result.attempts[0]
    assert attempt.failure_class == "compatibility"
    assert attempt.error_code == "provider_compatibility_error"
    assert attempt.variant == "sync"
    assert result.failure.last_failure_class == "compatibility"


def test_later_transient_success_is_explicitly_recovered_not_all_provider_failure():
    llm = _SequenceLLM([
        ConnectionError("temporary provider connection reset"),
        json.dumps(_payload()),
    ])
    gateway = _gateway(
        lambda _model_id: llm,
        models=["recovering-model"],
        limits=ReasoningGatewayLimits(
            provider_retry_attempts=1,
            provider_retry_backoff_seconds=0,
            retry_on_timeout=True,
            semantic_retry_attempts=0,
            progress_poll_seconds=0.05,
        ),
    )

    result = _reason(gateway)

    assert result.success is True
    assert result.failure is None
    assert llm.calls == 2
    assert [item.status for item in result.attempts] == ["failed", "succeeded"]
    assert result.attempts[0].failure_class == "transport"
    assert result.attempts[0].error_code == "provider_connection_error"
    assert result.attempts[0].recovered_by_attempt == 2
    assert result.attempts[1].correlation_id == result.trace.correlation_id
    assert result.trace.diagnostic_digest


def test_stream_compatibility_fallback_preserves_failed_variant_diagnostic():
    llm = _StreamRejectedLLM()
    result = _reason(_gateway(lambda _model_id: llm, models=["stream-model"]))

    assert result.success is True
    assert llm.calls == ["stream", "invoke"]
    attempt = result.attempts[0]
    assert attempt.variant == "stream_to_sync"
    assert attempt.compatibility_failures
    diagnostic = attempt.compatibility_failures[0]
    assert diagnostic["provider"] == "stream-provider"
    assert diagnostic["model_id"] == "stream-model"
    assert diagnostic["variant"] == "stream"
    assert diagnostic["failure_class"] == "compatibility"
    assert diagnostic["error_code"] == "provider_compatibility_error"
    assert diagnostic["correlation_id"] == result.trace.correlation_id


def test_partial_stream_failure_is_failed_and_keeps_partial_digest():
    llm = _PartialStreamLLM()
    result = _reason(_gateway(lambda _model_id: llm, models=["partial-stream-model"]))

    assert result.success is False
    assert result.failure is not None
    attempt = result.attempts[0]
    assert attempt.variant == "stream"
    assert attempt.failure_class == "transport"
    assert attempt.error_code == "provider_connection_error"
    assert attempt.output_bytes > 0
    assert attempt.output_digest
    assert attempt.termination_confirmed is True
    assert result.failure.last_error_code == "provider_connection_error"


def test_empty_sync_response_cannot_be_reported_as_success():
    class EmptyLLM:
        provider = "empty-provider"
        base_url = "https://empty-provider.example/v1"

        def invoke(self, _messages):
            return None

    result = _reason(_gateway(lambda _model_id: EmptyLLM(), models=["empty-model"]))

    assert result.success is False
    assert result.failure is not None
    assert result.attempts[0].failure_class == "protocol"
    assert result.attempts[0].error_code == "response_content_not_text"
