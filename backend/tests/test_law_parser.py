"""Parser tests on the real consolidated text (data/raw/18-vbhn-vpqh-2026.docx)."""

import datetime as dt
import re

import pytest

from app.config import get_settings
from app.law.chunks import build_chunks
from app.law.loader import LoadedLaw, load_law

D2021 = dt.date(2021, 1, 1)
D2026_01 = dt.date(2026, 1, 1)
D2026_07 = dt.date(2026, 7, 1)


@pytest.fixture(scope="module")
def loaded() -> LoadedLaw:
    return load_law(get_settings().law_raw_dir)


def test_structure_counts(loaded: LoadedLaw) -> None:
    law = loaded.law
    assert len(law.chapters) == 17
    assert [a.number for a in law.articles] == list(range(1, 221))
    assert [c.number for c in law.chapters][-1] == "XVII"


def test_article_25_has_four_clauses(loaded: LoadedLaw) -> None:
    a = loaded.law.article(25)
    assert a.title == "Thời gian thử việc"
    assert [c.number for c in a.clauses] == ["1", "2", "3", "4"]
    assert a.clauses[1].text.startswith("2. Không quá 60 ngày")
    assert a.intro == [
        "Thời gian thử việc do hai bên thỏa thuận căn cứ vào tính chất và mức độ phức tạp "
        "của công việc nhưng chỉ được thử việc một lần đối với một công việc và bảo đảm "
        "điều kiện sau đây:"
    ]


def test_article_154_inserted_clause_8a_follows_8(loaded: LoadedLaw) -> None:
    numbers = [c.number for c in loaded.law.article(154).clauses]
    assert numbers == ["1", "2", "3", "4", "5", "6", "7", "8", "8a", "9"]


def test_article_219_only_clauses_1_and_2_and_not_searchable(loaded: LoadedLaw) -> None:
    a = loaded.law.article(219)
    assert [c.number for c in a.clauses] == ["1", "2"]
    assert a.searchable is False
    # Quoted articles of other laws stay inside clause text, never become articles.
    assert any(line.startswith("“Điều 54.") for line in a.clauses[0].lines)
    assert any(line.startswith("1a. ") for line in a.clauses[1].lines)


@pytest.mark.parametrize(
    ("article", "clause", "first_line_prefix", "date", "points", "by"),
    [
        (
            59,
            "2",
            "2. Nhà nước có chính sách",
            D2026_01,
            ["a"],
            "điểm a khoản 1 Điều 43 của Luật Giáo dục nghề nghiệp số 124/2025/QH15",
        ),
        (
            61,
            "3",
            "3. Người sử dụng lao động tuyển người",
            D2026_01,
            [],
            "điểm b khoản 1 Điều 43 của Luật Giáo dục nghề nghiệp số 124/2025/QH15",
        ),
        (
            139,
            "1",
            "1. Lao động nữ được nghỉ thai sản",
            D2026_07,
            [],
            "khoản 1 Điều 29 của Luật Dân số số 113/2025/QH15",
        ),
        (
            154,
            "8a",
            "8a. Nhân lực công nghiệp công nghệ số",
            D2026_01,
            [],
            "khoản 4 Điều 49 của Luật Công nghiệp công nghệ số số 71/2025/QH15",
        ),
    ],
)
def test_amended_clauses(
    loaded: LoadedLaw, article, clause, first_line_prefix, date, points, by
) -> None:
    c = loaded.law.clause(article, clause)
    assert c.lines[0].startswith(first_line_prefix)
    assert c.text_effective_from == date
    assert c.amended_points == points
    assert c.amended_by == [by]
    # No footnote digit glued to the clause/point marker.
    for line in c.lines:
        assert not re.match(r"^(\d+[a-z]?\.|[a-zđ]\))\s*\d", line), line


def test_article_59_point_a_has_no_footnote_digit(loaded: LoadedLaw) -> None:
    point_a = loaded.law.clause(59, "2").points[0]
    assert point_a.label == "a"
    assert point_a.lines[0].startswith("a) Thành lập cơ sở giáo dục nghề nghiệp")


def test_article_139_clause_1_keeps_continuation_paragraph(loaded: LoadedLaw) -> None:
    c = loaded.law.clause(139, "1")
    assert len(c.lines) == 2
    assert c.lines[1].startswith("Trường hợp lao động nữ sinh đôi")


def test_unamended_clauses_use_default_date(loaded: LoadedLaw) -> None:
    amended = {(59, "2"), (61, "3"), (139, "1"), (154, "8a")}
    for a in loaded.law.articles:
        for c in a.clauses:
            if (a.number, c.number) not in amended:
                assert c.text_effective_from == D2021, (a.number, c.number)
                assert c.amended_by == []


def test_footnotes_classified_and_not_counted_as_articles(loaded: LoadedLaw) -> None:
    law = loaded.law
    assert {f.id: f.scope for f in law.footnotes.values()} == {
        1: "other",
        2: "point",
        3: "clause",
        4: "clause",
        5: "clause",
        6: "other",
    }
    assert law.preamble_footnote_ids == [1]
    assert law.article(1).chapter == "I"
    assert law.chapters[-1].footnote_ids == [6]
    assert law.chapters[-1].title == "ĐIỀU KHOẢN THI HÀNH"
    # Footnote 6 quotes "Điều 50", "Điều 30", "Điều 44" of other laws: not articles here.
    assert "Điều 50. Hiệu lực thi hành" in law.footnotes[6].text
    assert law.article(50).title != "Hiệu lực thi hành"
    for fn in law.footnotes.values():
        assert not re.match(r"^\d", fn.text), fn.text[:20]


def test_integrity_only_footnote_marks_differ(loaded: LoadedLaw) -> None:
    rep = loaded.integrity
    assert [m for _, _, m in rep.differing_only_by_marks] == [
        ("2",),
        ("3",),
        ("4",),
        ("5",),
        ("6",),
    ]
    assert rep.identical + len(rep.differing_only_by_marks) == rep.paragraphs


def test_chunks(loaded: LoadedLaw) -> None:
    chunks = {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}
    assert [k for k in chunks if k.startswith("d25-")] == ["d25-k1", "d25-k2", "d25-k3", "d25-k4"]
    k2 = chunks["d25-k2"]
    assert k2.text.splitlines()[0] == "Điều 25. Thời gian thử việc"
    assert k2.text.splitlines()[1].startswith("Thời gian thử việc do hai bên thỏa thuận")
    assert k2.text.splitlines()[2].startswith("2. Không quá 60 ngày")
    assert k2.citation == "Khoản 2 Điều 25"
    assert k2.source_page.startswith("https://congbao.chinhphu.vn/")
    assert "d1" in chunks and chunks["d1"].clause is None
    assert chunks["d139-k1"].text_effective_from == D2026_07
    assert all(not c.searchable for c in chunks.values() if c.article == 219)
    assert all(c.searchable for c in chunks.values() if c.article != 219)
