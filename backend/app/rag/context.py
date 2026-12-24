"""LLM context: retrieved clauses grouped by Điều, with heading and câu dẫn once per Điều.

<dieu so="25" tieu_de="Điều 25. Thời gian thử việc" chuong="Chương III. ...">
<cau_dan>Thời gian thử việc do hai bên thỏa thuận ...</cau_dan>
<khoan id="d25-k1" trich_dan="Khoản 1 Điều 25" hieu_luc_tu="01/01/2021">
1. ...
</khoan>
</dieu>

Groups are ordered by their best-ranked clause; clauses inside a group by position
in the law. Each clause keeps its own chunk id, which is what the LLM must cite.
"""

from __future__ import annotations

from html import escape

from app.rag.retrieval import ScoredChunk
from app.rag.versioning import vn_date


def _attr(v: object) -> str:
    return escape(str(v), quote=True)


def group_by_article(hits: list[ScoredChunk]) -> list[list[ScoredChunk]]:
    groups: dict[int, list[ScoredChunk]] = {}
    for h in sorted(hits, key=lambda h: h.rank):
        groups.setdefault(h.chunk.article, []).append(h)
    return [sorted(g, key=lambda h: h.chunk.ordinal) for g in groups.values()]


def build_context(hits: list[ScoredChunk]) -> str:
    parts: list[str] = []
    for group in group_by_article(hits):
        first = group[0].chunk
        parts.append(
            f'<dieu so="{first.article}" tieu_de="{_attr(first.heading)}" '
            f'chuong="{_attr(f"Chương {first.chapter}. {first.chapter_title}")}">'
        )
        if first.intro:
            parts.append(f"<cau_dan>{first.intro}</cau_dan>")
        for h in group:
            c = h.chunk
            tag = "khoan" if c.clause else "noi_dung"
            parts.append(
                f'<{tag} id="{_attr(c.chunk_id)}" trich_dan="{_attr(c.citation)}" '
                f'hieu_luc_tu="{vn_date(c.text_effective_from)}">'
            )
            parts.append(c.content)
            parts.append(f"</{tag}>")
        parts.append("</dieu>")
    return "\n".join(parts)
