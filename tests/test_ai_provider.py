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
