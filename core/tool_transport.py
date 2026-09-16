"""Guarded compatibility facades for legacy tool transports.

Tools may keep their historical ``requests``/``subprocess`` call shape while
all actual I/O is routed through the Stage 5 safety kernel or sandbox.  This
module is an explicit boundary and is the only compatibility import allowed
in tools and engines.
"""

from __future__ import annotations

import os
import ssl as _ssl
import socket as _socket
import subprocess as _subprocess
import threading as _threading
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit

import requests as _requests
import httpx as _httpx

from core.execution_contract import ResourceBudgetV1
from core.identity_context import get_execution_context
from core.safety_kernel import SafetyKernel, SafetyViolation, GuardedHttpClient


_PROVIDER_HTTP_CLIENTS: dict[float, _httpx.Client] = {}
_PROVIDER_HTTP_CLIENTS_LOCK = _threading.Lock()


def provider_http_client(timeout_seconds: float | None = None) -> _httpx.Client:
    """Return a proxy-independent HTTP/1.1 client for model providers.

    Provider calls are still initiated by the model SDK and governed by the
    reasoning gateway. Keeping this client in the transport boundary prevents
    local ngrok inference from inheriting notebook proxy variables or
    negotiating HTTP/2 with a tunnel that is only reliable over HTTP/1.1.
    """

    try:
        effective_timeout = max(30.0, float(timeout_seconds or 600.0))
    except (TypeError, ValueError):
        effective_timeout = 600.0
    profile = round(effective_timeout, 3)
    with _PROVIDER_HTTP_CLIENTS_LOCK:
        existing = _PROVIDER_HTTP_CLIENTS.get(profile)
        if existing is not None and not existing.is_closed:
            return existing
        timeout = _httpx.Timeout(
            connect=min(30.0, effective_timeout),
            read=effective_timeout,
            write=min(60.0, effective_timeout),
            pool=min(30.0, effective_timeout),
        )
        client = _httpx.Client(
            http2=False,
            trust_env=False,
            follow_redirects=True,
            timeout=timeout,
        )
        _PROVIDER_HTTP_CLIENTS[profile] = client
        return client


def _context():
    context = get_execution_context()
    if context is None or not context.session_id:
        raise SafetyViolation("missing_execution_context", "Network/process capability requires an active tool context.")
    return context


def _client() -> GuardedHttpClient:
    context = _context()
    kernel = context.safety_kernel
    if kernel is None:
        raise SafetyViolation("missing_safety_kernel", "Guarded transport has no safety kernel.")
    return GuardedHttpClient(
        kernel,
        context.session_id,
        job_id=context.job_id,
        attempt_id=context.attempt_id,
        tool_run_id=context.tool_run_id,
        budget=context.budget or ResourceBudgetV1(),
    )


class GuardedSession:
    """Requests-like, context-bound session with no cross-job state."""

    def __init__(self):
        self.headers: dict[str, str] = {}
        self.cookies: dict[str, str] = {}
        self.verify = True
        self.proxies: dict[str, str] | None = None

    def request(self, method: str, url: str, **kwargs: Any):
        requested_proxies = kwargs.pop("proxies", None)
        if self.proxies and requested_proxies is None:
            requested_proxies = self.proxies
        headers = dict(self.headers)
        headers.update(kwargs.pop("headers", {}) or {})
        cookies = dict(self.cookies)
        cookies.update(kwargs.pop("cookies", {}) or {})
        if headers:
            kwargs["headers"] = headers
        if cookies:
            kwargs["cookies"] = cookies
        kwargs.setdefault("verify", self.verify)
        if requested_proxies:
            kwargs["proxies"] = requested_proxies
        response = _client().request(method, url, **kwargs)
        try:
            self.cookies.update(response.cookies.get_dict())
        except Exception:
            pass
        return response

    def get(self, url: str, **kwargs: Any):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any):
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any):
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any):
        return self.request("DELETE", url, **kwargs)


class GuardedRequestsFacade:
    Session = GuardedSession
    exceptions = _requests.exceptions
    Timeout = _requests.Timeout
    RequestException = _requests.RequestException
    Response = _requests.Response

    def request(self, method: str, url: str, **kwargs: Any):
        return _client().request(method, url, **kwargs)

    def get(self, url: str, **kwargs: Any):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any):
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any):
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any):
        return self.request("DELETE", url, **kwargs)

    # Do not expose the underlying requests module through a dynamic fallback.
    # Only the compatibility surface above is intentionally available.

guarded_requests = GuardedRequestsFacade()


class ProviderHttpClient(GuardedHttpClient):
    """Named provider boundary; the kernel still enforces configured origins."""

    def request(self, method: str, url: str, *, provider_id: str, **kwargs: Any):
        kwargs["provider_id"] = provider_id
        return super().request(method, url, **kwargs)


class GuardedResolver:
    """DNS facade that records and scopes every resolution."""

    def _check(self, host: str, port: int = 443) -> None:
        context = _context()
        target = f"https://{host}:{port}"
        kernel = context.safety_kernel
        if kernel is None:
            raise SafetyViolation("missing_safety_kernel", "DNS capability has no safety kernel.")
        kernel.require(context.session_id, "dns_resolve", target, job_id=context.job_id, attempt_id=context.attempt_id, identity_id=context.identity_id, tool_run_id=context.tool_run_id, budget=context.budget or ResourceBudgetV1())

    def gethostbyname(self, host: str) -> str:
        self._check(host)
        return _socket.gethostbyname(host)

    def gethostbyname_ex(self, host: str):
        self._check(host)
        return _socket.gethostbyname_ex(host)

    def getaddrinfo(self, host: str, port: Any, *args: Any, **kwargs: Any):
        self._check(host, int(port or 443))
        return _socket.getaddrinfo(host, port, *args, **kwargs)

    def gethostbyaddr(self, address: str):
        context = _context()
        if context.safety_kernel is None:
            raise SafetyViolation("missing_safety_kernel", "Reverse DNS has no safety kernel.")
        return _socket.gethostbyaddr(address)

    def resolve(self, host: str, record_type: str = "A", *args: Any, **kwargs: Any):
        self._check(host)
        import dns.resolver as real_resolver
        return real_resolver.resolve(host, record_type, *args, **kwargs)


class _DnsFacade:
    resolver = GuardedResolver()
    try:
        import dns.exception as exception
    except Exception:
        exception = type("DnsExceptionModule", (), {})()


guarded_dns = _DnsFacade()


class GuardedSocket:
    def __init__(self, family: int = _socket.AF_INET, kind: int = _socket.SOCK_STREAM, proto: int = 0):
        self._family = family
        self._kind = kind
        self._proto = proto
        self._sock = _socket.socket(family, kind, proto)

    def settimeout(self, value: float) -> None:
        self._sock.settimeout(value)

    def connect_ex(self, address: tuple[str, int]) -> int:
        host, port = address
        context = _context()
        if int(port) not in {80, 443} and "raw-network" not in context.worker_capabilities:
            return 13
        if int(port) not in {80, 443} and not context.approval_granted:
            return 13
        if context.safety_kernel is None:
            return 13
        try:
            context.safety_kernel.require(context.session_id, "tcp_connect", f"https://{host}:{port}", job_id=context.job_id, attempt_id=context.attempt_id, identity_id=context.identity_id, tool_run_id=context.tool_run_id, budget=context.budget or ResourceBudgetV1(), approved=context.approval_granted)
            context.safety_kernel.account(
                context.session_id, context.job_id, f"https://{host}:{port}",
                budget=context.budget or ResourceBudgetV1(),
                attempt_id=context.attempt_id, tool_run_id=context.tool_run_id,
            )
            return self._sock.connect_ex(address)
        except Exception:
            return 13

    def close(self) -> None:
        self._sock.close()


class _SocketFacade:
    AF_INET = _socket.AF_INET
    AF_UNSPEC = _socket.AF_UNSPEC
    SOCK_STREAM = _socket.SOCK_STREAM
    SOCK_DGRAM = _socket.SOCK_DGRAM

    def socket(self, family: int = _socket.AF_INET, kind: int = _socket.SOCK_STREAM, proto: int = 0):
        return GuardedSocket(family, kind, proto)

    def create_connection(self, address: tuple[str, int], timeout: float | None = None, source_address: Any = None):
        host, port = address
        context = _context()
        if int(port) not in {80, 443} and ("raw-network" not in context.worker_capabilities or not context.approval_granted):
            raise SafetyViolation("raw_network_approval_required", "Raw TCP requires the raw-network worker and exact approval.")
        if context.safety_kernel is None:
            raise SafetyViolation("missing_safety_kernel", "TCP capability has no safety kernel.")
        context.safety_kernel.require(context.session_id, "tcp_connect", f"https://{host}:{port}", job_id=context.job_id, attempt_id=context.attempt_id, identity_id=context.identity_id, tool_run_id=context.tool_run_id, budget=context.budget or ResourceBudgetV1(), approved=context.approval_granted)
        context.safety_kernel.account(
            context.session_id, context.job_id, f"https://{host}:{port}",
            budget=context.budget or ResourceBudgetV1(),
            attempt_id=context.attempt_id, tool_run_id=context.tool_run_id,
        )
        return _socket.create_connection(address, timeout=timeout, source_address=source_address)

    def create_tls_connection(
        self,
        address: tuple[str, int],
        *,
        server_hostname: str,
        context: _ssl.SSLContext,
        timeout: float | None = None,
    ):
        """Open a scope-checked TLS socket, preferring IPv4 for Docker labs.

        The legacy TLS analyzer needs certificate-level access rather than an
        HTTP response.  It must still use the same safety kernel as every
        other network capability.  Non-default TLS ports are allowed only
        for the exact, explicitly authorized local-lab origin; other targets
        retain the existing raw-network approval requirement.
        """
        host, port = address
        port = int(port)
        context_state = _context()
        target = f"https://{host}:{port}"
        exact_local_lab = (
            bool(context_state.authorized_lab_mode)
            and str(context_state.authorized_lab_origin or "").rstrip("/").lower()
            == target.rstrip("/").lower()
        )
        if port not in {80, 443} and not (
            exact_local_lab
            or (
                "raw-network" in context_state.worker_capabilities
                and context_state.approval_granted
            )
        ):
            raise SafetyViolation(
                "raw_network_approval_required",
                "Non-default TLS ports require exact local-lab authorization or raw-network approval.",
            )
        if context_state.safety_kernel is None:
            raise SafetyViolation("missing_safety_kernel", "TLS capability has no safety kernel.")

        context_state.safety_kernel.require(
            context_state.session_id,
            "tls_connect",
            target,
            job_id=context_state.job_id,
            attempt_id=context_state.attempt_id,
            identity_id=context_state.identity_id,
            tool_run_id=context_state.tool_run_id,
            budget=context_state.budget or ResourceBudgetV1(),
            approved=context_state.approval_granted,
        )
        context_state.safety_kernel.account(
            context_state.session_id,
            context_state.job_id,
            target,
            budget=context_state.budget or ResourceBudgetV1(),
            attempt_id=context_state.attempt_id,
            tool_run_id=context_state.tool_run_id,
        )

        # Docker's host gateway can advertise an unreachable IPv6 address.
        # The lab's published endpoint is IPv4, so use an AF_INET socket and
        # retain an explicit timeout instead of inheriting a blocking connect.
        addresses = _socket.getaddrinfo(
            host,
            port,
            family=_socket.AF_INET,
            type=_socket.SOCK_STREAM,
        )
        last_error: BaseException | None = None
        for _family, _kind, _proto, _canonname, sockaddr in addresses:
            raw_sock = _socket.socket(_family, _kind, _proto)
            try:
                raw_sock.settimeout(timeout)
                raw_sock.connect(sockaddr)
                return context.wrap_socket(
                    raw_sock,
                    server_hostname=server_hostname,
                )
            except BaseException as exc:
                last_error = exc
                try:
                    raw_sock.close()
                except Exception:
                    pass
        if last_error is not None:
            raise last_error
        raise OSError(f"No IPv4 address resolved for {host}:{port}")


guarded_socket = _SocketFacade()


_COMMAND_IDS = {
    "sqlmap": "sqlmap_confirmation", "commix": "commix_confirmation",
    "hydra": "hydra_credential_test", "dalfox": "dalfox_confirmation",
    "gobuster": "gobuster_dir", "ffuf": "ffuf_dir",
    "nuclei": "nuclei_scan", "arjun": "arjun_discovery",
    "subfinder": "subfinder_enum", "nmap": "nmap_service_scan",
    "testssl": "testssl_scan", "tplmap": "tplmap_confirmation",
    "katana": "katana_crawl", "wpscan": "wpscan_scan",
    "graphql-cop.py": "graphql_cop", "jwt_tool.py": "jwt_tool_analysis",
}


def _command_id(argv: list[str]) -> str:
    executable = Path(argv[0]).name if argv else ""
    if executable == "python3":
        text = " ".join(argv)
        if "graphql-cop" in text:
            return "graphql_cop"
    return _COMMAND_IDS.get(executable, "")


class GuardedSubprocessFacade:
    PIPE = _subprocess.PIPE
    DEVNULL = _subprocess.DEVNULL
    TimeoutExpired = _subprocess.TimeoutExpired

    def run(self, argv: Iterable[str], input: Any = None, stdout: Any = None, stderr: Any = None, text: bool = False, timeout: int | float | None = None, shell: bool = False, **kwargs: Any):
        if shell:
            raise SafetyViolation("shell_forbidden", "shell=True is forbidden for tool execution.")
        args = [str(item) for item in argv]
        command_id = _command_id(args)
        if not command_id:
            raise SafetyViolation("command_not_allowlisted", "External command is not allowlisted.")
        context = _context()
        high_risk = {"hydra_credential_test", "nmap_service_scan", "naabu_scan", "sqlmap_confirmation", "commix_confirmation"}
        if command_id in high_risk and not context.approval_granted:
            raise SafetyViolation("approval_required", f"Command profile '{command_id}' requires exact approval.")
        if command_id in {"nmap_service_scan", "naabu_scan"}:
            if "raw-network" not in context.worker_capabilities:
                raise SafetyViolation("raw_network_worker_required", "Raw-network command requires the opt-in worker.")
        from core.sandbox_runner import SandboxedCommandRunner
        result = SandboxedCommandRunner().run(command_id, args[1:], stdin=input.decode() if isinstance(input, bytes) else (input or ""), session_id=context.session_id, job_id=context.job_id, attempt_id=context.attempt_id, tool_run_id=context.tool_run_id, timeout_seconds=int(timeout) if timeout else None)
        stdout_value = result.stdout if text else result.stdout.encode("utf-8", "replace")
        stderr_value = result.stderr if text else result.stderr.encode("utf-8", "replace")
        if result.run.timed_out:
            raise self.TimeoutExpired(args, timeout or 0, output=stdout_value, stderr=stderr_value)
        return _subprocess.CompletedProcess(args, result.run.exit_code or 0, stdout_value, stderr_value)

    def Popen(self, *args: Any, **kwargs: Any):
        raise SafetyViolation("popen_forbidden", "Use the bounded command runner instead of Popen.")

guarded_subprocess = GuardedSubprocessFacade()
