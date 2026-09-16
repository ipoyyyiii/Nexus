from types import SimpleNamespace

import tools.playwright_tools as browser_tools


def _context(*, authorized: bool, authorized_origin: str, target_origin: str):
    return SimpleNamespace(
        authorized_lab_mode=authorized,
        authorized_lab_origin=authorized_origin,
        target_origin=target_origin,
    )


def test_authorized_local_https_origin_can_use_self_signed_lab_certificate(monkeypatch):
    monkeypatch.setattr(browser_tools, "_tls_errors_ignored", lambda: False)
    monkeypatch.setattr(
        browser_tools,
        "_browser_context",
        lambda: _context(
            authorized=True,
            authorized_origin="https://host.docker.internal:8444",
            target_origin="https://host.docker.internal:8444/benchmark/",
        ),
    )

    assert browser_tools._browser_tls_errors_ignored(
        "https://host.docker.internal:8444/benchmark/"
    ) is True


def test_tls_exception_does_not_widen_to_external_origin_or_other_port(monkeypatch):
    monkeypatch.setattr(browser_tools, "_tls_errors_ignored", lambda: False)
    monkeypatch.setattr(
        browser_tools,
        "_browser_context",
        lambda: _context(
            authorized=True,
            authorized_origin="https://host.docker.internal:8444",
            target_origin="https://host.docker.internal:8444/benchmark/",
        ),
    )

    assert browser_tools._browser_tls_errors_ignored(
        "https://host.docker.internal:8445/benchmark/"
    ) is False
    assert browser_tools._browser_tls_errors_ignored(
        "https://example.test/"
    ) is False


def test_unapproved_context_keeps_tls_verification_enabled(monkeypatch):
    monkeypatch.setattr(browser_tools, "_tls_errors_ignored", lambda: False)
    monkeypatch.setattr(
        browser_tools,
        "_browser_context",
        lambda: _context(
            authorized=False,
            authorized_origin="https://host.docker.internal:8444",
            target_origin="https://host.docker.internal:8444/benchmark/",
        ),
    )

    assert browser_tools._browser_tls_errors_ignored(
        "https://host.docker.internal:8444/benchmark/"
    ) is False
