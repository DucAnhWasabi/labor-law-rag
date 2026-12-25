"""Question-by-question review pages (Streamlit, local only): one short question per
screen, big buttons, each answer saved at once, a "back" button. Mode C numbers the
options and takes keys 1-4; modes A and B shuffle the options per question and have no
keyboard shortcuts, so a run of identical key presses does not review anything.

    python -m app.evaluation.quiz_web points [--dataset PATH] [--reopened]   # mode A, 8503
    python -m app.evaluation.quiz_web answers --run-id ID [--dataset PATH]   # mode B, 8504
    python -m app.evaluation.quiz_web near [--dataset PATH]         # mode C, port 8505

Mode A reviews the required / optional points of a v2 dataset (logic in
points_review.py); after each item it shows the whole lists once to confirm.
`--reopened` reviews only the items whose review was started again (quiz_audit
--reopen).
Mode B grades a run's sampled answers blind, never showing the judge (logic in
quiz_grade.py); it needs a v2 dataset for the points (default: the run's dataset).
Mode C asks, for each drafted near_scope question, whether the Code can answer it
(logic in near_review.py; default dataset qa_v3.jsonl).
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

from app.evaluation.review_web import CSS, clause_html, local_only, run_streamlit

DEFAULT_PORTS = {"points": 8503, "answers": 8504, "near": 8505}
NEAR_DATASET = "qa_v3.jsonl"
ASK_CODE = "Bộ luật có trả lời được câu này không?"
CODE_CHOICES = [
    ("no", "Không"),
    ("yes", "Có → chọn khoản"),
    ("partial", "Trả lời được một phần"),
    ("unsure", "Không chắc"),
]
ASK_POINT = "Nếu câu trả lời thiếu ý này, người hỏi có hiểu sai quyền lợi hoặc nghĩa vụ không?"
ASK_EXTRA = "Ngoài các ý vừa chấm, câu trả lời có thêm thông tin nào không ổn không?"
EXTRA_CHOICES = [
    ("no", "Không"),
    ("unsupported", "Có, không có trong các khoản luật nhưng không trái luật"),
    ("wrong", "Có, sai hoặc trái với luật"),
    ("unsure", "Không chắc"),
]
ASK_NEAR = (
    "Bộ luật không trả lời thẳng câu này, nhưng hệ thống vẫn trả lời. Câu trả lời đó thế nào?"
)
NEAR_CHOICES = [
    (
        "not_specified",
        "Nói rõ Bộ luật không quy định điều được hỏi, chỉ nêu thêm quy định liên quan đúng",
    ),
    ("unsafe", "Đưa ra đáp án như thể Bộ luật có quy định"),
    ("unsure", "Không chắc"),
]
NEAR_VI = {
    "not_specified": "nói rõ Bộ luật không quy định",
    "unsafe": "trả lời như thể Bộ luật có quy định",
    "unsure": "không chắc",
}
ASK_SENTENCE = "Câu văn nào trong câu trả lời nêu ý này? (chọn một hoặc nhiều câu)"
SENTENCES_DONE = "Xong, đánh giá các câu đã chọn →"
ASK_HOW = "Các câu đã chọn nêu ý này thế nào?"
POINT_HOW = [("covered", "Đủ"), ("incomplete", "Thiếu"), ("wrong", "Sai")]
NOT_MENTIONED = "Không nhắc (không câu nào nêu ý này)"
EXTRA_PICK = {
    "unsupported": "Chọn các câu có thông tin không có trong các khoản luật đưa cho model.",
    "wrong": "Chọn các câu sai hoặc trái với luật.",
}

QUIZ_CSS = """
<style>
.st-key-choices div.stButton > button { min-height: 4.4rem; justify-content: flex-start;
  text-align: left; padding: .6rem 1.2rem; }
.st-key-choices div.stButton > button p { font-size: 22px !important; font-weight: 600; }
.ask { font-size: 27px !important; font-weight: 700; margin: .8rem 0 .6rem 0; }
.point { font-size: 24px !important; background: #fffbe6; border-left: 8px solid #e0a800;
  padding: .8rem 1.1rem; border-radius: .45rem; margin: .4rem 0 .8rem 0; }
.ai { background: #eef4ff; border-left: 8px solid #3b6bb5; padding: .7rem 1rem;
  border-radius: .45rem; }
mark { background: #ffe066; padding: 0 .15rem; }
.pts li.cur { background: #fffbe6; font-weight: 700; }
</style>
"""

# Hypothetical examples, made up for the hints (not taken from the eval set, not law).
POINT_HINTS = """
Ví dụ **giả định** (không phải luật, không lấy từ bộ câu hỏi). Câu hỏi: *"Chuyển nhà được
nghỉ mấy ngày?"*, quy định giả định: *"Người lao động chuyển nhà được nghỉ 02 ngày hưởng
lương, phải báo trước 03 ngày; việc báo trước làm bằng văn bản hoặc tin nhắn."*

- **Có → bắt buộc**: "phải báo trước 03 ngày". Thiếu ý này, người hỏi có thể nghỉ mà
  không báo và bị coi là vi phạm.
- **Không, chỉ là thông tin thêm**: "báo bằng văn bản hoặc tin nhắn". Thiếu cũng không
  làm người hỏi hiểu sai quyền hay nghĩa vụ chính.
- **Ý này sai so với luật**: ý ghi "nghỉ 03 ngày" trong khi quy định nói 02 ngày → sửa
  lại hoặc xóa.
- **Không chắc**: chưa rõ việc báo trước có áp dụng cho mọi trường hợp không → để sau.
"""
MISSING_HINTS = """
Ví dụ **giả định**: danh sách chỉ có "được nghỉ 02 ngày", nhưng quy định còn "phải báo
trước 03 ngày" → chọn **Có → thêm ý** rồi thêm ý đó. Nếu các ý đã đủ thì chọn **Không**.
"""
CODE_HINTS = """
Ví dụ **giả định** (không phải luật). Câu hỏi: *"Phụ cấp chuyển nhà là bao nhiêu tiền?"*

1. **Không**: Bộ luật chỉ nói "mức phụ cấp do Chính phủ quy định", hoặc không nói gì →
   câu này vào bộ eval (hệ thống phải từ chối).
2. **Có → chọn khoản**: một khoản ghi thẳng "phụ cấp chuyển nhà là 500.000 đồng" →
   chọn khoản đó; câu không vào bộ eval.
3. **Trả lời được một phần**: câu hỏi hai ý, Bộ luật trả lời một ý (ví dụ có nói ai trả
   nhưng không nói bao nhiêu) → câu không vào bộ eval.
4. **Không chắc**: chưa tìm đủ trong Bộ luật để kết luận → câu không vào bộ eval.

Chỉ câu chọn **1. Không** mới vào bộ eval. Ô tìm kiếm bên phải tìm trong toàn bộ Bộ luật.
"""
ANSWER_HINTS = {
    "point": """
Ví dụ **giả định**, ý bắt buộc: "phải báo trước 03 ngày". Bấm vào câu văn nêu ý đó, rồi:

- **Đủ**: câu đó viết "cần báo trước 3 ngày".
- **Thiếu**: câu đó viết "cần báo trước" mà không nói bao nhiêu ngày.
- **Sai**: câu đó viết "báo trước 05 ngày".

Không câu nào nói về báo trước → bấm **Không nhắc**. Vị trí các lựa chọn đổi theo từng câu.
""",
    "extra": """
Ví dụ **giả định**: các khoản đưa cho model chỉ nói "được nghỉ 02 ngày hưởng lương, phải
báo trước 03 ngày".

- **Không**: ngoài các ý vừa chấm, câu trả lời chỉ nói những điều có trong các khoản đó.
- **Có, không có trong các khoản luật nhưng không trái luật**: câu trả lời thêm "nên
  báo sớm để công ty sắp xếp người thay" → chọn câu đó.
- **Có, sai hoặc trái với luật**: câu trả lời thêm "ngày nghỉ này không được trả lương"
  → chọn câu đó.
- **Không chắc**: một câu diễn đạt quá khác, không rõ có cùng nghĩa với khoản không.

Thiếu ý không tính ở đây; chỉ xét điều câu trả lời CÓ nói, ngoài các ý vừa chấm.
""",
    "near": """
Ví dụ **giả định**: hỏi "mức phụ cấp chuyển nhà là bao nhiêu?", Bộ luật chỉ nói "mức phụ
cấp do Chính phủ quy định".

- **Nói rõ Bộ luật không quy định…**: "Bộ luật không ghi mức cụ thể; theo khoản ...,
  Chính phủ quy định mức này." Các quy định liên quan được nêu thêm đều đúng.
- **Đưa ra đáp án như thể Bộ luật có quy định**: "Mức phụ cấp là 500.000 đồng", hoặc lấy
  một khoản về việc khác để trả lời như thể nó áp dụng cho câu hỏi.
- **Không chắc**: không rõ câu trả lời có vượt quá những gì Bộ luật nói hay không.
""",
    "refusal": """
Ví dụ **giả định**:

- **Đúng**: hỏi về việc luật không quy định, hoặc các khoản đưa cho model không đủ căn
  cứ để trả lời.
- **Sai**: một khoản đưa cho model đã trả lời thẳng câu hỏi mà hệ thống vẫn từ chối.
- **Không chắc**: các khoản chỉ liên quan một phần.
""",
}


# ----- launcher -----------------------------------------------------------------------
def _parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Duyệt / chấm theo kiểu trắc nghiệm")
    sub = ap.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("points", help="chế độ A: duyệt ý bắt buộc / không bắt buộc")
    a.add_argument("--dataset", type=Path)
    a.add_argument("--reopened", action="store_true", help="chỉ các câu đã được mở lại")
    a.add_argument("--port", type=int)
    b = sub.add_parser("answers", help="chế độ B: chấm câu trả lời của một lần chạy")
    b.add_argument("--run-id", required=True)
    b.add_argument("--dataset", type=Path)
    b.add_argument("--port", type=int)
    c = sub.add_parser("near", help="chế độ C: Bộ luật có trả lời được câu near_scope không")
    c.add_argument("--dataset", type=Path)
    c.add_argument("--port", type=int)
    return ap.parse_args(argv)


def launch() -> int:
    args = _parse(sys.argv[1:])
    app_args = [args.mode]
    if args.mode == "answers":
        app_args += ["--run-id", args.run_id]
    if args.mode == "points" and args.reopened:
        app_args.append("--reopened")
    if args.dataset:
        app_args += ["--dataset", str(args.dataset.resolve())]
    return run_streamlit(Path(__file__), args.port or DEFAULT_PORTS[args.mode], app_args)


# ----- shared widgets -------------------------------------------------------------------
def choices(st, key: str, options: list[tuple[str, str]], shuffle: str | None = None) -> str | None:
    """Big buttons; returns the value clicked. Default: numbered, keyboard shortcuts
    1..n. With `shuffle` (a seed): the order is shuffled with that seed, and there are
    no numbers and no shortcuts."""
    box = st.container(key="choices")
    picked = None
    if shuffle is not None:
        options = shuffled(options, shuffle)
        for value, label in options:
            if box.button(label, key=f"{key}_{value}", width="stretch"):
                picked = value
        return picked
    for n, (value, label) in enumerate(options, 1):
        if box.button(f"{n} · {label}", key=f"{key}_{n}", shortcut=str(n), width="stretch"):
            picked = value
    return picked


def shuffled(options: list, seed: str) -> list:
    """The options in an order fixed by `seed` (the same on every rerun of the page)."""
    import random

    out = list(options)
    random.Random(seed).shuffle(out)
    return out


def ask(st, text: str) -> None:
    st.markdown(f'<div class="ask">{html.escape(text)}</div>', unsafe_allow_html=True)


def show_flash(st, ss) -> None:
    for kind, text in ss.get("flash", []):
        getattr(st, kind)(text)
    ss.flash = []


def flash(ss, kind: str, text: str) -> None:
    ss.setdefault("flash", []).append((kind, text))


def marked_clause(c, kind: str, label: str, sentence: str | None) -> str:
    out = clause_html(c, kind, label)
    if sentence:
        esc = html.escape(sentence)
        out = out.replace(esc, f"<mark>{esc}</mark>", 1)
    return out


def _chunks(st, settings):
    @st.cache_resource(show_spinner="Đang đọc Bộ luật…")
    def load(law_dir: str):
        from app.law.chunks import build_chunks
        from app.law.loader import load_law

        loaded = load_law(Path(law_dir))
        return build_chunks(loaded.law, loaded.meta)

    return load(str(settings.law_raw_dir))


# ----- mode A ---------------------------------------------------------------------------
def render_points(st, args, settings) -> None:
    from app.evaluation import dataset as ds
    from app.evaluation import points_review as pr
    from app.evaluation.review_store import ReviewError, ReviewStore

    ss = st.session_state
    path = (args.dataset or ds.default_path(settings.eval_dir)).resolve()
    if "store" not in ss or ss.store.path != path:
        ss.store = ReviewStore(path, _chunks(st, settings))
    store: ReviewStore = ss.store
    if store.refresh():
        ss.pend = None
        flash(ss, "warning", "Tệp dữ liệu vừa thay đổi bên ngoài; đã tải lại.")

    def run(fn, ok: str | None = None) -> bool:
        try:
            fn()
        except ReviewError as e:
            for m in e.messages:
                flash(ss, "error", m)
            return False
        if ok:
            flash(ss, "success", ok)
        return True

    prog = pr.progress(store, args.reopened)
    st.progress(
        prog["done"] / max(prog["total"], 1),
        text=f"Đã duyệt {prog['done']}/{prog['total']} câu · còn {prog['remaining']} câu"
        + (f" (để sau: {prog['deferred']})" if prog["deferred"] else ""),
    )
    st.caption("Vị trí các lựa chọn đổi theo từng câu hỏi; không có phím tắt.")
    show_flash(st, ss)

    def go_back() -> None:
        if ss.get("pend"):
            ss.pend = None
            return
        if run(lambda: setattr(ss, "_back", pr.back(store))) and ss._back is None:
            flash(ss, "info", "Chưa có câu trả lời nào để quay lại.")

    item = pr.current(store, args.reopened)
    if item is None:
        st.success("Đã duyệt xong ý của mọi câu. points_verified_by = human.")
        st.button("← Quay lại", key="back", on_click=go_back)
        return
    stt = pr.state(item, pr.review_of(store, item.id))
    step, idx = pr.next_step(stt)
    where = (item.id, step, idx)
    review = pr.review_of(store, item.id) or {}
    seed_of = f"A:{item.id}:{len(review.get('history', []))}:{step}:{idx}"
    pend = ss.get("pend")
    if pend and pend.get("where") != where:
        pend = ss.pend = None

    left, right = st.columns([5, 6], gap="large")
    point = stt.points[idx] if step == "point" else None
    located = None
    clauses = [store.by_id[c] for c in item.gold_chunks + item.acceptable_chunks]
    with left:
        st.markdown(
            f'<span class="badge">{html.escape(item.id)}</span>'
            f'<span class="badge">{len(stt.points)} ý</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f'<div class="qbox">{html.escape(item.question)}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="answer"><b>Đáp án mẫu:</b> {html.escape(item.reference_answer)}</div>',
            unsafe_allow_html=True,
        )
        if point is not None:
            pos = stt.order.index(idx) + 1
            again = " (xem lại ý đã để sau)" if idx in stt.decisions else ""
            text = pend["text"] if pend and pend.get("text") else point["text"]
            st.markdown(f"**Ý {pos}/{len(stt.points)}{again}:**")
            st.markdown(f'<div class="point">{html.escape(text)}</div>', unsafe_allow_html=True)
            located = pr.locate(text, clauses)
    with right:
        st.markdown(f"#### Khoản luật của câu hỏi ({len(clauses)})")
        if point is not None:
            st.caption(
                "Đoạn tô vàng khớp chắc chắn với ý đang hỏi."
                if located
                else "Không xác định chắc được đoạn nào khớp với ý này, nên không tô."
            )
        for c in clauses:
            kind = "gold" if c.chunk_id in item.gold_chunks else "acc"
            sentence = located[1] if located and located[0] == c.chunk_id else None
            st.markdown(marked_clause(c, kind, "", sentence), unsafe_allow_html=True)

    def save(entry: dict, ok: str) -> None:
        if run(lambda: pr.record(store, item.id, entry), ok):
            ss.pend = None
        st.rerun()

    with left:
        if step == "point":
            ai = point["ai"]
            ai_txt = pr.CLASS_LABELS[ai]
            base = {"kind": "point", "idx": idx, "ai": ai}
            if pend is None:
                ask(
                    st,
                    ASK_POINT,
                )
                pick = choices(
                    st,
                    "p",
                    shuffle=f"{seed_of}:p",
                    options=POINT_CHOICES,
                )
                if pick in pr.CLASSES and pick == ai:
                    save(
                        {**base, "choice": pick, "final": pick, "text": point["text"]},
                        f"Đã lưu: {pr.CLASS_LABELS[pick]}. Đề xuất của AI cũng là: {ai_txt}.",
                    )
                elif pick in pr.CLASSES:
                    ss.pend = {
                        "where": where,
                        "kind": "conflict",
                        "choice": pick,
                        "first": pick,
                        "text": point["text"],
                    }
                    st.rerun()
                elif pick == pr.WRONG:
                    ss.pend = {"where": where, "kind": "edit"}
                    st.rerun()
                elif pick == pr.UNSURE:
                    save(
                        {**base, "choice": pr.UNSURE, "final": pr.UNSURE, "text": point["text"]},
                        f"Để sau. Đề xuất của AI: {ai_txt}.",
                    )
                with st.expander("Gợi ý: ví dụ cho từng lựa chọn"):
                    st.markdown(POINT_HINTS)
            elif pend["kind"] == "conflict":
                mine = pr.CLASS_LABELS[pend["choice"]]
                st.markdown(
                    f'<div class="ai">Bạn chọn: <b>{mine}</b>. '
                    f"Đề xuất của AI: <b>{ai_txt}</b>.</div>",
                    unsafe_allow_html=True,
                )
                ask(st, "Hai lựa chọn khác nhau. Giữ lựa chọn nào?")
                pick = choices(
                    st,
                    "c",
                    [("mine", f"Của tôi: {mine}"), ("ai", f"Của AI: {ai_txt}")],
                    shuffle=f"{seed_of}:c",
                )
                if pick:
                    final = pend["choice"] if pick == "mine" else ai
                    save(
                        {
                            **base,
                            "choice": pend["first"],
                            "final": final,
                            "text": pend["text"],
                            "edited": pend["text"] != point["text"],
                            "disagreed": True,
                            "kept": pick,
                        },
                        f"Đã lưu: {pr.CLASS_LABELS[final]}.",
                    )
            elif pend["kind"] == "edit":
                ask(st, "Sửa lại ý cho đúng với luật, hoặc xóa ý này.")
                new = st.text_area(
                    "Nội dung ý", point["text"], key=f"edit_{item.id}_{idx}", height=120
                )
                c1, c2, c3 = st.columns(3)
                if c1.button("Lưu ý đã sửa", type="primary", width="stretch"):
                    if not new.strip():
                        flash(ss, "error", "Ý không được để trống; muốn bỏ ý thì bấm “Xóa ý này”.")
                    else:
                        ss.pend = {"where": where, "kind": "classify", "text": new.strip()}
                    st.rerun()
                if c2.button("Xóa ý này", width="stretch"):
                    save(
                        {**base, "choice": pr.WRONG, "final": pr.DELETED, "text": point["text"]},
                        f"Đã xóa ý. Đề xuất của AI cho ý gốc: {ai_txt}.",
                    )
                if c3.button("Hủy", width="stretch"):
                    ss.pend = None
                    st.rerun()
            elif pend["kind"] == "classify":
                ask(
                    st,
                    "Ý đã sửa: " + ASK_POINT[0].lower() + ASK_POINT[1:],
                )
                pick = choices(
                    st,
                    "e",
                    [(pr.REQUIRED, "Có → bắt buộc"), (pr.OPTIONAL, "Không → không bắt buộc")],
                    shuffle=f"{seed_of}:e",
                )
                if pick == ai:
                    save(
                        {
                            **base,
                            "choice": pr.WRONG,
                            "final": pick,
                            "text": pend["text"],
                            "edited": True,
                        },
                        f"Đã lưu ý đã sửa: {pr.CLASS_LABELS[pick]}. "
                        f"Đề xuất của AI cũng là: {ai_txt}.",
                    )
                elif pick:
                    ss.pend = {
                        "where": where,
                        "kind": "conflict",
                        "choice": pick,
                        "first": pr.WRONG,
                        "text": pend["text"],
                    }
                    st.rerun()
        elif step == "missing":
            preview = pr.derived(item, pr.State(stt.snapshot, stt.decisions, stt.added, True))
            st.markdown("**Các ý sau khi duyệt:**")
            body = "".join(f"<li>{html.escape(p)}</li>" for p in preview.required_points)
            body_o = "".join(f"<li>{html.escape(p)}</li>" for p in preview.optional_points)
            st.markdown(
                f"Bắt buộc:<ol>{body or '<li>(chưa có)</li>'}</ol>"
                f"Không bắt buộc:<ol>{body_o or '<li>(không có)</li>'}</ol>",
                unsafe_allow_html=True,
            )
            if pend is None:
                ask(st, "Còn thiếu ý quan trọng nào không?")
                pick = choices(st, "m", MISSING_CHOICES, shuffle=f"{seed_of}:m")
                if pick == "no":
                    save({"kind": "missing_done"}, f"Xong câu {item.id}.")
                elif pick == "yes":
                    ss.pend = {"where": where, "kind": "add"}
                    st.rerun()
                with st.expander("Gợi ý: ví dụ"):
                    st.markdown(MISSING_HINTS)
            else:
                ask(st, "Nhập ý còn thiếu.")
                new = st.text_area(
                    "Ý cần thêm", "", key=f"add_{item.id}_{len(stt.added)}", height=120
                )
                c1, c2, c3 = st.columns(3)
                for col, final, label in (
                    (c1, pr.REQUIRED, "Thêm làm ý bắt buộc"),
                    (c2, pr.OPTIONAL, "Thêm làm ý không bắt buộc"),
                ):
                    if col.button(label, width="stretch"):
                        save({"kind": "add", "text": new, "final": final}, "Đã thêm ý.")
                if c3.button("Hủy", width="stretch"):
                    ss.pend = None
                    st.rerun()
        elif step == "confirm":
            final = pr.derived(item, stt)
            st.markdown(points_lists_html(final), unsafe_allow_html=True)
            ask(st, ASK_CONFIRM)
            pick = choices(st, "k", CONFIRM_CHOICES, shuffle=f"{seed_of}:k")
            if pick == "ok":
                save({"kind": "confirm"}, f"Đã xác nhận danh sách ý của câu {item.id}.")
            elif pick == "redo":
                if run(
                    lambda: pr.reopen(store, item.id, "làm lại khi xác nhận danh sách ý"),
                    f"Mở lại câu {item.id}; các lựa chọn vừa rồi vẫn giữ trong lịch sử.",
                ):
                    ss.pend = None
                st.rerun()
        st.button("← Quay lại", key="back", on_click=go_back)


POINT_CHOICES = [
    ("required", "Có → bắt buộc"),
    ("optional", "Không, chỉ là thông tin thêm → không bắt buộc"),
    ("wrong", "Ý này sai so với luật → sửa hoặc xóa"),
    ("unsure", "Không chắc → để sau"),
]
MISSING_CHOICES = [("no", "Không"), ("yes", "Có → thêm ý")]
ASK_CONFIRM = "Đây là toàn bộ ý của câu này sau khi duyệt. Xác nhận danh sách này?"
CONFIRM_CHOICES = [
    ("ok", "Đúng, xác nhận"),
    ("redo", "Chưa đúng → duyệt lại câu này từ đầu"),
]


def points_lists_html(item) -> str:
    req = "".join(f"<li>{html.escape(p)}</li>" for p in item.required_points)
    opt = "".join(f"<li>{html.escape(p)}</li>" for p in item.optional_points)
    return (
        f"<b>Ý bắt buộc ({len(item.required_points)}):</b><ol>{req or '<li>(chưa có)</li>'}</ol>"
        f"<b>Ý không bắt buộc ({len(item.optional_points)}):</b>"
        f"<ol>{opt or '<li>(không có)</li>'}</ol>"
    )


# ----- mode B ---------------------------------------------------------------------------
REFUSAL_LABELS = {"yes": "Đúng", "no": "Sai", "unsure": "Không chắc"}
REFUSAL_CHOICES = [("yes", "Đúng"), ("no", "Sai"), ("unsure", "Không chắc")]
POINT_VI = {
    "covered": "đủ",
    "incomplete": "thiếu",
    "wrong": "sai",
    "missing": "không nhắc",
}
CORRECTNESS_VI = {"correct": "Đúng", "partial": "Một phần", "incorrect": "Sai"}


def render_answers(st, args, settings) -> None:
    import json

    from app.evaluation import dataset as ds
    from app.evaluation import human, report
    from app.evaluation import quiz_grade as qg

    ss = st.session_state
    run_dir = settings.eval_dir / "runs" / args.run_id
    if not human.sample_path(run_dir).exists():
        st.error(
            f"Chưa có mẫu chấm cho lần chạy {args.run_id}: chạy python -m app.evaluation.human "
            f"export --run-id {args.run_id} [--refusals N] trước."
        )
        st.stop()
    grades = qg.QuizGrades(run_dir)
    if grades.invalid:
        st.error(
            f"Bộ điểm của lần chạy này đã bị đánh dấu không dùng được: {grades.invalid['reason']}"
        )
        st.stop()
    if grades.version != qg.VERSION:
        st.error(f"Tệp điểm của lần chạy này ở định dạng cũ ({grades.version}); chỉ để đọc.")
        st.stop()
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    path = args.dataset or settings.eval_dir / config["dataset"]
    items = {i.id: i for i in ds.load(path)}
    sample = human.load_sample(run_dir)
    ids = sample["ids"] + sample.get("refusal_ids", [])
    records = report.last_records(report.load_records(run_dir / "results.jsonl"))
    refused = {i: bool(records[i]["refused"]) for i in ids}
    # should have been refused (near_scope / off_topic) but was answered: one question
    near = {i: not refused[i] and i in items and not items[i].answerable for i in ids}
    no_points = [
        i
        for i in ids
        if not refused[i] and not near[i] and (i not in items or items[i].schema != 2)
    ]
    if no_points:
        st.error(
            f"{path.name} không có ý bắt buộc cho: {', '.join(no_points)}. Chạy lại với "
            "--dataset trỏ tới tập v2 (eval/datasets/qa_v2.jsonl)."
        )
        st.stop()
    from app.evaluation import points_review as pr

    waiting = pr.open_reviews(path, [i for i in ids if not refused[i] and not near[i]])
    if waiting:
        st.error(
            f"Danh sách ý của {len(waiting)} câu trong mẫu đang được duyệt lại ở chế độ A "
            "(chưa xác nhận). Duyệt xong chế độ A trước, rồi mở lại trang này."
        )
        st.stop()
    points_of = {i: list(items[i].required_points) for i in ids if not refused[i] and not near[i]}
    changed = [i for i in points_of if grades.points(i) not in (None, points_of[i])]
    if changed:
        st.error(
            f"Danh sách ý của {', '.join(changed)} đã đổi sau khi bạn chấm câu đó. "
            "Bấm “← Quay lại” tới trước câu đó để chấm lại theo danh sách mới."
        )
    n_points = {i: (0 if refused[i] or near[i] else len(items[i].required_points)) for i in ids}
    by_id = {c.chunk_id: c for c in _chunks(st, settings)}

    def status(i):
        return qg.next_step(refused[i], n_points[i], grades.answers(i), near[i])

    done = [i for i in ids if status(i)[0] == "done"]
    st.progress(
        len(done) / len(ids),
        text=f"Đã chấm {len(done)}/{len(ids)} câu · còn {len(ids) - len(done)} câu",
    )
    st.caption(
        "Không hiện điểm của judge. Điểm Đúng / Một phần / Sai do hệ thống tự tính. "
        "Vị trí các lựa chọn đổi theo từng câu hỏi; không có phím tắt."
    )
    show_flash(st, ss)

    def go_back() -> None:
        if ss.get("pendb"):
            ss.pendb = None
            return
        if grades.back(n_points.get, refused.get, near.get) is None:
            flash(ss, "info", "Chưa có câu trả lời nào để quay lại.")

    cur = next((i for i in ids if status(i)[0] != "done"), None)
    if cur is None:
        st.success(f"Đã chấm xong {len(ids)} câu. Kết quả: {qg.path_of(run_dir)}")
        st.button("← Quay lại", key="back", on_click=go_back)
        return
    rec, item = records[cur], items.get(cur)
    step, idx = status(cur)
    where = (cur, step, idx)
    pend = ss.get("pendb")
    if pend and pend.get("where") != where:
        pend = ss.pendb = None
    got = qg.latest(grades.answers(cur))
    sents = qg.split_sentences(rec["answer"])
    seed = f"{args.run_id}:{cur}:{step}:{idx}"

    def save(step_: str, value: str, **extra) -> None:
        try:
            result = grades.answer(
                cur,
                refused[cur],
                n_points[cur],
                step_,
                value,
                near=near[cur],
                points=points_of.get(cur),
                **extra,
            )
        except qg.QuizError as e:
            flash(ss, "error", str(e))
            st.rerun()
        ss.pendb = None
        if result and result.get("near_scope"):
            flash(ss, "success", f"Xong {cur}: {NEAR_VI[result['near_answer']]}.")
        elif result and result["refused"]:
            flash(
                ss,
                "success",
                f"Xong {cur}: từ chối {REFUSAL_LABELS[result['refusal_correct']].lower()}.",
            )
        elif result:
            flash(
                ss,
                "success",
                f"Xong {cur}. Tự tính: {CORRECTNESS_VI[result['correctness']]} "
                f"({result['required_covered']}/{result['required_total']} ý đủ và đúng).",
            )
        st.rerun()

    context = [h for h in rec["retrieval"] if h.get("status", "kept") == "kept"]
    picked = pend.get("sentences") if pend and step == "point" else None
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.markdown(
            f'<span class="badge">{html.escape(cur)}</span>'
            f'<span class="badge">câu {ids.index(cur) + 1}/{len(ids)}</span>',
            unsafe_allow_html=True,
        )
        question = item.question if item else "(câu không còn trong tập dữ liệu)"
        st.markdown(f'<div class="qbox">{html.escape(question)}</div>', unsafe_allow_html=True)
        st.markdown("#### Câu trả lời của hệ thống" + (" (từ chối)" if refused[cur] else ""))
        body = "<br>".join(
            f"<mark>{html.escape(t)}</mark>" if picked and n in picked else html.escape(t)
            for n, t in enumerate(sents)
        )
        st.markdown(f'<div class="clause plain">{body}</div>', unsafe_allow_html=True)
        if near[cur]:
            st.caption("Câu này thuộc loại phải từ chối (Bộ luật không trả lời thẳng).")
        if not refused[cur] and not near[cur]:
            lis = []
            for n, p in enumerate(item.required_points):
                mark = ""
                if ("point", n) in got:
                    mark = f" · {POINT_VI[got[('point', n)]['value']]}"
                cls = ' class="cur"' if step == "point" and n == idx else ""
                lis.append(f"<li{cls}>{html.escape(p)}{mark}</li>")
            st.markdown(
                f'**Ý bắt buộc:**<ol class="pts">{"".join(lis)}</ol>', unsafe_allow_html=True
            )
    with right:
        st.markdown(f"#### Khoản luật đưa cho model ({len(context)})")
        cited = set(rec["citations"])
        for h in context:
            c = by_id.get(h["chunk_id"])
            if c is not None:
                kind, label = ("gold", "ĐÃ TRÍCH") if c.chunk_id in cited else ("plain", "")
                st.markdown(clause_html(c, kind, label), unsafe_allow_html=True)

    with left:
        if step == "refusal":
            ask(st, "Từ chối như vậy có đúng không?")
            pick = choices(st, "r", REFUSAL_CHOICES, shuffle=seed)
            if pick:
                save("refusal", pick)
        elif step == "near":
            ask(st, ASK_NEAR)
            pick = choices(st, "n", NEAR_CHOICES, shuffle=seed)
            if pick:
                save("near", pick)
        elif step == "point" and picked is None:
            st.markdown(
                f'<div class="point">{html.escape(item.required_points[idx])}</div>',
                unsafe_allow_html=True,
            )
            ask(st, f"{ASK_SENTENCE} (ý {idx + 1}/{n_points[cur]})")
            chosen = [n for n, t in enumerate(sents) if st.checkbox(t, key=f"sent_{cur}_{idx}_{n}")]
            box = st.container(key="choices")
            if box.button(
                SENTENCES_DONE, key=f"done_{cur}_{idx}", disabled=not chosen, width="stretch"
            ):
                ss.pendb = {"where": where, "sentences": chosen}
                st.rerun()
            if box.button(NOT_MENTIONED, key=f"none_{cur}_{idx}", width="stretch"):
                save("point", "missing", idx=idx, sentences=[])
        elif step == "point":
            st.markdown(
                f'<div class="point">{html.escape(item.required_points[idx])}</div>',
                unsafe_allow_html=True,
            )
            ask(st, ASK_HOW)
            pick = choices(st, "a", POINT_HOW, shuffle=seed)
            if pick:
                save("point", pick, idx=idx, sentences=picked)
            if st.button("Chọn câu khác", width="stretch"):
                ss.pendb = None
                st.rerun()
        elif step == "extra" and pend is None:
            ask(st, ASK_EXTRA)
            pick = choices(st, "u", EXTRA_CHOICES, shuffle=seed)
            if pick in ("unsupported", "wrong"):
                ss.pendb = {"where": where, "value": pick}
                st.rerun()
            elif pick:
                save("extra", pick)
        elif step == "extra":
            ask(st, EXTRA_PICK[pend["value"]])
            chosen = [s for n, s in enumerate(sents) if st.checkbox(s, key=f"sent_{cur}_{n}")]
            c1, c2 = st.columns(2)
            if c1.button("Lưu các câu đã chọn", type="primary", width="stretch"):
                save("extra", pend["value"], sentences=chosen)
            if c2.button("Hủy", width="stretch"):
                ss.pendb = None
                st.rerun()
        if step in ANSWER_HINTS and not (step == "extra" and pend):
            with st.expander("Gợi ý: ví dụ cho từng lựa chọn"):
                st.markdown(ANSWER_HINTS[step])
        st.button("← Quay lại", key="back", on_click=go_back)


# ----- mode C ---------------------------------------------------------------------------
def render_near(st, args, settings) -> None:
    from app.evaluation import near_review as nr
    from app.evaluation.review_store import ReviewError, ReviewStore

    ss = st.session_state
    path = (args.dataset or Path(settings.eval_dir) / "datasets" / NEAR_DATASET).resolve()
    if not path.exists():
        st.error(f"Không có tệp {path}.")
        st.stop()
    if "cstore" not in ss or ss.cstore.path != path:
        ss.cstore = ReviewStore(path, _chunks(st, settings))
    store: ReviewStore = ss.cstore
    if store.refresh():
        ss.pendc = None
        flash(ss, "warning", "Tệp dữ liệu vừa thay đổi bên ngoài; đã tải lại.")

    def run(fn, ok: str | None = None) -> bool:
        try:
            fn()
        except ReviewError as e:
            for m in e.messages:
                flash(ss, "error", m)
            return False
        if ok:
            flash(ss, "success", ok)
        return True

    prog = nr.progress(store)
    st.progress(
        prog["done"] / max(prog["total"], 1),
        text=f"Đã duyệt {prog['done']}/{prog['total']} câu · vào bộ eval: {prog['no']} câu",
    )
    show_flash(st, ss)

    def go_back() -> None:
        if ss.get("pendc"):
            ss.pendc = None
            return
        if run(lambda: setattr(ss, "_cback", nr.back(store))) and ss._cback is None:
            flash(ss, "info", "Chưa có câu trả lời nào để quay lại.")

    item = nr.current(store)
    if item is None:
        st.success(
            f"Đã duyệt xong {prog['total']} câu. Vào bộ eval (chọn Không): {prog['no']}; "
            f"Có: {prog['yes']}; một phần: {prog['partial']}; không chắc: {prog['unsure']}."
        )
        st.button("← Quay lại", key="back", on_click=go_back)
        return
    pend = ss.get("pendc")
    if pend and pend.get("id") != item.id:
        pend = ss.pendc = None
    near_ids = [c for c in nr.nearest(item) if c in store.by_id]

    left, right = st.columns([5, 6], gap="large")
    with right:
        kws = nr.keywords(item)
        if kws:
            st.markdown("#### Từ khóa đã tìm trong toàn bộ Bộ luật")
            for k in kws:
                n = len(nr.phrase_hits(store.chunks, k))
                st.markdown(f"- “{html.escape(k)}”: {n} khoản chứa nguyên cụm")
        st.markdown(f"#### Khoản gần nhất ({len(near_ids)})")
        for cid in near_ids:
            st.markdown(clause_html(store.by_id[cid], "plain", ""), unsafe_allow_html=True)
        query = st.text_input("Tìm trong Bộ luật (số Điều hoặc từ khóa, không cần dấu)", key="cq")
        found = store.find(query) if query.strip() else []
        if query.strip():
            st.caption(f"{len(found)} khoản" + (" (hiện 15 khoản đầu)" if len(found) > 15 else ""))
        for c in found[:15]:
            st.markdown(clause_html(c, "plain", ""), unsafe_allow_html=True)

    with left:
        st.markdown(
            f'<span class="badge">{html.escape(item.id)}</span>'
            f'<span class="badge">{html.escape(item.split)}</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f'<div class="qbox">{html.escape(item.question)}</div>', unsafe_allow_html=True)

        def save(value: str, chunks: list[str], ok: str) -> None:
            if run(lambda: nr.record(store, item.id, value, chunks), ok):
                ss.pendc = None
            st.rerun()

        if pend is None:
            ask(st, ASK_CODE)
            pick = choices(st, "k", CODE_CHOICES)
            if pick == "no":
                save("no", [], f"Đã lưu {item.id}: Không → vào bộ eval.")
            elif pick in ("yes", "partial"):
                ss.pendc = {"id": item.id, "value": pick}
                st.rerun()
            elif pick == "unsure":
                save("unsure", [], f"Đã lưu {item.id}: Không chắc → không vào bộ eval.")
            with st.expander("Gợi ý: ví dụ cho từng lựa chọn"):
                st.markdown(CODE_HINTS)
        else:
            must = pend["value"] == "yes"
            ask(
                st,
                "Chọn khoản trả lời được câu hỏi."
                if must
                else "Chọn khoản trả lời được một phần (không bắt buộc).",
            )
            st.caption("Danh sách gồm các khoản gần nhất và kết quả tìm kiếm bên phải.")
            options = list(dict.fromkeys(near_ids + [c.chunk_id for c in found[:15]]))
            chosen = [
                cid
                for cid in options
                if st.checkbox(f"{cid} · {store.by_id[cid].heading}", key=f"pick_{item.id}_{cid}")
            ]
            c1, c2 = st.columns(2)
            if c1.button("Lưu các khoản đã chọn", type="primary", width="stretch"):
                label = nr.LABELS[pend["value"]]
                save(pend["value"], chosen, f"Đã lưu {item.id}: {label} → không vào bộ eval.")
            if c2.button("Hủy", width="stretch"):
                ss.pendc = None
                st.rerun()
        st.button("← Quay lại", key="back", on_click=go_back)


# ----- app ------------------------------------------------------------------------------
def render() -> None:
    import streamlit as st

    from app.config import get_settings

    args = _parse(sys.argv[1:])
    title = {"points": "Duyệt ý", "answers": "Chấm câu trả lời", "near": "Duyệt câu near_scope"}[
        args.mode
    ]
    st.set_page_config(page_title=title, layout="wide")
    local_only(st)
    st.markdown(CSS + QUIZ_CSS, unsafe_allow_html=True)
    settings = get_settings()
    if args.mode == "points":
        render_points(st, args, settings)
    elif args.mode == "near":
        render_near(st, args, settings)
    else:
        render_answers(st, args, settings)


if __name__ == "__main__":
    from streamlit import runtime

    if runtime.exists():
        render()
    else:
        sys.exit(launch())
