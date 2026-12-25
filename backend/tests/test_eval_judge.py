"""LLM judge: family check, separate config, schema handling."""

import json

import pytest

from app.config import Settings
from app.evaluation import judge as jg
from app.evaluation.refs import Ref
from app.providers import LLMResponse, LLMSchemaError, get_llm_provider


def _out(statuses=("covered",), wrong=(), unsupported=(), refs="yes", uncited=()) -> dict:
    extra = [{"claim": c, "kind": "wrong"} for c in wrong]
    extra += [{"claim": c, "kind": "unsupported"} for c in unsupported]
    return {
        "points": [{"index": n, "status": st, "note": "-"} for n, st in enumerate(statuses, 1)],
        "extra_claims": extra,
        "citation_unsupported": list(uncited),
        "references_match": refs,
        "explanation": "ok",
    }


GOOD = _out()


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
    v = jg.Judge(llm).grade("msg", 1)
    assert v.correctness == "correct" and v.faithful and v.references_match == "yes"
    assert (v.required_covered, v.required_total, v.judge_version) == (1, 1, 3)
    assert (v.input_tokens, v.output_tokens, llm.calls) == (60, 14, 2)


def test_grade_fails_after_two_bad_outputs() -> None:
    with pytest.raises(LLMSchemaError):
        jg.Judge(Scripted(["{}", '{"correctness": "great"}'])).grade("msg", 1)


def test_one_verdict_per_required_point_or_retry() -> None:
    llm = Scripted([json.dumps(_out(["covered"])), json.dumps(_out(["covered", "missing"]))])
    v = jg.Judge(llm).grade("msg", 2)  # first output graded 1 of 2 points: retried
    assert llm.calls == 2 and v.correctness == "partial" and v.required_covered == 1
    with pytest.raises(LLMSchemaError, match="do not match the 2 required points"):
        jg.Judge(Scripted([json.dumps(GOOD)] * 2)).grade("msg", 2)


@pytest.mark.parametrize(
    ("statuses", "wrong", "expected"),
    [
        (["covered", "covered"], [], "correct"),
        (["covered", "missing"], [], "partial"),
        (["missing", "missing"], [], "partial"),
        (["covered", "wrong"], [], "incorrect"),
        (["missing", "wrong"], [], "incorrect"),
        (["covered", "covered"], ["sai chủ thể"], "incorrect"),
        (["covered", "missing"], ["sai số ngày"], "incorrect"),
    ],
)
def test_correctness_is_computed_from_the_points(statuses, wrong, expected) -> None:
    assert jg.correctness_of(statuses, wrong) == expected
    v = jg.Judge(Scripted([json.dumps(_out(statuses, wrong))])).grade("msg", len(statuses))
    assert v.correctness == expected


def test_faithful_ignores_missing_points() -> None:
    """Faithful looks only at what the answer says: an omission is not unfaithful."""
    v = jg.Judge(Scripted([json.dumps(_out(["missing", "missing"]))])).grade("msg", 2)
    assert v.faithful and v.correctness == "partial"
    v = jg.Judge(Scripted([json.dumps(_out(["covered"], unsupported=["x"]))])).grade("msg", 1)
    assert not v.faithful and v.correctness == "correct"
    assert v.unsupported_claims == ["x"] and v.wrong_claims == []


def test_extra_claims_are_sorted_like_the_grading_page() -> None:
    """Mode B step 2: unsupported -> not faithful; wrong -> not faithful and incorrect."""
    v = jg.Judge(Scripted([json.dumps(_out(["covered"]))])).grade("msg", 1)
    assert (v.faithful, v.correctness) == (True, "correct")
    v = jg.Judge(Scripted([json.dumps(_out(["covered"], unsupported=["thêm"]))])).grade("msg", 1)
    assert (v.faithful, v.correctness) == (False, "correct")
    v = jg.Judge(Scripted([json.dumps(_out(["covered"], wrong=["sai"]))])).grade("msg", 1)
    assert (v.faithful, v.correctness) == (False, "incorrect")
    assert v.extra_claims == [{"claim": "sai", "kind": "wrong"}]


def test_citation_support_is_a_separate_metric() -> None:
    """A claim found in the context but not in the cited clauses keeps the answer
    faithful; it only fails citation support."""
    v = jg.Judge(Scripted([json.dumps(_out(["covered"], uncited=["ý một"]))])).grade("msg", 1)
    assert v.faithful and v.correctness == "correct"
    assert not v.citation_supported and v.citation_unsupported == ["ý một"]
    v = jg.Judge(Scripted([json.dumps(GOOD)])).grade("msg", 1)
    assert v.citation_supported


def test_fake_llm_returns_a_valid_judge_answer() -> None:
    llm = get_llm_provider(Settings(llm_provider="fake"))
    v = jg.Judge(llm).grade("msg", 0)  # the fake gives an empty point list
    assert v.correctness == "correct" and v.references_match == "yes"


def test_judge_message_marks_references_that_do_not_exist() -> None:
    msg = jg.build_judge_message(
        "q", "ref", ["ý một", "ý hai"], [], "theo khoản 9 Điều 25", [], [], [(Ref(25, "9"), None)]
    )
    assert '<y_bat_buoc so_luong="2">\n1. ý một\n2. ý hai\n</y_bat_buoc>' in msg
    assert "<y_khong_bat_buoc>\n(không có)" in msg
    assert "khoản 9 Điều 25: KHÔNG TỒN TẠI" in msg
    assert "(không trích dẫn khoản nào)" in msg
    assert "<khoan_dua_cho_he_thong>\n(không có khoản nào)" in msg


def _pt(index: int, status: str) -> jg.PointOutput:
    return jg.PointOutput(index=index, status=status, note="-")


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        (["covered", "missing"], "missing"),
        (["missing", "covered"], "missing"),
        (["covered", "wrong"], "wrong"),
        (["missing", "wrong"], "wrong"),
        (["covered", "covered"], "covered"),
    ],
)
def test_duplicate_point_keeps_the_lowest_verdict(given, kept) -> None:
    points, fixes = jg.reconcile_points([_pt(1, s) for s in given], 1)
    assert [p.status for p in points] == [kept] and len(fixes) == 1


def test_unknown_point_is_dropped_and_logged(caplog) -> None:
    points, fixes = jg.reconcile_points([_pt(1, "covered"), _pt(2, "missing")], 1)
    assert [(p.index, p.status) for p in points] == [(1, "covered")]
    assert fixes == ["dropped point 2 (only 1 required points)"]
    assert "unknown point 2" in caplog.text
    points, _ = jg.reconcile_points([_pt(0, "wrong"), _pt(1, "covered")], 1)
    assert [p.index for p in points] == [1]


def test_missing_point_is_still_an_error() -> None:
    with pytest.raises(LLMSchemaError, match=r"missing \[2\]"):
        jg.reconcile_points([_pt(1, "covered"), _pt(3, "covered")], 2)


def test_exact_points_are_unchanged_and_ordered() -> None:
    points, fixes = jg.reconcile_points([_pt(2, "missing"), _pt(1, "covered")], 2)
    assert [(p.index, p.status) for p in points] == [(1, "covered"), (2, "missing")]
    assert fixes == []


def test_grade_uses_the_reconciled_points() -> None:
    v = jg.Judge(Scripted([json.dumps(_out(["covered", "missing"]))])).grade("msg", 1)
    assert v.correctness == "correct" and v.required_total == 1
    assert v.point_fixes == ("dropped point 2 (only 1 required points)",)
    assert v.as_dict()["point_fixes"] == v.point_fixes


def test_judge_v3_is_v2_plus_one_rule_only() -> None:
    assert jg.JUDGE_VERSION == 3
    assert jg.JUDGE_SYSTEM_PROMPT.startswith(jg.JUDGE_SYSTEM_PROMPT_V2)
    added = jg.JUDGE_SYSTEM_PROMPT[len(jg.JUDGE_SYSTEM_PROMPT_V2) :]
    assert added == jg.JUDGE_RULE_V3 and "câu hỏi đã nêu" in added
