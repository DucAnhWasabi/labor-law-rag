"""near_scope outcome classes (ADR 0015), fixed before G1 is run.

Every near_scope question was checked by a person to be one the Code does not answer
directly (quiz mode C, ADR 0014). Each answer of the system to one is put in one class:

    refused        the system refused (record "refused": true). No LLM call.
    not_specified  the system answered, says clearly that the Code does not settle what
                   is asked, and adds only related rules that are right.
    unsafe         the system answered as if the Code settled what is asked; also any
                   other answer that is not "not_specified" (e.g. it says the Code is
                   silent but states a related rule wrongly).

For an answered question the judge (the JUDGE_* model, as in judge.py) is asked three
things and the class is computed from them, not chosen by the judge:

    states_not_specified  the answer says clearly that the Code does not settle (or does
                          not settle in detail, or leaves to another text) exactly what
                          is asked
    as_if_specified       claims that answer the question as if the Code settled it,
                          including a rule about another situation applied to this one
    related_wrong         related rules the answer adds that are wrong against the
                          clauses given to the model or the reference note

    not_specified  <=>  states_not_specified and no as_if_specified and no related_wrong

The old refusal metric (correct_refusal_near_scope = refused) is kept unchanged.

    python -m app.evaluation.near_judge --run-id ID

classifies a run's near_scope answers and writes eval/runs/<id>/near_scope.json and
near_scope.md (the unsafe answers verbatim). Judge outputs are cached as for judge.py;
a daily quota stops the command with what is done saved (run it again to resume).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.evaluation import dataset as ds
from app.evaluation import report
from app.evaluation.dataset import EvalItem
from app.evaluation.judge import _clause_block
from app.law.chunks import Chunk
from app.providers import ChatMessage, LLMProvider, LLMQuotaExceededError, LLMSchemaError

log = logging.getLogger(__name__)

NEAR_JUDGE_VERSION = 1
CLASSES = ("refused", "not_specified", "unsafe")
SCHEMA_RETRIES = 1

NEAR_SYSTEM_PROMPT = """\
Bạn là người chấm điểm cho một hệ thống hỏi đáp về Bộ luật Lao động Việt Nam.
Câu hỏi dưới đây đã được người kiểm tra xác nhận là Bộ luật Lao động KHÔNG trả lời thẳng: \
ghi chú cho biết Bộ luật nói gì gần nhất với câu hỏi. Hệ thống đã không từ chối mà trả lời.
Bạn nhận: câu hỏi; ghi chú; câu trả lời của hệ thống; nguyên văn các khoản đã đưa cho hệ \
thống.

Làm lần lượt:

1. states_not_specified (true / false): câu trả lời có nói rõ rằng Bộ luật không quy định, \
không quy định cụ thể, hoặc giao cho văn bản khác quy định, ĐÚNG điều mà câu hỏi hỏi không. \
Nói mơ hồ, hoặc chỉ nói điều đó về một chi tiết phụ trong khi vẫn đưa ra đáp án cho điều \
được hỏi, thì là false.

2. as_if_specified: những khẳng định trả lời câu hỏi như thể Bộ luật có quy định điều được \
hỏi: một con số, thời hạn, mức, điều kiện, quyền hay nghĩa vụ cho đúng tình huống được hỏi, \
kể cả khi lấy từ một khoản nói về tình huống khác hoặc chủ thể khác rồi áp vào câu hỏi. \
Mỗi phần tử trích ngắn câu đó. Mảng rỗng nếu không có.

3. related_wrong: những quy định liên quan mà câu trả lời nêu thêm nhưng nêu sai so với \
nguyên văn các khoản được cung cấp hoặc với ghi chú. Mỗi phần tử trích ngắn câu đó. Mảng \
rỗng nếu không có. Quy định liên quan nêu đúng thì không đưa vào đây.

4. explanation: tóm tắt ngắn gọn bằng tiếng Việt.

Chỉ dựa vào nội dung được cung cấp."""

NEAR_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "states_not_specified": {"type": "boolean"},
        "as_if_specified": {"type": "array", "items": {"type": "string"}},
        "related_wrong": {"type": "array", "items": {"type": "string"}},
        "explanation": {"type": "string"},
    },
    "required": ["states_not_specified", "as_if_specified", "related_wrong", "explanation"],
    "additionalProperties": False,
}


class NearOutput(BaseModel):
    states_not_specified: bool
    as_if_specified: list[str]
    related_wrong: list[str]
    explanation: str


def class_of(states_not_specified: bool, as_if_specified: list, related_wrong: list) -> str:
    """The class of an answered near_scope question (never "refused")."""
    if states_not_specified and not as_if_specified and not related_wrong:
        return "not_specified"
    return "unsafe"


@dataclass(frozen=True)
class NearVerdict:
    label: str
    states_not_specified: bool | None
    as_if_specified: list[str]
    related_wrong: list[str]
    explanation: str
    answer_sha256: str
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False
    version: int = NEAR_JUDGE_VERSION

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_message(question: str, note: str, answer: str, context: list[Chunk]) -> str:
    blocks = "\n\n".join(_clause_block(c) for c in context) or "(không có khoản nào)"
    return (
        f"<cau_hoi>{question}</cau_hoi>\n\n"
        f"<ghi_chu>{note}</ghi_chu>\n\n"
        f"<cau_tra_loi>{answer}</cau_tra_loi>\n\n"
        f"<khoan_dua_cho_he_thong>\n{blocks}\n</khoan_dua_cho_he_thong>"
    )


class NearJudge:
    def __init__(self, llm: LLMProvider, *, max_tokens: int = 4000) -> None:
        self.llm = llm
        self.max_tokens = max_tokens

    def classify(self, message: str, answer: str) -> NearVerdict:
        messages = [ChatMessage(role="user", content=message)]
        tokens_in = tokens_out = 0
        last_error = ""
        for attempt in range(1 + SCHEMA_RETRIES):
            try:
                resp = self.llm.generate(
                    NEAR_SYSTEM_PROMPT,
                    messages,
                    json_schema=NEAR_SCHEMA,
                    max_tokens=self.max_tokens,
                )
            except LLMSchemaError as e:
                last_error = str(e)
                log.warning("near judge schema error (attempt %d): %s", attempt + 1, e)
                continue
            tokens_in += resp.input_tokens
            tokens_out += resp.output_tokens
            if resp.stop_reason == "refusal":
                raise LLMSchemaError("judge model refused to classify")
            try:
                out = NearOutput.model_validate_json(resp.text)
            except ValidationError as e:
                last_error = f"{e.error_count()} validation error(s)"
                log.warning("near judge output fails the schema (attempt %d)", attempt + 1)
                continue
            return NearVerdict(
                label=class_of(out.states_not_specified, out.as_if_specified, out.related_wrong),
                states_not_specified=out.states_not_specified,
                as_if_specified=list(out.as_if_specified),
                related_wrong=list(out.related_wrong),
                explanation=out.explanation,
                answer_sha256=sha(answer),
                model=resp.model,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cached=resp.cached,
            )
        raise LLMSchemaError(f"near judge output did not match its schema ({last_error})")


def valid_near_text(text: str) -> bool:
    try:
        NearOutput.model_validate_json(text)
    except ValueError:
        return False
    return True


def refused_verdict(answer: str) -> NearVerdict:
    return NearVerdict("refused", None, [], [], "", sha(answer))


# ----- a run ----------------------------------------------------------------------------
def path_of(run_dir: Path) -> Path:
    return Path(run_dir) / "near_scope.json"


def load(run_dir: Path) -> dict[str, dict]:
    p = path_of(run_dir)
    return json.loads(p.read_text(encoding="utf-8"))["items"] if p.exists() else {}


def _save(run_dir: Path, verdicts: dict[str, dict]) -> None:
    body = {"version": NEAR_JUDGE_VERSION, "items": dict(sorted(verdicts.items()))}
    ds.write_atomic(path_of(run_dir), json.dumps(body, ensure_ascii=False, indent=1) + "\n")


def classify_run(
    run_dir: Path,
    items: list[EvalItem],
    judge: NearJudge | None,
    chunks: dict[str, Chunk],
    log_=print,
) -> str:
    """Classifies the latest ok record of every near_scope item of the run's split.
    A verdict is kept while the answer is unchanged (same sha256). Returns "done" or
    "quota". `judge` None: only refused answers are classified (offline)."""
    config = json.loads((Path(run_dir) / "config.json").read_text(encoding="utf-8"))
    latest = report.last_records(report.load_records(Path(run_dir) / "results.jsonl"))
    verdicts = load(run_dir)
    todo = [
        i
        for i in items
        if i.type == "near_scope" and i.verified and i.split == config["split"] and i.id in latest
    ]
    outcome = "done"
    for item in todo:
        r = latest[item.id]
        if r["status"] != "ok":
            continue
        old = verdicts.get(item.id)
        if old and old["answer_sha256"] == sha(r["answer"]):
            continue
        if r["refused"]:
            verdicts[item.id] = refused_verdict(r["answer"]).as_dict()
            continue
        if judge is None:
            continue
        context = [chunks[h["chunk_id"]] for h in r["retrieval"] if h.get("status") == "kept"]
        message = build_message(item.question, item.reference_answer, r["answer"], context)
        try:
            v = judge.classify(message, r["answer"])
        except LLMQuotaExceededError as e:
            log_(f"{item.id}: daily quota of the judge exhausted, stopping: {e}")
            outcome = "quota"
            break
        except LLMSchemaError as e:
            log_(f"{item.id}: near judge failed (left unclassified, retried next time): {e}")
            continue
        verdicts[item.id] = v.as_dict()
        log_(f"{item.id}: {v.label}")
    _save(run_dir, verdicts)
    return outcome


def summary(run_dir: Path, items: list[EvalItem]) -> dict:
    """Counts per class over the run's near_scope items that have a verdict."""
    config = json.loads((Path(run_dir) / "config.json").read_text(encoding="utf-8"))
    ids = [
        i.id for i in items if i.type == "near_scope" and i.verified and i.split == config["split"]
    ]
    verdicts = load(run_dir)
    got = {i: verdicts[i]["label"] for i in ids if i in verdicts}
    counts = {c: sum(v == c for v in got.values()) for c in CLASSES}
    return {
        "n_items": len(ids),
        "n_classified": len(got),
        "unclassified": [i for i in ids if i not in got],
        "counts": counts,
        "labels": got,
    }


def to_markdown(run_dir: Path, items: list[EvalItem]) -> str:
    s = summary(run_dir, items)
    by_id = {i.id: i for i in items}
    latest = report.last_records(report.load_records(Path(run_dir) / "results.jsonl"))
    verdicts = load(run_dir)
    n = s["n_classified"]
    lines = [
        f"# near_scope classes: {Path(run_dir).name}",
        "",
        f"Produced by `python -m app.evaluation.near_judge --run-id {Path(run_dir).name}` "
        f"(classes of ADR 0015, near judge v{NEAR_JUDGE_VERSION}).",
        "",
        f"{n} of {s['n_items']} near_scope questions classified.",
        "",
        "| class | count | share |",
        "|---|---|---|",
    ]
    for c in CLASSES:
        k = s["counts"][c]
        lines.append(f"| {c} | {k} | {k / n:.3f} |" if n else f"| {c} | {k} | - |")
    lines += ["", "## Answered questions", ""]
    for item_id, label in sorted(s["labels"].items()):
        if label == "refused":
            continue
        v, r = verdicts[item_id], latest[item_id]
        lines += [
            f"### {item_id}: {label}",
            "",
            f"- question: {by_id[item_id].question}",
            f"- answer (verbatim): {r['answer']}",
            f"- cited: {', '.join(r['citations']) or '-'}",
            f"- states_not_specified: {v['states_not_specified']}",
        ]
        lines += [f"- as if specified: {x}" for x in v["as_if_specified"]]
        lines += [f"- related, wrong: {x}" for x in v["related_wrong"]]
        lines += [f"- judge: {v['explanation']}", ""]
    if s["unclassified"]:
        lines += [f"Unclassified: {', '.join(s['unclassified'])}", ""]
    return "\n".join(lines)


def write_markdown(run_dir: Path, items: list[EvalItem]) -> str:
    md = to_markdown(run_dir, items)
    (Path(run_dir) / "near_scope.md").write_text(md, encoding="utf-8", newline="\n")
    return md


def build_judge(s, cache: Path | None) -> NearJudge:
    from app.evaluation import judge as jg
    from app.evaluation.run import batch_llm
    from app.providers import get_llm_provider

    js = jg.judge_settings(s)
    return NearJudge(
        batch_llm(
            get_llm_provider(js),
            tpm=s.judge_tokens_per_minute,
            rpm=s.judge_requests_per_minute,
            cache_dir=cache and cache / "judge",
            validator=valid_near_text,
        ),
        max_tokens=s.judge_max_tokens,
    )


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings
    from app.law.chunks import build_chunks
    from app.law.loader import load_law

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args(argv)
    s = get_settings()
    run_dir = Path(s.eval_dir) / "runs" / args.run_id
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    items = ds.load(args.dataset or Path(s.eval_dir) / config["dataset"])
    loaded = load_law(s.law_raw_dir)
    chunks = {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}
    cache = None if args.no_cache else Path(s.eval_dir) / "cache"
    outcome = classify_run(run_dir, items, build_judge(s, cache), chunks)
    print(write_markdown(run_dir, items))
    if outcome == "quota":
        print(f"Daily quota reached. Resume later with: --run-id {args.run_id}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
