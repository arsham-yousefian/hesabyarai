from app.ai import providers


def test_system_prompt_forbids_fabrication_and_direct_financial_writes():
    assert "جعل نکن" in providers.SYSTEM_PROMPT
    assert "ثبت" in providers.SYSTEM_PROMPT


def test_generate_financial_answer_falls_back_when_provider_is_unavailable(monkeypatch):
    class BrokenProvider:
        def chat(self, prompt, context):
            raise providers.ProviderError("offline")

    monkeypatch.setattr(providers, "get_provider", lambda: BrokenProvider())
    monkeypatch.setattr(providers.settings, "ai_enabled", True)
    answer, mode = providers.generate_financial_answer("سود؟", "سود برابر ۱۰۰ است")
    assert "سود برابر ۱۰۰ است" in answer
    assert mode == "deterministic-fallback"


def test_openai_compatible_provider_is_selected(monkeypatch):
    monkeypatch.setattr(providers.settings, "ai_provider", "openai-compatible")
    assert isinstance(providers.get_provider(), providers.OpenAICompatibleProvider)


def test_ollama_sends_history_and_non_streaming_contract(monkeypatch):
    captured = {}

    def post(url, payload, headers=None):
        captured.update(payload)
        assert url.endswith("/api/chat")
        return {"message": {"content": " پاسخ "}}

    monkeypatch.setattr(providers, "_post_json", post)
    result = providers.OllamaProvider().chat(
        "توضیح بده", "سود 100 ریال", [{"role": "user", "content": "سود؟"}]
    )
    assert result == "پاسخ"
    assert captured["stream"] is False
    assert captured["messages"][-2]["content"] == "سود؟"
    assert captured["messages"][-1]["content"] == "توضیح بده"


def test_missing_model_is_not_healthy(monkeypatch):
    monkeypatch.setattr(providers, "_request_json", lambda *a, **k: {"models": []})
    result = providers.OllamaProvider().health()
    assert result["available"] is False
    assert result["service_available"] is True
    assert "ollama pull" in result["error"]


def test_latest_tag_alias_is_healthy(monkeypatch):
    monkeypatch.setattr(providers.settings, "ai_model", "qwen2.5")
    monkeypatch.setattr(
        providers,
        "_request_json",
        lambda *a, **k: {"models": [{"name": "qwen2.5:latest"}]},
    )
    assert providers.OllamaProvider().health()["available"] is True


import pytest


@pytest.mark.parametrize(
    "response",
    [
        [],
        {"message": None},
        {"message": {"content": " "}},
        {"message": {"content": 123}},
    ],
)
def test_bad_model_response_falls_back(monkeypatch, response):
    monkeypatch.setattr(providers.settings, "ai_enabled", True)
    monkeypatch.setattr(providers.settings, "ai_provider", "ollama")
    monkeypatch.setattr(providers, "_post_json", lambda *a, **k: response)
    answer, mode = providers.generate_financial_answer("سود؟", "سود 100 ریال")
    assert mode == "deterministic-fallback"
    assert "100" in answer
