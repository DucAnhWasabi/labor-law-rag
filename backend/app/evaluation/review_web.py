"""Local web UI (Streamlit) for reviewing eval questions, one question per screen.

It is a front end only: reading, writing, validation, progress tracking and undo all
come from `app.evaluation.review_store.ReviewStore`, the same code as the review CLI.

    python -m app.evaluation.review_web [--dataset PATH] [--port 8501]

The launcher binds the server to 127.0.0.1, and the page refuses to render unless the
server address is a loopback address (so `streamlit run` without the setting shows only
an error). Streamlit is a dev dependency; it is not installed in the production image.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
DEFAULT_PORT = 8501
SEARCH_LIMIT = 25
BASE_FONT_PX = 18

STATUS_FILTERS = {
    "Cần duyệt (chưa duyệt + để sau)": ("pending", "deferred"),
    "Chưa duyệt": ("pending",),
    "Để sau": ("deferred",),
    "Đã duyệt": ("verified",),
    "Đã sửa so với bản nháp": ("edited",),
    "Tất cả": (),
}
TYPE_LABELS = {
    "direct": "direct: hỏi thẳng",
    "paraphrase": "paraphrase: diễn đạt lại",
    "multi_chunk": "multi_chunk: nhiều khoản",
    "near_scope": "near_scope: gần phạm vi, phải từ chối",
    "off_topic": "off_topic: ngoài phạm vi, phải từ chối",
}

CSS = f"""
<style>
html, body, .stApp {{ font-size: {BASE_FONT_PX}px; }}
.stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp [data-baseweb="select"] *, .stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stCaptionContainer"] *, .stApp [data-testid="stMetricLabel"] *,
.stApp [data-testid="stWidgetLabel"] *, .stApp [data-testid="stExpander"] summary *,
.stApp [data-testid="stProgress"] *, .stApp [data-testid="stTooltipContent"] *,
.stApp [data-testid="stMarkdownContainer"] * {{
  font-size: max({BASE_FONT_PX}px, 1em);
  line-height: 1.55;
}}
.block-container {{ padding-top: 2.2rem; max-width: 1700px; }}
.qbox {{ font-size: 30px !important; font-weight: 600; line-height: 1.4;
  margin: .4rem 0 1rem 0; }}
.badge {{ display: inline-block; padding: .1rem .6rem; border-radius: .5rem;
  margin-right: .4rem; background: #eef1f5; color: #1f2937; }}
.badge.refuse {{ background: #fde8e8; color: #8a1c1c; }}
.badge.ok {{ background: #e3f4e8; color: #14532d; }}
.badge.edit {{ background: #fff3d6; color: #7a4b00; }}
.answer {{ background: #f3f6fb; border-left: 6px solid #3b6bb5; padding: .8rem 1rem;
  border-radius: .4rem; margin-bottom: .6rem; }}
.clause {{ border-radius: .5rem; padding: .75rem 1rem; margin: .3rem 0 .2rem 0; }}
.clause.gold {{ background: #ecf7ef; border-left: 7px solid #2e8b57; }}
.clause.acc {{ background: #fff5e0; border-left: 7px solid #d4880f; }}
.clause.plain {{ background: #f6f6f6; border-left: 7px solid #a0a0a0; }}
.clause .cid {{ font-weight: 700; }}
.clause .kind {{ float: right; font-weight: 600; }}
.clause .head {{ font-weight: 600; margin: .15rem 0; }}
.clause .intro {{ font-style: italic; margin: .15rem 0 .35rem 0; }}
.clause p {{ margin: .15rem 0; }}
.clause p.pt {{ padding-left: 1.6rem; }}
.clause .chg {{ color: #8a4b00; }}
div.stButton > button {{ min-height: 2.9rem; }}
.st-key-bottom div.stButton > button {{ min-height: 3.8rem; font-weight: 700; }}
</style>
"""


# ----- launcher -------------------------------------------------------------------
def _parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Duyệt câu hỏi đánh giá trên trình duyệt")
    ap.add_argument("--dataset", type=Path, default=None)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    return ap.parse_args(argv)


def run_streamlit(script: Path, port: int, app_args: list[str]) -> int:
    """Starts Streamlit on 127.0.0.1 with `script` as the app (shared with grade_web)."""
    from streamlit.web import cli as stcli

    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    sys.argv = [
        "streamlit",
        "run",
        str(Path(script).resolve()),
        "--server.address=127.0.0.1",
        f"--server.port={port}",
        "--server.headless=true",
        "--browser.gatherUsageStats=false",
        "--client.toolbarMode=minimal",
        f"--theme.baseFontSize={BASE_FONT_PX}",
        "--",
        *app_args,
    ]
    print(f"Mở trình duyệt tại: http://127.0.0.1:{port}  (Ctrl+C để dừng)")
    return stcli.main()


def launch(argv: list[str] | None = None) -> int:
    args = _parse(sys.argv[1:] if argv is None else argv)
    app_args = ["--dataset", str(args.dataset.resolve())] if args.dataset else []
    return run_streamlit(Path(__file__), args.port, app_args)


def local_only(st) -> None:
    """Stops the page unless the server listens on a loopback address."""
    if st.get_option("server.address") not in LOCAL_HOSTS:
        st.error(
            "Giao diện này chỉ chạy ở localhost. Khởi động bằng lệnh python -m "
            "app.evaluation.review_web (hoặc app.evaluation.grade_web)."
        )
        st.stop()


# ----- rendering helpers ----------------------------------------------------------
_POINT = re.compile(r"^([a-zđ]{1,2}\)|\d+[a-z]?\)|-|\+)\s")


def clause_html(c, kind: str, label: str = "") -> str:
    """One clause: id, Điều heading, câu dẫn, then one paragraph per line (điểm a, b, c)."""
    e = html.escape
    change = ""
    if c.change_type:
        word = "bổ sung" if c.change_type == "added" else "sửa đổi"
        change = f' <span class="chg">[{word}, hiệu lực từ {c.text_effective_from:%d/%m/%Y}]</span>'
    lines = [ln for ln in c.content.split("\n") if ln.strip()]
    body = "".join(
        f'<p class="pt">{e(ln)}</p>' if _POINT.match(ln) else f"<p>{e(ln)}</p>" for ln in lines
    )
    intro = f'<div class="intro">Câu dẫn: {e(c.intro)}</div>' if c.intro else ""
    tag = f'<span class="kind">{e(label)}</span>' if label else ""
    return (
        f'<div class="clause {kind}">{tag}<div class="cid">{e(c.chunk_id)} · {e(c.citation)}'
        f'{change}</div><div class="head">{e(c.heading)}</div>{intro}{body}</div>'
    )


def short(text: str, limit: int = 300) -> str:
    text = text.replace("\n", " / ")
    return text if len(text) <= limit else text[:limit] + "…"


# ----- app ------------------------------------------------------------------------
def render() -> None:  # one screen, laid out top to bottom
    import streamlit as st

    from app.config import get_settings
    from app.evaluation import dataset as ds
    from app.evaluation.review_store import STATUS_LABELS, VERIFIED, ReviewError, ReviewStore

    st.set_page_config(page_title="Duyệt câu hỏi đánh giá", layout="wide")
    local_only(st)
    st.markdown(CSS, unsafe_allow_html=True)

    args = _parse(sys.argv[1:])
    settings = get_settings()
    path = (args.dataset or ds.default_path(settings.eval_dir)).resolve()

    @st.cache_resource(show_spinner="Đang đọc Bộ luật…")
    def load_chunks(law_dir: str):
        from app.law.chunks import build_chunks
        from app.law.loader import load_law

        loaded = load_law(Path(law_dir))
        return build_chunks(loaded.law, loaded.meta)

    ss = st.session_state
    if "store" not in ss or ss.store.path != path:
        ss.store = ReviewStore(path, load_chunks(str(settings.law_raw_dir)))
        ss.rev = 0
        ss.cur = st.query_params.get("id")
        ss.flash = []
    store: ReviewStore = ss.store
    if store.refresh():
        ss.flash.append(("warning", "Tệp dữ liệu vừa được thay đổi bên ngoài; đã tải lại."))
        ss.rev += 1

    def flash(kind: str, text: str) -> None:
        ss.flash.append((kind, text))

    def run(fn, ok: str, advance_to: str | None = None) -> bool:
        try:
            fn()
        except ReviewError as e:
            flash("error", "Không lưu. " + " ".join(e.messages))
            ss.rev += 1
            return False
        flash("success", ok)
        ss.rev += 1
        if advance_to:
            ss.cur = advance_to
        return True

    # ----- filters and the current item -------------------------------------
    order = {it.id: n for n, it in enumerate(store.items)}

    def matches(it) -> bool:
        if ss.get("f_types") and it.type not in ss.f_types:
            return False
        split = ss.get("f_split", "Tất cả")
        if split != "Tất cả" and it.split != split:
            return False
        wanted = STATUS_FILTERS[ss.get("f_status", next(iter(STATUS_FILTERS)))]
        if not wanted:
            return True
        if "edited" in wanted:
            return store.is_edited(it.id)
        return store.status(it.id) in wanted

    visible = [it.id for it in store.items if matches(it)]
    refiltered = ss.pop("refilter", False)
    if ss.cur not in order or (refiltered and visible and ss.cur not in visible):
        ss.cur = visible[0] if visible else (store.items[0].id if store.items else None)

    def neighbour_id(step: int) -> str | None:
        here = order.get(ss.cur, -1)
        seq = visible if step > 0 else list(reversed(visible))
        return next((i for i in seq if (order[i] - here) * step > 0), None)

    def after_current() -> str | None:
        """Where to go once the current item leaves the queue."""
        return neighbour_id(+1) or neighbour_id(-1)

    # ----- top bar ------------------------------------------------------------
    stats = store.stats()
    total = max(stats["total"], 1)
    st.progress(
        stats["verified"] / total,
        text=f"Tiến độ: đã duyệt {stats['verified']}/{stats['total']} câu",
    )
    m = st.columns([1, 1, 1, 1, 1, 2.2])
    m[0].metric("Đã duyệt", stats["verified"])
    m[1].metric("Đã sửa", stats["edited"])
    m[2].metric("Đã bỏ", stats["dropped"])
    m[3].metric("Còn lại", stats["remaining"])
    m[4].metric("Trong đó để sau", stats["deferred"])
    with m[5]:
        last = store.last_action
        if st.button(
            f"↶ Hoàn tác: {last}" if last else "↶ Hoàn tác",
            disabled=last is None,
            width="stretch",
            key="undo",
        ):
            try:
                label = store.undo()
                flash("success", f"Đã hoàn tác: {label}")
                undone = next((w for w in label.split() if w in order), None)
                if undone:
                    ss.cur = undone
            except ReviewError as e:
                flash("error", " ".join(e.messages))
            ss.rev += 1
            st.rerun()

    def refilter() -> None:
        ss.refilter = True
        ss.rev += 1

    f = st.columns([3, 1.3, 2.4, 2])
    f[0].multiselect(
        "Lọc theo type",
        list(ds.TYPES),
        key="f_types",
        placeholder="Tất cả các type",
        on_change=refilter,
    )
    f[1].selectbox("Split", ["Tất cả", *ds.SPLITS], key="f_split", on_change=refilter)
    f[2].selectbox("Trạng thái", list(STATUS_FILTERS), key="f_status", on_change=refilter)
    ids = [it.id for it in store.items]

    jump_key = f"jump_{ss.rev}"

    def jump() -> None:
        if ss.get(jump_key):
            ss.cur = ss[jump_key]
            ss.rev += 1

    f[3].selectbox(
        "Nhảy đến id",
        ids,
        index=ids.index(ss.cur) if ss.cur in ids else None,
        key=jump_key,
        on_change=jump,
        placeholder="Gõ id, ví dụ mul-01",
    )

    for kind, text in ss.flash:
        getattr(st, kind)(text)
    ss.flash = []

    if ss.cur is None:
        st.info("Tập dữ liệu không còn câu nào.")
        return
    item = store.get(ss.cur)
    status = store.status(item.id)
    rev = ss.rev
    pos = visible.index(item.id) + 1 if item.id in visible else None
    where = f"câu {pos}/{len(visible)} trong bộ lọc" if pos else "ngoài bộ lọc hiện tại"
    if not visible:
        st.info("Không còn câu nào khớp bộ lọc. Đổi bộ lọc hoặc nhảy đến một id.")

    # ----- pending type change (refusal -> answerable needs a first gold clause) --
    pending = ss.setdefault("pending_type", {})  # id -> (new type, other unsaved changes)
    pending_type, pending_changes = pending.get(item.id, (None, {}))

    def lines(text: str) -> list[str]:
        return [ln.strip() for ln in text.splitlines() if ln.strip()]

    def points_editor(it) -> None:
        """Required / optional points of a v2 item: shown, and editable one per line."""
        st.markdown(
            "**Ý bắt buộc**: thiếu ý này người hỏi có thể hiểu sai quyền lợi hoặc nghĩa vụ. "
            "**Ý không bắt buộc**: đúng và liên quan, thiếu không sao (nếu nêu thì phải đúng)."
        )
        for title, pts, cls in (
            ("Ý bắt buộc", it.required_points, "gold"),
            ("Ý không bắt buộc", it.optional_points, "acc"),
        ):
            body = "".join(f"<p>{n}. {html.escape(x)}</p>" for n, x in enumerate(pts, 1))
            st.markdown(
                f'<div class="clause {cls}"><div class="cid">{title} ({len(pts)})</div>'
                f"{body or '<p>(không có)</p>'}</div>",
                unsafe_allow_html=True,
            )
        st.text_area(
            "Sửa ý bắt buộc (mỗi dòng một ý)",
            "\n".join(it.required_points),
            key=f"e_required_points_{it.id}_{rev}",
            height=140,
        )
        st.text_area(
            "Sửa ý không bắt buộc (mỗi dòng một ý)",
            "\n".join(it.optional_points),
            key=f"e_optional_points_{it.id}_{rev}",
            height=90,
        )
        st.caption("Chuyển một ý giữa hai ô bằng cách cắt/dán dòng đó, rồi bấm “Lưu sửa”.")

    left, right = st.columns([5, 6], gap="large")

    # ----- left: question ---------------------------------------------------------
    with left:
        type_cls = "badge refuse" if item.type in ds.REFUSAL else "badge"
        status_cls = "badge ok" if status == VERIFIED else "badge"
        badges = [
            f'<span class="badge">{html.escape(item.id)}</span>',
            f'<span class="{type_cls}">{html.escape(TYPE_LABELS[item.type])}</span>',
            f'<span class="badge">split: {html.escape(item.split or "-")}</span>',
            f'<span class="{status_cls}">{STATUS_LABELS[status]}</span>',
        ]
        if store.is_edited(item.id):
            badges.append('<span class="badge edit">đã sửa so với bản nháp</span>')
        st.markdown(" ".join(badges), unsafe_allow_html=True)
        st.caption(where)
        st.markdown(f'<div class="qbox">{html.escape(item.question)}</div>', unsafe_allow_html=True)
        if item.notes:
            st.markdown(f"**Ghi chú:** {html.escape(item.notes)}")

        shown_key = f"ans_{item.id}"
        showing = ss.get(shown_key, False)
        if st.button(
            "Ẩn đáp án" if showing else "Hiện đáp án",
            key=f"toggle_{item.id}_{rev}",
            width="stretch",
        ):
            ss[shown_key] = not showing
            st.rerun()
        if showing:
            st.markdown(
                f'<div class="answer"><b>Đáp án mẫu:</b> {html.escape(item.reference_answer)}'
                "</div>",
                unsafe_allow_html=True,
            )
            if item.schema == 2:
                points_editor(item)
            named = store.named_refs(item)
            if named:
                st.markdown("**Đáp án mẫu còn nhắc (không thuộc gold/chấp nhận):**")
                for r, found in named:
                    if not found:
                        st.markdown(f"- {r}: **không tồn tại trong Bộ luật**")
                    elif r.clause is None:
                        st.markdown(f"- {r}: gồm {', '.join(c.chunk_id for c in found)}")
                    else:
                        st.markdown(f"- {r} ({found[0].chunk_id}): {short(found[0].content)}")

        with st.expander("Sửa câu hỏi, đáp án mẫu, type, ghi chú", expanded=False):
            st.text_area("Câu hỏi", item.question, key=f"e_q_{item.id}_{rev}", height=100)
            if showing:
                st.text_area(
                    "Đáp án mẫu", item.reference_answer, key=f"e_r_{item.id}_{rev}", height=160
                )
            else:
                st.caption("Bấm “Hiện đáp án” để sửa đáp án mẫu.")
            st.selectbox(
                "Type",
                list(ds.TYPES),
                index=list(ds.TYPES).index(item.type),
                format_func=TYPE_LABELS.get,
                key=f"e_t_{item.id}_{rev}",
            )
            new_t = ss[f"e_t_{item.id}_{rev}"]
            if new_t in ds.REFUSAL and (item.gold_chunks or item.acceptable_chunks):
                st.checkbox(
                    f"Đồng ý xóa {len(item.gold_chunks)} khoản gold và "
                    f"{len(item.acceptable_chunks)} khoản chấp nhận khi đổi sang {new_t}",
                    key=f"e_ok_{item.id}_{rev}",
                )
            st.text_area("Ghi chú", item.notes, key=f"e_n_{item.id}_{rev}", height=80)
            st.caption(f"Split giữ nguyên: {item.split}. Lưu bằng nút “Lưu sửa” ở cuối trang.")

    # ----- right: clauses ---------------------------------------------------------
    def chunk_button(where_: str, label: str, cid: str, op: str, field: str, **kw) -> None:
        def go() -> None:
            if op == "add" and pending_type and field == "gold_chunks":
                if run(
                    lambda: store.change_type(item.id, pending_type, gold=[cid], **pending_changes),
                    f"Đã đổi type sang {pending_type}, gold: {cid}.",
                ):
                    pending.pop(item.id, None)
                return
            fn = store.add_chunk if op == "add" else store.remove_chunk
            word = "Đã thêm" if op == "add" else "Đã xóa"
            target = "gold" if field == "gold_chunks" else "khoản chấp nhận"
            run(lambda: fn(item.id, field, cid), f"{word} {cid} ({target}).")

        st.button(
            label,
            key=f"{where_}_{op}_{field}_{cid}_{rev}",
            on_click=go,
            width="stretch",
            **kw,
        )

    def add_buttons(where_: str, cid: str) -> None:
        in_gold, in_acc = cid in item.gold_chunks, cid in item.acceptable_chunks
        blocked = item.type in ds.REFUSAL and not pending_type
        tip = "Câu loại từ chối không có khoản gold/chấp nhận." if blocked else None
        a, b = st.columns(2)
        with a:
            chunk_button(
                where_,
                "✓ đang là gold" if in_gold else "+ Thêm vào gold",
                cid,
                "add",
                "gold_chunks",
                disabled=in_gold or in_acc or blocked,
                help=tip,
            )
        with b:
            chunk_button(
                where_,
                "✓ đang là chấp nhận" if in_acc else "+ Thêm vào chấp nhận",
                cid,
                "add",
                "acceptable_chunks",
                disabled=in_gold or in_acc or item.type in ds.REFUSAL,
                help=tip,
            )

    with right:
        if pending_type:
            st.warning(
                f"Đang đổi type sang {pending_type}: tìm khoản bên dưới và bấm "
                "“+ Thêm vào gold” để hoàn tất."
            )
            if st.button("Hủy đổi type", key=f"cancel_pt_{rev}"):
                pending.pop(item.id, None)
                st.rerun()
        if item.type in ds.REFUSAL:
            st.info(
                f"Câu loại {item.type}: hệ thống phải từ chối, nên không có khoản gold "
                "hay khoản chấp nhận."
            )
        if item.gold_chunks:
            st.markdown(f"#### Khoản gold ({len(item.gold_chunks)}): bắt buộc phải có")
        for cid in item.gold_chunks:
            c = store.by_id.get(cid)
            if c is None:
                st.error(f"{cid}: không tồn tại trong Bộ luật")
                continue
            st.markdown(clause_html(c, "gold", "GOLD"), unsafe_allow_html=True)
            chunk_button("g", f"Xóa {cid} khỏi gold", cid, "remove", "gold_chunks")
        if item.acceptable_chunks:
            st.markdown(
                f"#### Khoản chấp nhận ({len(item.acceptable_chunks)}): đúng, không bắt buộc"
            )
        for cid in item.acceptable_chunks:
            c = store.by_id.get(cid)
            if c is None:
                st.error(f"{cid}: không tồn tại trong Bộ luật")
                continue
            st.markdown(clause_html(c, "acc", "CHẤP NHẬN"), unsafe_allow_html=True)
            chunk_button("a", f"Xóa {cid} khỏi khoản chấp nhận", cid, "remove", "acceptable_chunks")

        nb = store.neighbours(item.gold_chunks + item.acceptable_chunks)
        if nb:
            with st.expander(f"Khoản lân cận ({len(nb)})", expanded=False):
                for c in nb:
                    st.markdown(clause_html(c, "plain"), unsafe_allow_html=True)
                    add_buttons("nb", c.chunk_id)

        st.markdown("#### Tìm khoản")
        query = st.text_input(
            "Số Điều (ví dụ 35 hoặc Điều 35) hoặc từ khóa (gõ có dấu hay không dấu đều được)",
            key=f"search_{item.id}",
        )
        if query.strip():
            found = store.find(query)
            if not found:
                st.caption(f"Không tìm thấy khoản nào cho “{query}”.")
            else:
                more = f", hiện {SEARCH_LIMIT} khoản đầu" if len(found) > SEARCH_LIMIT else ""
                st.caption(f"{len(found)} khoản{more}.")
                for c in found[:SEARCH_LIMIT]:
                    kind = (
                        "gold"
                        if c.chunk_id in item.gold_chunks
                        else "acc"
                        if c.chunk_id in item.acceptable_chunks
                        else "plain"
                    )
                    st.markdown(clause_html(c, kind), unsafe_allow_html=True)
                    add_buttons("s", c.chunk_id)

    # ----- bottom: actions --------------------------------------------------------
    st.divider()
    st.text_input(
        "Lý do bỏ câu (bắt buộc khi bấm “Bỏ”)",
        key=f"drop_reason_{item.id}_{rev}",
        placeholder="ví dụ: trùng câu khác, đáp án không rút ra được từ luật…",
    )

    def edits() -> dict:
        out = {
            "question": ss.get(f"e_q_{item.id}_{rev}", item.question),
            "notes": ss.get(f"e_n_{item.id}_{rev}", item.notes),
            "reference_answer": ss.get(f"e_r_{item.id}_{rev}", item.reference_answer),
            "type": ss.get(f"e_t_{item.id}_{rev}", item.type),
        }
        changed = {k: v for k, v in out.items() if v.strip() != getattr(item, k)}
        if item.schema == 2:
            for f in ("required_points", "optional_points"):
                raw = ss.get(f"e_{f}_{item.id}_{rev}")
                if raw is not None:
                    pts = lines(raw)
                    if pts != getattr(item, f):
                        changed[f] = pts
        return changed

    def do_accept() -> None:
        if edits():
            flash("error", "Có chỗ sửa chưa lưu: bấm “Lưu sửa” trước, rồi mới duyệt.")
            return
        run(lambda: store.accept(item.id), f"Đã duyệt {item.id}.", after_current())

    def do_save() -> None:
        changes = edits()
        if not changes:
            flash("info", "Không có thay đổi nào để lưu.")
            return
        new_t = changes.pop("type", None)
        if new_t is None:
            run(lambda: store.update(item.id, **changes), f"Đã lưu sửa {item.id}.")
            return
        clears = new_t in ds.REFUSAL and (item.gold_chunks or item.acceptable_chunks)
        if clears and not ss.get(f"e_ok_{item.id}_{rev}"):
            flash("error", "Đánh dấu ô “Đồng ý xóa … khoản” trước khi đổi sang loại từ chối.")
            return
        if new_t in ds.ANSWERABLE and not item.gold_chunks:
            pending[item.id] = (new_t, changes)
            flash("warning", f"Chọn ít nhất một khoản gold để đổi sang {new_t}.")
            ss.rev += 1
            return
        run(
            lambda: store.change_type(item.id, new_t, **changes),
            f"Đã lưu sửa {item.id}; type: {new_t}, split giữ nguyên: {item.split}.",
        )

    def do_drop() -> None:
        reason = ss.get(f"drop_reason_{item.id}_{rev}", "")
        run(lambda: store.drop(item.id, reason), f"Đã bỏ {item.id}.", after_current())

    def do_defer() -> None:
        run(lambda: store.defer(item.id), f"Để sau: {item.id}.", after_current())

    def go(step: int) -> None:
        target = neighbour_id(step)
        if target is None:
            flash("info", "Đã ở câu cuối." if step > 0 else "Đã ở câu đầu.")
            return
        ss.cur = target
        ss.rev += 1

    bottom = st.container(key="bottom")
    b = bottom.columns(6)
    b[0].button("✔ Duyệt", type="primary", on_click=do_accept, width="stretch")
    b[1].button("💾 Lưu sửa", on_click=do_save, width="stretch")
    b[2].button("✖ Bỏ", on_click=do_drop, width="stretch")
    b[3].button("⏸ Để sau", on_click=do_defer, width="stretch")
    b[4].button("← Câu trước", on_click=go, args=(-1,), width="stretch")
    b[5].button("Câu sau →", on_click=go, args=(+1,), width="stretch")
    st.caption(
        f"Mỗi thao tác được lưu ngay vào {path.name} (ghi atomic). Tiến độ duyệt: "
        f"{store.meta_path.name}. Chỉ nút “Duyệt” đánh dấu verified."
    )


if __name__ == "__main__":
    from streamlit import runtime

    if runtime.exists():
        render()
    else:
        sys.exit(launch())
