import pytest

from app.config import Settings


def test_settings_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "something")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-value")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")

    s = Settings()

    assert s.llm_provider == "something"
    assert s.anthropic_api_key is not None
    assert s.anthropic_api_key.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(s)
    assert s.cors_origin_list == ["http://a.test", "http://b.test"]
