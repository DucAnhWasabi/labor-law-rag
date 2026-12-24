"""Local web page (Streamlit) for blind human grading of the sampled answers of a run.

    python -m app.evaluation.grade_web --run-id ID [--port 8502]

Shows, for each sampled answer, what the LLM judge was given (question, reference
answer, the system's answer, the cited clauses and the clauses its text names) and
never the judge's verdict. Grades go to eval/runs/<id>/human/grades.json through
`app.evaluation.human.save_grade` (validated, atomic). Local only, like review_web.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

from app.evaluation.review_web import CSS, clause_html, local_only, run_streamlit

DEFAULT_PORT = 8502

CORRECTNESS_LABELS = {
    "correct": "Đúng: đủ ý chính của đáp án mẫu, không có ý sai",
    "partial": "Một phần: thiếu ý chính hoặc có ý phụ sai",
    "incorrect": "Sai: sai ý chính, nhầm chủ thể, hoặc không trả lời câu hỏi",
}
# Judge v2 (ADR 0011): graded per required point.
CORRECTNESS_LABELS_V2 = {
    "correct": "Đúng: nêu đủ mọi ý bắt buộc và không có ý sai",
    "partial": "Một phần: thiếu ít nhất một ý bắt buộc, không có ý sai",
    "incorrect": "Sai: có ý sai (sai số, sai điều kiện, nhầm chủ thể…)",
}
FAITHFUL_LABELS = {
    True: "Có: mọi điều câu trả lời nói ra đều có trong các khoản đã trích (thiếu ý không tính)",
    False: "Không: câu trả lời nói ra điều không có trong các khoản đã trích",
}
REFERENCES_TITLE = "3. Số Điều/Khoản viết trong câu trả lời"
REFERENCES_LABELS = {
    "yes": "Khớp: mọi số Điều/Khoản viết trong câu trả lời đều đúng nội dung",
    "no": "Không khớp: có số Điều/Khoản bị gán sai nội dung hoặc không tồn tại",
    "none": "Không nhắc: câu trả lời không viết số Điều/Khoản nào",
}


def _parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Chấm tay câu trả lời (không thấy điểm judge)")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    return ap.parse_args(argv)


def launch() -> int:
    args = _parse(sys.argv[1:])
    return run_streamlit(Path(__file__), args.port, ["--run-id", args.run_id])


def render() -> None:
    import streamlit as st

    from app.config import get_settings
    from app.evaluation import dataset as ds
    from app.evaluation import human, report
    from app.evaluation.refs import find_refs
    from app.evaluation.run import lookup_ref

    st.set_page_config(page_title="Chấm tay câu trả lời", layout="wide")
    local_only(st)
    st.markdown(CSS, unsafe_allow_html=True)

    args = _parse(sys.argv[1:])
    settings = get_settings()
    run_dir = settings.eval_dir / "runs" / args.run_id
    if not human.sample_path(run_dir).exists():
        st.error(f"Chưa có mẫu chấm tay cho lần chạy {args.run_id}.")
        st.stop()

    @st.cache_resource(show_spinner="Đang đọc Bộ luật…")
    def load_chunks(law_dir: str):
        from app.law.chunks import build_chunks
        from app.law.loader import load_law

        loaded = load_law(Path(law_dir))
        return {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}

    chunks = load_chunks(str(settings.law_raw_dir))
    sample = human.load_sample(run_dir)
    ids = sample["ids"]
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    items = {i.id: i for i in ds.load(settings.eval_dir / config["dataset"])}
    # Only the answer fields are read from the records; the judge verdict is never shown.
    records = report.last_records(report.load_records(run_dir / "results.jsonl"))
    grades = human.load_grades(run_dir)

    ss = st.session_state
    if "cur" not in ss:
        ss.cur = next((i for i in ids if i not in grades), ids[0])
        ss.flash = []

    done = sum(i in grades for i in ids)
    st.progress(done / len(ids), text=f"Đã chấm {done}/{len(ids)} câu")
    top = st.columns([3, 2])
    top[0].caption(
        "Bạn không thấy điểm của judge. Chấm theo đúng 3 tiêu chí judge dùng; "
        "sau khi chấm đủ, độ đồng thuận được tính bằng lệnh agreement."
    )

    def jump() -> None:
        ss.cur = ss[f"jump_{ss.cur}"]

    top[1].selectbox(
        "Nhảy đến câu",
        ids,
        index=ids.index(ss.cur),
        key=f"jump_{ss.cur}",
        on_change=jump,
        format_func=lambda i: f"{i} {'✓' if i in grades else ''}",
    )
    for kind, text in ss.flash:
        getattr(st, kind)(text)
    ss.flash = []

    item_id = ss.cur
    item, rec = items.get(item_id), records[item_id]
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.markdown(
            f'<span class="badge">{html.escape(item_id)}</span>'
            f'<span class="badge">{html.escape(rec["type"])}</span>'
            f'<span class="badge">câu {ids.index(item_id) + 1}/{len(ids)}</span>',
            unsafe_allow_html=True,
        )
        question = item.question if item else "(câu không còn trong tập dữ liệu)"
        st.markdown(f'<div class="qbox">{html.escape(question)}</div>', unsafe_allow_html=True)
        if item:
            st.markdown(
                f'<div class="answer"><b>Đáp án mẫu:</b> {html.escape(item.reference_answer)}'
                "</div>",
                unsafe_allow_html=True,
            )
            if item.schema == 2:
                for title, pts in (
                    ("Ý bắt buộc", item.required_points),
                    (
                        "Ý không bắt buộc (thiếu không sao, nêu sai thì là ý sai)",
                        item.optional_points,
                    ),
                ):
                    if pts:
                        body = "".join(f"<li>{html.escape(x)}</li>" for x in pts)
                        st.markdown(f"**{title}:**<ol>{body}</ol>", unsafe_allow_html=True)
        st.markdown("#### Câu trả lời của hệ thống")
        st.markdown(
            f'<div class="clause plain">{html.escape(rec["answer"]).replace(chr(10), "<br>")}'
            "</div>",
            unsafe_allow_html=True,
        )
    with right:
        cited = rec.get("citations", [])
        st.markdown(f"#### Khoản hệ thống trích dẫn ({len(cited)})")
        for cid in cited:
            c = chunks.get(cid)
            if c is None:
                st.error(f"{cid}: không tồn tại")
            else:
                st.markdown(clause_html(c, "gold", "ĐÃ TRÍCH"), unsafe_allow_html=True)
        refs = [r for r in find_refs(rec["answer"]) if r.chunk_id not in cited]
        if refs:
            with st.expander(f"Điều/Khoản lời văn nhắc tới, ngoài phần trích ({len(refs)})"):
                for r in refs:
                    c = lookup_ref(r, chunks)
                    if c is None:
                        st.error(f"{r}: KHÔNG TỒN TẠI trong Bộ luật")
                    else:
                        st.markdown(clause_html(c, "plain", str(r)), unsafe_allow_html=True)

    st.divider()
    old = grades.get(item_id, {})
    g = st.columns(3)

    def radio(col, title, labels, key):
        opts = list(labels)
        return col.radio(
            title,
            opts,
            index=opts.index(old[key]) if key in old else None,
            format_func=labels.get,
            key=f"{key}_{item_id}",
        )

    v2 = bool(item) and item.schema == 2
    radio(
        g[0],
        "1. Đúng so với các ý bắt buộc?" if v2 else "1. Đúng so với đáp án mẫu?",
        CORRECTNESS_LABELS_V2 if v2 else CORRECTNESS_LABELS,
        "correctness",
    )
    radio(g[1], "2. Trung thành với khoản đã trích?", FAITHFUL_LABELS, "faithful")
    radio(g[2], REFERENCES_TITLE, REFERENCES_LABELS, "references_match")
    st.text_input("Ghi chú (không bắt buộc)", old.get("note", ""), key=f"note_{item_id}")

    def move(step: int) -> None:
        n = ids.index(ss.cur) + step
        if 0 <= n < len(ids):
            ss.cur = ids[n]

    def save() -> None:
        grade = {k: ss.get(f"{k}_{item_id}") for k in human.CRITERIA}
        if any(v is None for v in grade.values()):
            ss.flash.append(("error", "Chọn đủ 3 tiêu chí rồi mới lưu."))
            return
        human.save_grade(run_dir, item_id, {**grade, "note": ss.get(f"note_{item_id}", "")})
        ss.flash.append(("success", f"Đã lưu điểm {item_id}."))
        nxt = next((i for i in ids[ids.index(item_id) + 1 :] if i not in grades), None)
        nxt = nxt or next((i for i in ids if i not in grades and i != item_id), None)
        if nxt:
            ss.cur = nxt

    b = st.container(key="bottom").columns(3)
    b[0].button("💾 Lưu và sang câu chưa chấm", type="primary", on_click=save, width="stretch")
    b[1].button("← Câu trước", on_click=move, args=(-1,), width="stretch")
    b[2].button("Câu sau →", on_click=move, args=(+1,), width="stretch")
    if done == len(ids):
        st.success(
            "Đã chấm đủ. Tính độ đồng thuận: python -m app.evaluation.human agreement "
            f"--run-id {args.run_id}"
        )


if __name__ == "__main__":
    from streamlit import runtime

    if runtime.exists():
        render()
    else:
        sys.exit(launch())
