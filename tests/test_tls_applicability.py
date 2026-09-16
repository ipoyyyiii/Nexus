import importlib
import subprocess as real_subprocess

from core.recon_orchestrator import ReconOrchestrator


class _Logger:
    def __init__(self):
        self.entries = []

    def add_log(self, *args, **kwargs):
        self.entries.append((args, kwargs))


def _scanner_module(monkeypatch):
    module = importlib.import_module("tools.ssl_scanner")
    logger = _Logger()
    monkeypatch.setattr(module, "_logger", lambda: logger)
    monkeypatch.setattr(module, "check_cancelled", lambda _logger: False)
    return module, logger


def test_http_tls_scan_is_typed_not_applicable_and_never_approves(monkeypatch):
    module, logger = _scanner_module(monkeypatch)

    def approval_must_not_run(**_kwargs):
        raise AssertionError("HTTP TLS applicability must be decided before approval")

    monkeypatch.setattr(module, "require_approval", approval_must_not_run)

    result = module.ssl_scanner(url="http://fixture.test:8080/app")

    assert result.status == "skipped"
    assert result.metrics["skip_reason"] == "tls_not_applicable_http"
    assert result.metrics["skip_class"] == "not_applicable"
    assert any("tls_not_applicable_http" in str(entry) for entry in logger.entries)


def test_recon_plan_skips_both_tls_capabilities_for_plain_http_without_coverage_debt():
    orchestrator = ReconOrchestrator(
        config={"recon": {"r2_active_enabled": True}},
        registry_lookup=lambda _name: object(),
    )

    plan = orchestrator.plan(
        "http://fixture.test:8080/app",
        "session-1",
        selected_tools=["SSL/TLS Analyzer", "ssl_scanner"],
        approval_granted=True,
    )
    by_name = {item["public_name"]: item for item in plan}

    for name in ("SSL/TLS Analyzer", "ssl_scanner"):
        assert by_name[name]["status"] == "skipped"
        assert by_name[name]["reason"] == "tls_not_applicable_http"
        assert by_name[name]["skip_class"] == "not_applicable"
        assert by_name[name]["coverage_required"] is False


def test_https_tls_target_remains_applicable_and_preserves_non_default_port():
    module = importlib.import_module("tools.ssl_scanner")
    target = module._tls_target("https://fixture.test:8443/app")

    assert target["state"] == "applicable"
    assert target["scheme"] == "https"
    assert target["host"] == "fixture.test"
    assert target["port"] == 8443
    assert module._testssl_target(target) == "fixture.test:8443"

    orchestrator = ReconOrchestrator(
        config={"recon": {"r2_active_enabled": True}},
        registry_lookup=lambda _name: object(),
    )
    plan = orchestrator.plan(
        "https://fixture.test:8443/app",
        "session-1",
        selected_tools=["SSL/TLS Analyzer", "ssl_scanner"],
        approval_granted=True,
    )
    by_name = {item["public_name"]: item for item in plan}

    assert by_name["SSL/TLS Analyzer"]["status"] == "eligible"
    assert by_name["ssl_scanner"]["status"] == "eligible"
    assert orchestrator.tool_kwargs(
        "SSL/TLS Analyzer",
        "https://fixture.test:8443/app",
        "session-1",
    ) == {"domain": "fixture.test", "port": 8443}


def test_malformed_tls_target_is_an_explicit_failure(monkeypatch):
    module, _logger = _scanner_module(monkeypatch)

    result = module.ssl_scanner(url="fixture.test/no-scheme")

    assert result.status == "failed"
    assert "tls_target_invalid_url" in result.summary
    assert result.errors


def test_tls_transport_failure_is_distinct_from_http_inapplicability(monkeypatch):
    module, _logger = _scanner_module(monkeypatch)
    monkeypatch.setattr(module, "require_approval", lambda **_kwargs: True)

    def fail_transport(*_args, **_kwargs):
        raise ConnectionError("TLS endpoint refused the connection")

    monkeypatch.setattr(module.subprocess, "run", fail_transport)

    result = module.ssl_scanner(url="https://fixture.test:443/app")

    assert result.status == "failed"
    assert result.metrics.get("skip_class") is None
    assert result.errors[0].retryable is True
    assert "tls_scan_transport_or_execution_error" in result.summary


def test_tls_command_failure_is_not_reported_as_clean_scan(monkeypatch):
    module, _logger = _scanner_module(monkeypatch)
    monkeypatch.setattr(module, "require_approval", lambda **_kwargs: True)

    def failed_command(*_args, **_kwargs):
        return real_subprocess.CompletedProcess(
            args=["testssl"],
            returncode=2,
            stdout="",
            stderr="handshake failed",
        )

    monkeypatch.setattr(module.subprocess, "run", failed_command)

    result = module.ssl_scanner(url="https://fixture.test")

    assert result.status == "failed"
    assert "tls_scan_command_failed" in result.summary
    assert "No SSL/TLS issues found" not in result.summary


def test_tls_timeout_is_partial_and_retryable(monkeypatch):
    module, _logger = _scanner_module(monkeypatch)
    monkeypatch.setattr(module, "require_approval", lambda **_kwargs: True)

    def timeout(*_args, **_kwargs):
        raise module.subprocess.TimeoutExpired(["testssl"], 600)

    monkeypatch.setattr(module.subprocess, "run", timeout)

    result = module.ssl_scanner(url="https://fixture.test")

    assert result.status == "partial"
    assert result.errors[0].retryable is True
    assert "tls_scan_timeout" in result.summary


def test_invalid_tls_target_is_visible_in_recon_plan_as_required_input_failure():
    orchestrator = ReconOrchestrator(
        config={"recon": {"r2_active_enabled": True}},
        registry_lookup=lambda _name: object(),
    )

    plan = orchestrator.plan(
        "fixture.test/no-scheme",
        "session-1",
        selected_tools=["SSL/TLS Analyzer", "ssl_scanner"],
        approval_granted=True,
    )
    by_name = {item["public_name"]: item for item in plan}

    for name in ("SSL/TLS Analyzer", "ssl_scanner"):
        assert by_name[name]["status"] == "unavailable"
        assert by_name[name]["reason"] == "tls_target_invalid"
        assert by_name[name]["skip_class"] == "invalid_target"

    # The analyzer is part of the baseline perimeter lane and therefore makes
    # the malformed target an explicit required-coverage input failure. The
    # standalone testssl scanner is an optional R2 perimeter capability; its
    # invalid input remains visible without turning optional R2 into baseline
    # coverage debt.
    assert by_name["SSL/TLS Analyzer"]["coverage_required"] is True
    assert by_name["ssl_scanner"]["coverage_required"] is False
