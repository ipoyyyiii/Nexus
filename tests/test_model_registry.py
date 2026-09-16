from core.model_registry import build_chat_llm, build_llm


def test_local_crewai_llm_keeps_ngrok_header_out_of_request_params(monkeypatch):
    monkeypatch.setenv("NEXUS_LOCAL_LLM_ENABLED", "true")
    monkeypatch.setenv(
        "NEXUS_LOCAL_LLM_BASE_URL",
        "https://provider.example/v1",
    )
    monkeypatch.setenv("NEXUS_LOCAL_LLM_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MODELS", "ravenx-cyberagent")

    llm = build_llm("local-ravenx-cyberagent")

    assert "additional_params" not in llm.additional_params
    assert llm.default_headers == {
        "ngrok-skip-browser-warning": "true",
    }


def test_raw_provider_model_id_cannot_fall_back_to_openrouter(monkeypatch):
    monkeypatch.setenv("NEXUS_LOCAL_LLM_ENABLED", "true")
    monkeypatch.setenv(
        "NEXUS_LOCAL_LLM_BASE_URL",
        "https://provider.example/v1",
    )
    monkeypatch.setenv("NEXUS_LOCAL_LLM_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MODELS", "ravenx-cyberagent")
    monkeypatch.setenv("OPENROUTER_API_KEY", "should-not-be-used")

    llm = build_llm("ravenx-cyberagent")

    assert llm.model == "ravenx-cyberagent"
    assert llm.base_url == "https://provider.example/v1"


def test_unregistered_explicit_local_model_id_stays_on_local_endpoint(monkeypatch):
    monkeypatch.setenv("NEXUS_LOCAL_LLM_ENABLED", "true")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MODELS", "local-dolphin3-cyber")
    monkeypatch.setenv("OPENROUTER_API_KEY", "stale-key")

    chat = build_chat_llm("qwen3.8-hauhaucs")

    assert chat.model_name == "qwen3.8-hauhaucs"
    assert chat.openai_api_base == "https://provider.example/v1"


def test_enabled_local_provider_is_default_even_with_stale_openrouter_key(monkeypatch):
    monkeypatch.setenv("NEXUS_LOCAL_LLM_ENABLED", "true")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MODELS", "ravenx-cyberagent")
    monkeypatch.setenv("OPENROUTER_API_KEY", "stale-key")

    llm = build_llm()
    chat = build_chat_llm()

    assert llm.model == "ravenx-cyberagent"
    assert llm.base_url == "https://provider.example/v1"
    assert chat.model_name == "ravenx-cyberagent"
    assert chat.openai_api_base == "https://provider.example/v1"


def test_local_chat_client_is_proxy_independent_http11_and_provider_bounded(monkeypatch):
    monkeypatch.setenv("NEXUS_LOCAL_LLM_ENABLED", "true")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_API_KEY", "test-key")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MODELS", "dolphin3-cyber")
    monkeypatch.setenv("NEXUS_LOCAL_LLM_MAX_COMPLETION_TOKENS", "2048")

    chat = build_chat_llm("local-dolphin3-cyber", timeout_seconds=90)
    client = chat.http_client

    assert client is not None
    assert client._trust_env is False
    assert client._transport._pool._http2 is False
    assert chat.max_tokens == 2048
