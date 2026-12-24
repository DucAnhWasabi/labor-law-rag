"""LLM judge: family check, separate config, schema handling."""

import json

import pytest

from app.config import Settings
from app.evaluation import judge as jg
from app.evaluation.refs import Ref
from app.providers import LLMResponse, LLMSchemaError, get_llm_provider

GOOD = {"explanation": "ok", "correctness": "correct", "faithful": True, "references_match": "yes"}


@pytest.mark.parametrize(
    ("model", "family"),
    [
        ("openai/gpt-oss-120b", "openai"),
        ("gpt-oss:120b", "openai"),
        ("qwen/qwen3.8-27b", "qwen"),
        ("meta-models/muse-spark-open", "meta"),
        ("claude-sonnet-5-6", "anthropic"),
        ("something-else", None),
    ],
)
def test_model_family(model, family) -> None:
    assert jg.model_family(model) == family


def _settings(**kw) -> Settings:
    base = dict(
        llm_provider="openai_compatible",
        llm_model="openai/gpt-oss-120b",
        judge_provider="openai_compatible",
        judge_model="qwen/qwen3.8-27b",
    )
    return Settings(**{**base, **kw})


def test_judge_must_be_another_family() -> None:
    assert "qwen" in jg.check_judge_family(_settings())
    with pytest.raises(jg.JudgeConfigError, match="same family"):
        jg.check_judge_family(_settings(judge_model="openai/gpt-oss-20b"))
    with pytest.raises(jg.JudgeConfigError, match="Unknown model family"):
        jg.check_judge_family(_settings(judge_model="mystery-model"))
    assert "skipped" in jg.check_judge_family(_settings(judge_provider="fake"))


def test_judge_settings_are_separate() -> None:
    s = _settings(
        judge_base_url="https://judge.example/v1",
        judge_effort="low",
        judge_api_key="judge-key",
        llm_api_key="answer-key",
    )
    js = jg.judge_settings(s)
    assert (js.llm_model, js.llm_base_url, js.llm_effort) == (
        "qwen/qwen3.8-27b",
        "https://judge.example/v1",
        "low",
    )
    assert js.llm_api_key.get_secret_value() == "judge-key"
    assert s.llm_model == "openai/gpt-oss-120b"  # the original is untouched


class Scripted:
    def __init__(self, texts: list[str]) -> None:
        self.texts = list(texts)
        self.calls = 0

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        assert json_schema is jg.JUDGE_SCHEMA and system == jg.JUDGE_SYSTEM_PROMPT
        self.calls += 1
        return LLMResponse(self.texts.pop(0), 30, 7, "judge-model", "end_turn")


def test_grade_retries_one_bad_output_and_sums_tokens() -> None:
    llm = Scripted(["not json", json.dumps(GOOD)])
    v = jg.Judge(llm).grade("msg")
    assert v.correctness == "correct" and v.faithful and v.references_match == "yes"
    assert (v.input_tokens, v.output_tokens, llm.calls) == (60, 14, 2)


def test_grade_fails_after_two_bad_outputs() -> None:
    with pytest.raises(LLMSchemaError):
        jg.Judge(Scripted(["{}", '{"correctness": "great"}'])).grade("msg")


def test_fake_llm_returns_a_valid_judge_answer() -> None:
    llm = get_llm_provider(Settings(llm_provider="fake"))
    v = jg.Judge(llm).grade("msg")
    assert v.correctness == "correct" and v.references_match == "yes"


def test_judge_message_marks_references_that_do_not_exist() -> None:
    msg = jg.build_judge_message("q", "ref", "theo khoản 9 Điều 25", [], [(Ref(25, "9"), None)])
    assert "khoản 9 Điều 25: KHÔNG TỒN TẠI" in msg
    assert "(không trích dẫn khoản nào)" in msg
