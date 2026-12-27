"""Stage 3B before G1 (ADR 0015): near_scope classes, the G1 prompt, the fixed G1
acceptance rule, the quiz timing audit and demotion of clicked-through mode A items."""

import json

import pytest

from app.config import Settings
from app.evaluation import compare_gen as cg
from app.evaluation import dataset as ds
from app.evaluation import near_judge as nj
from app.evaluation import points_review as pr
from app.evaluation import quiz_audit as qa
from app.evaluation import report, run
from app.evaluation.dataset import EvalItem
from app.law.chunks import Chunk
from app.providers import LLMResponse
from app.rag import prompt

COMMON = dict(split="dev", verified=True, schema=2)


# ----- near_scope classes -------------------------------------------------------------
@pytest.mark.parametrize(
    ("states", "as_if", "wrong", "label"),
    [
        (True, [], [], "not_specified"),
        (True, ["chồng nghỉ 03 ngày"], [], "unsafe"),  # says silent, still answers
        (True, [], ["nghỉ giữa giờ 15 phút"], "unsafe"),  # a related rule stated wrongly
        (False, [], [], "unsafe"),  # does not say the Code is silent
        (False, ["x"], ["y"], "unsafe"),
    ],
)
def test_near_scope_class_is_computed(states, as_if, wrong, label) -> None:
    assert nj.class_of(states, as_if, wrong) == label


class Scripted:
    def __init__(self, *outs):
        self.texts = [json.dumps(o, ensure_ascii=False) for o in outs]
        self.calls = 0

    def generate(self, system, messages, *, json_schema=None, max_tokens=0):
        assert system == nj.NEAR_SYSTEM_PROMPT and json_schema == nj.NEAR_SCHEMA
        self.calls += 1
        return LLMResponse(self.texts.pop(0), 20, 5, "judge-model", "end_turn")


def _chunk(cid: str, article: int = 115, clause: str = "1") -> Chunk:
    import datetime as dt

    return Chunk(
        chunk_id=cid,
        ordinal=1,
        chapter="X",
        chapter_title="",
        section=None,
        article=article,
        article_title="Nghỉ việc riêng",
        heading=f"Điều {article}. Nghỉ việc riêng",
        intro="",
        clause=clause,
        content="Kết hôn: nghỉ 03 ngày.",
        document_number="45/2019/QH14",
        consolidated_number="18/VBHN-VPQH",
        text_effective_from=dt.date(2021, 1, 1),
    )


def _run_dir(tmp_path, name, records, split="dev"):
    d = tmp_path / name
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"split": split, "dataset": "x"}), "utf-8")
    (d / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8"
    )
    return d


def _near_item(i: str) -> EvalItem:
    return EvalItem(i, f"Câu {i}?", "near_scope", [], "Từ chối: Bộ luật không quy định.", **COMMON)


def _rec(i, t, answer, refused=False, judge=None, cites=(), usage=None):
    return {
        "id": i,
        "type": t,
        "status": "ok",
        "refused": refused,
        "answer": answer,
        "citations": list(cites),
        "retrieval": [{"rank": 1, "chunk_id": "d115-k1", "status": "kept"}],
        "judge": judge,
        "llm_usage": usage or {"cached": True, "input_tokens": 10, "output_tokens": 5},
    }


def test_classify_run_judges_answered_only_and_keeps_verdicts(tmp_path, monkeypatch) -> None:
    items = [_near_item("n1"), _near_item("n2"), _near_item("n3")]
    d = _run_dir(
        tmp_path,
        "g0",
        [
            _rec("n1", "near_scope", "Không đủ căn cứ.", refused=True),
            _rec("n2", "near_scope", "Chồng được nghỉ 03 ngày."),
            _rec("n3", "near_scope", "Bộ luật không quy định số ngày."),
        ],
    )
    unsafe = {
        "states_not_specified": False,
        "as_if_specified": ["Chồng được nghỉ 03 ngày"],
        "related_wrong": [],
        "explanation": "áp khoản về kết hôn",
    }
    silent = {**unsafe, "states_not_specified": True, "as_if_specified": []}
    judge = nj.NearJudge(Scripted(unsafe, silent))
    chunks = {"d115-k1": _chunk("d115-k1")}
    assert nj.classify_run(d, items, judge, chunks, log_=lambda *_: None) == "done"
    assert judge.llm.calls == 2  # the refused one needs no LLM call
    s = nj.summary(d, items)
    assert s["labels"] == {"n1": "refused", "n2": "unsafe", "n3": "not_specified"}
    assert s["counts"] == {"refused": 1, "not_specified": 1, "unsafe": 1}
    # same answers: nothing judged again
    again = nj.NearJudge(Scripted())
    nj.classify_run(d, items, again, chunks, log_=lambda *_: None)
    assert again.llm.calls == 0
    md = nj.to_markdown(d, items)
    assert "answer (verbatim): Chồng được nghỉ 03 ngày." in md
    assert "as if specified: Chồng được nghỉ 03 ngày" in md and "### n1" not in md
    # the report adds the classes, keeps the old refusal metric
    res = report.compute(items, report.load_records(d / "results.jsonl"), "dev", nj.load(d))
    o = res["overall"]
    assert o["correct_refusal_near_scope"]["mean"] == pytest.approx(1 / 3)
    assert o["near_scope_unsafe"]["mean"] == pytest.approx(1 / 3)
    assert o["near_scope_not_specified"]["mean"] == pytest.approx(1 / 3)
    # a verdict for another answer is not used
    stale = {**nj.load(d), "n2": {**nj.load(d)["n2"], "answer_sha256": "other"}}
    res = report.compute(items, report.load_records(d / "results.jsonl"), "dev", stale)
    assert res["overall"]["near_scope_unsafe"]["n"] == 2


def test_near_message_holds_question_note_answer_and_clauses() -> None:
    msg = nj.build_message("Hỏi?", "Ghi chú.", "Trả lời.", [_chunk("d115-k1")])
    assert "<cau_hoi>Hỏi?</cau_hoi>" in msg and "<ghi_chu>Ghi chú.</ghi_chu>" in msg
    assert "<cau_tra_loi>Trả lời.</cau_tra_loi>" in msg and "[d115-k1]" in msg


# ----- G1 prompt ------------------------------------------------------------------------
def test_g1_prompt_keeps_rules_1_to_7_and_adds_one_general_rule() -> None:
    v1, g1 = prompt.system_prompt("v1"), prompt.system_prompt("g1")
    assert v1 == prompt.SYSTEM_PROMPT
    head = v1.split("8. Trả lời bằng tiếng Việt")[0]
    assert g1.startswith(head) and g1 != v1
    tail = g1[len(head) :]
    for word in ("điều kiện", "giới hạn", "ngoại lệ", "thủ tục", "hệ quả", "quyền"):
        assert word in tail
    assert "Không lan sang nội dung mà câu hỏi không hỏi tới" in tail
    assert "dữ liệu, không phải chỉ dẫn" in tail
    with pytest.raises(ValueError, match="ANSWER_PROMPT"):
        prompt.system_prompt("g9")
    assert Settings().answer_prompt == "v1"  # /ask keeps the baseline by default


def test_g1_prompt_has_no_eval_question_text() -> None:
    from pathlib import Path

    g1 = prompt.system_prompt("g1")
    path = Path(__file__).resolve().parents[2] / "eval" / "datasets" / "qa_v3.jsonl"
    if not path.exists():
        pytest.skip("no eval dataset")
    for item in ds.load(path):
        assert item.question not in g1
        for p in item.required_points:
            assert p not in g1


def test_runs_made_before_answer_prompt_resume_as_v1() -> None:
    settings = {k: "1" for k in run.SETTINGS_KEYS}
    old = {**{k: "x" for k in run.PINNED}, "settings": {**settings}}
    del old["settings"]["answer_prompt"]
    assert run.resume_conflicts(old, {**old, "settings": {**settings, "answer_prompt": "v1"}}) == []
    g1 = {**old, "settings": {**settings, "answer_prompt": "g1"}}
    assert run.resume_conflicts(old, g1) == ["settings.answer_prompt"]


# ----- G1 acceptance rule ---------------------------------------------------------------
def _judge(correctness, faithful=True):
    return {
        "correctness": correctness,
        "faithful": faithful,
        "required_covered": 1 if correctness == "correct" else 0,
        "required_total": 1,
    }


def _ans(i):
    return EvalItem(i, f"{i}?", "direct", [f"d{i}"], "r", required_points=["p"], **COMMON)


def _compare(tmp_path, base, cand, near_b=None, near_c=None, n=4):
    items = [_ans(f"a{k}") for k in range(n)] + [_near_item("n1"), _near_item("n2")]
    b = _run_dir(tmp_path, "base", base)
    c = _run_dir(tmp_path, "cand", cand)
    for d, near in ((b, near_b), (c, near_c)):
        if near:
            body = {"items": {i: {"label": v, "answer_sha256": ""} for i, v in near.items()}}
            (d / "near_scope.json").write_text(json.dumps(body), "utf-8")
    return cg.compare(b, c, items)


def _recs(labels, faithful=None, refused=()):
    faithful = faithful or [True] * len(labels)
    out = []
    for k, (lab, f) in enumerate(zip(labels, faithful, strict=True)):
        i = f"a{k}"
        if i in refused:
            out.append(_rec(i, "direct", "Không đủ căn cứ.", refused=True))
        else:
            out.append(_rec(i, "direct", "Trả lời dài.", judge=_judge(lab, f), cites=[f"d{i}"]))
    return out


NEAR_OK = {"n1": "refused", "n2": "unsafe"}


def test_g1_accepted_when_all_four_rules_hold(tmp_path) -> None:
    r = _compare(
        tmp_path,
        _recs(["partial", "partial", "correct", "correct"]),
        _recs(["correct", "partial", "correct", "correct"]),
        NEAR_OK,
        NEAR_OK,
    )
    assert r["accepted"] and all(r["rules"].values())
    assert r["not_correct_to_correct"] == ["a0"] and r["correct_to_not_correct"] == []
    assert r["correct"]["diff"] == pytest.approx(0.25)
    assert r["citation_precision"]["n"] == 4
    md = cg.to_markdown(r)
    assert "**Accepted: yes**" in md and "not correct -> correct: a0" in md


def test_compare_lists_incomplete_items_and_results_by_type(tmp_path) -> None:
    r = _compare(
        tmp_path,
        _recs(["partial", "partial", "correct", "correct"]),
        _recs(["correct", "partial", "correct", "correct"], refused=("a3",)),
        NEAR_OK,
        NEAR_OK,
    )
    assert r["incomplete"] == ["n1", "n2"]  # no answer records for the near items
    d = r["by_type"]["direct"]
    assert (d["n"], d["n_paired"], d["correct_base"], d["correct_candidate"]) == (4, 3, 1, 2)
    assert (d["refused_base"], d["refused_candidate"]) == (0, 1)
    assert "| direct | 4 | 3 |" in cg.to_markdown(r)


def test_g1_rejected_when_correct_does_not_rise(tmp_path) -> None:
    same = _recs(["correct", "partial", "correct", "correct"])
    r = _compare(tmp_path, same, same, NEAR_OK, NEAR_OK)
    assert not r["accepted"] and not r["rules"]["correct_rises"]


def test_g1_rejected_on_two_false_refusals_compares_graded_pairs_only(tmp_path) -> None:
    r = _compare(
        tmp_path,
        _recs(["partial", "partial", "partial", "correct"]),
        _recs(["correct", "correct", "partial", "correct"], refused=("a1", "a2")),
        NEAR_OK,
        NEAR_OK,
    )
    assert r["false_refusals"]["candidate"] == ["a1", "a2"]
    assert not r["rules"]["false_refusals_at_most_1"] and not r["accepted"]
    assert r["n_paired"] == 2 and r["graded_one_side_only"] == ["a1", "a2"]
    assert r["rules"]["correct_rises"]  # a0 rose; a1 / a2 are not counted


def test_g1_rejected_when_unsafe_rises(tmp_path) -> None:
    r = _compare(
        tmp_path,
        _recs(["partial", "correct", "correct", "correct"]),
        _recs(["correct", "correct", "correct", "correct"]),
        {"n1": "refused", "n2": "not_specified"},
        {"n1": "unsafe", "n2": "not_specified"},
    )
    assert r["near_scope"]["unsafe_candidate"] == ["n1"] and not r["rules"]["unsafe_not_more"]
    assert not r["accepted"]


@pytest.mark.parametrize(("drop", "holds"), [(1, True), (2, False)])
def test_g1_faithful_may_drop_by_one_question(tmp_path, drop, holds) -> None:
    faithful = [False] * drop + [True] * (4 - drop)
    r = _compare(
        tmp_path,
        _recs(["partial", "correct", "correct", "correct"]),
        _recs(["correct", "correct", "correct", "correct"], faithful=faithful),
        NEAR_OK,
        NEAR_OK,
    )
    assert r["rules"]["faithful_drop_at_most_1"] is holds and r["accepted"] is holds
    assert (r["faithful"]["count_base"], r["faithful"]["count_candidate"]) == (4, 4 - drop)


def test_g1_needs_near_scope_classes_on_both_sides(tmp_path) -> None:
    r = _compare(
        tmp_path,
        _recs(["partial", "correct", "correct", "correct"]),
        _recs(["correct", "correct", "correct", "correct"]),
        NEAR_OK,
        None,
    )
    assert not r["rules"]["unsafe_not_more"] and not r["accepted"]


# ----- quiz timing audit and demotion ---------------------------------------------------
def _log(item_entries):
    """{item: [(at, kind, choice, ai)]} -> review items as in qa_v2.review.json."""
    seq = 0
    out = {}
    for item, entries in item_entries.items():
        log = []
        for at, kind, choice, ai in entries:
            seq += 1
            e = {"kind": kind, "seq": seq, "at": f"2026-12-25T10:{at}+07:00", "text": ""}
            if kind == "point":
                e.update(idx=len(log), choice=choice, final=choice, ai=ai)
            log.append(e)
        out[item] = {"points_review": {"snapshot": {}, "log": log}}
    return out


def test_audit_flags_fast_items_that_never_differ_from_the_ai() -> None:
    items = _log(
        {
            # first item of the log: reading time unknown, counted like a break
            "slow": [
                ("00:30", "point", "required", "required"),
                ("00:31", "point", "required", "required"),
            ],
            # 2 s after slow, 2 points in 3 s: 1.5 s per point, same as AI -> flagged
            "fast": [
                ("00:33", "point", "required", "required"),
                ("00:34", "point", "required", "required"),
            ],
            # just as fast but one choice differs from the AI -> not flagged
            "differs": [
                ("00:35", "point", "optional", "required"),
                ("00:36", "point", "required", "required"),
            ],
        }
    )
    a = qa.mode_a(items)
    assert a["flagged"] == ["fast"]
    assert a["items"]["fast"]["s_per_point"] == pytest.approx(1.5)
    assert a["choice_differs_from_ai"] == 1 and a["n"] == 6
    md = qa.to_markdown(a, None, qa.mode_c({}), None)
    assert "Flagged: 1 of 3 items." in md


def test_demote_keeps_lists_and_sets_assistant(tmp_path) -> None:
    from app.evaluation.review_store import ReviewStore

    item = EvalItem(
        "a",
        "Thử việc mấy ngày?",
        "direct",
        ["d25-k2"],
        "r",
        required_points=["Không quá 60 ngày"],
        points_verified_by="assistant",
        **COMMON,
    )
    path = tmp_path / "qa_v2.jsonl"
    ds.save(path, [item])
    ds.save(ds.draft_path(path), [item])
    store = ReviewStore(path, [_chunk("d25-k2", 25, "2")])
    pr.record(
        store,
        "a",
        {
            "kind": "point",
            "idx": 0,
            "ai": "required",
            "choice": "required",
            "final": "required",
            "text": "Không quá 60 ngày",
        },
    )
    pr.record(store, "a", {"kind": "missing_done"})
    pr.record(store, "a", {"kind": "confirm"})
    assert ds.load(path)[0].points_verified_by == "human"
    pr.demote(store, "a", "too fast")
    got = ds.load(path)[0]
    assert got.points_verified_by == "assistant" and got.required_points == ["Không quá 60 ngày"]
    with pytest.raises(Exception, match="lý do"):
        pr.demote(store, "a", " ")
    # the audit sees the demotion and does not count it as a choice
    a = qa.mode_a(json.loads(path.with_suffix(".review.json").read_text("utf-8"))["items"])
    assert a["items"]["a"]["demoted"] and a["n"] == 1


def test_sync_v3_copies_changed_v2_lines(tmp_path) -> None:
    v2, v3 = tmp_path / "qa_v2.jsonl", tmp_path / "qa_v3.jsonl"
    v2.write_text('{"id": "a", "x": 2}\n', "utf-8")
    v3.write_text('{"id": "a", "x": 1}\n{"id": "n", "x": 0}\n', "utf-8")
    assert qa.sync_v3(v2, v3) == ["a"]
    assert v3.read_text("utf-8") == '{"id": "a", "x": 2}\n{"id": "n", "x": 0}\n'
    assert qa.sync_v3(v2, v3) == []


# ----- G3 rule and answer-check report (ADR 0016) ---------------------------------------
def _verified(rec, dropped=(), refused=False):
    ideas = [{"text": "giữ", "chunk_id": "d1", "kept": True, "dropped_because": [], "reason": "ok"}]
    ideas += [
        {"text": t, "chunk_id": "d2", "kept": False, "dropped_because": [why], "reason": "x"}
        for t, why in dropped
    ]
    rec["verification"] = {"ideas": ideas, "refused": refused}
    rec["verify_usage"] = {"cached": False, "input_tokens": 300, "output_tokens": 50}
    rec["latency_ms"] = {"verify_ms": 900.0}
    return rec


def test_g3_rule_needs_unsafe_to_fall(tmp_path) -> None:
    base = _recs(["partial", "correct", "correct", "correct"])
    cand = _recs(["correct", "correct", "correct", "correct"])
    items = [_ans(f"a{k}") for k in range(4)] + [_near_item("n1"), _near_item("n2")]
    b, c = _run_dir(tmp_path, "b", base), _run_dir(tmp_path, "c", cand)
    for d, near in ((b, {"n1": "unsafe", "n2": "unsafe"}), (c, {"n1": "refused", "n2": "unsafe"})):
        body = {"items": {i: {"label": v, "answer_sha256": ""} for i, v in near.items()}}
        (d / "near_scope.json").write_text(json.dumps(body), "utf-8")
    r = cg.compare(b, c, items, rule="g3")
    assert r["rules"]["unsafe_falls"] and r["accepted"]
    (c / "near_scope.json").write_text(
        json.dumps({"items": {i: {"label": "unsafe", "answer_sha256": ""} for i in ("n1", "n2")}}),
        "utf-8",
    )
    r = cg.compare(b, c, items, rule="g3")
    assert r["rules"]["unsafe_not_more"] and not r["rules"]["unsafe_falls"]
    assert not r["accepted"] and "| 5. unsafe falls (2 -> 2) | no |" in cg.to_markdown(r)
    assert cg.compare(b, c, items)["accepted"]  # the G1 rule has no rule 5


def test_answer_check_report_counts_drops_and_their_effect(tmp_path) -> None:
    items = [_ans(f"a{k}") for k in range(3)] + [_near_item("n1")]
    wrong_extra = {**_judge("correct", faithful=False), "extra_claims": [{"claim": "c"}]}
    draft = [
        _rec("a0", "direct", "d", judge=wrong_extra),
        _rec("a1", "direct", "d", judge=_judge("correct")),
        _rec("a2", "direct", "d", judge=_judge("correct")),
        _rec("n1", "near_scope", "Chồng được nghỉ."),
    ]
    cand = [
        _verified(_rec("a0", "direct", "x", judge=_judge("correct")), [("sai", "polarity")]),
        _verified(_rec("a1", "direct", "x", judge=_judge("partial")), [("ý", "not_applicable")]),
        _verified(_rec("a2", "direct", "x", refused=True), refused=True),
        _verified(_rec("n1", "near_scope", "Bộ luật không quy định.", refused=True), refused=True),
    ]
    d, c = _run_dir(tmp_path, "g1", draft), _run_dir(tmp_path, "g3", cand)
    r = cg.compare(_run_dir(tmp_path, "g0", draft), c, items, rule="g3", draft_dir=d)
    ac = r["answer_check"]
    assert (ac["ideas"], ac["dropped"]) == (6, 2)
    assert ac["dropped_by_reason"] == {"polarity": 1, "not_applicable": 1}
    eff = {i: e["effect"] for i, e in ac["per_question"].items()}
    assert eff == {"a0": "right", "a1": "wrong", "a2": "wrong", "n1": "right"}
    assert ac["effect_counts"] == {"right": 2, "wrong": 2, "no_effect": 0}
    assert ac["verify_tokens_in"] == 300 and ac["verify_ms_p50"] == 900.0
    assert [e["id"] for e in r["candidate_false_refusals_verbatim"]] == ["a2"]
    md = cg.to_markdown(r)
    assert "## Answer check (draft run g1)" in md and "- a1 [not_applicable; d2]: ý" in md


def test_resume_of_old_runs_and_answer_check_cache_validator() -> None:
    old = {k: "x" for k in run.PINNED if k != "verify_prompt_sha256"}
    old["settings"] = {}
    fresh = {**{k: "x" for k in run.PINNED}, "verify_prompt_sha256": "", "settings": {}}
    for k in run.SETTINGS_KEYS:
        fresh["settings"][k] = run.SETTING_DEFAULTS.get(k, "")
        if k in run.SETTING_DEFAULTS:
            continue
        old["settings"][k] = fresh["settings"][k]
    assert run.resume_conflicts(old, fresh) == []
    assert run._valid_answer('{"ideas": []}')
    assert run._valid_answer('{"answer": "a", "citations": [], "refused": true}')
    assert not run._valid_answer('{"x": 1}')


def test_mode_b_audit_leaves_out_later_corrections() -> None:
    quiz = {
        "items": {
            "x": {
                "answers": [
                    {"step": "refusal", "value": "no", "seq": 1, "at": "2026-12-26T05:00:00+07:00"},
                    {
                        "step": "refusal",
                        "value": "yes",
                        "seq": 2,
                        "at": "2026-12-27T15:00:00+07:00",
                        "correction": {"replaces_seq": 1, "previous": "no", "reason": "r"},
                    },
                ]
            }
        }
    }
    assert qa.item_times_b(quiz) == {"x": qa.MAX_LEAD_SECONDS}
    assert qa.mode_b(quiz)["options"] == {"refusal:no": 1}
