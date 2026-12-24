"""Low-level reading of document.xml / footnotes.xml.

The consolidated text marks each footnote twice: a hand-typed superscript run with
the number, immediately followed by the real <w:footnoteReference/>. Both are removed
from the clean text; the hand-typed string is kept so the integrity check can prove
that nothing else was dropped.
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from app.law.models import Paragraph

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}


def _q(tag: str) -> str:
    return f"{{{W}}}{tag}"


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


_LEADING_MARKER_NO_SPACE = re.compile(r"^(\d+[a-z]?\.|[a-zđ]\))(?=\S)")


def _fix_marker_spacing(text: str) -> str:
    # "a)Thành lập" -> "a) Thành lập" after a footnote mark between them was removed.
    return _LEADING_MARKER_NO_SPACE.sub(r"\1 ", text)


def _is_superscript(run: etree._Element) -> bool:
    va = run.find("w:rPr/w:vertAlign", NS)
    return va is not None and va.get(_q("val")) == "superscript"


def _has(run: etree._Element, tag: str) -> bool:
    return run.find(f"w:{tag}", NS) is not None


def _run_text(run: etree._Element) -> str:
    out = []
    for node in run:
        name = etree.QName(node).localname
        if name == "t":
            out.append(node.text or "")
        elif name in ("tab", "br", "cr"):
            out.append(" ")
    return "".join(out)


@dataclass(frozen=True)
class _ReadResult:
    text: str
    raw_text: str
    footnote_ids: tuple[int, ...]
    removed_marks: tuple[str, ...]


def _read_paragraph(p: etree._Element, ref_tag: str) -> _ReadResult:
    runs = list(p.iter(_q("r")))
    clean: list[str] = []
    # Independent of the run logic below: every w:t in document order.
    raw = [t.text or "" for t in p.iter(_q("t"))]
    ids: list[int] = []
    marks: list[str] = []
    for i, run in enumerate(runs):
        ref = run.find(f"w:{ref_tag}", NS)
        if ref is not None:
            if ref_tag != "footnoteRef":
                ids.append(int(ref.get(_q("id"))))
            continue
        text = _run_text(run)
        nxt = runs[i + 1] if i + 1 < len(runs) else None
        if (
            text.strip().isdigit()
            and _is_superscript(run)
            and nxt is not None
            and _has(nxt, ref_tag)
        ):
            marks.append(text.strip())
            continue
        clean.append(text)
    return _ReadResult(
        text=_fix_marker_spacing(normalize("".join(clean))),
        raw_text=normalize("".join(raw)),
        footnote_ids=tuple(ids),
        removed_marks=tuple(marks),
    )


@dataclass(frozen=True)
class BodyItem:
    """A top-level body element: a paragraph, or a table (kind="table")."""

    kind: str  # "p" | "table"
    paragraph: Paragraph | None = None
    table_text: str = ""


@dataclass(frozen=True)
class RawFootnote:
    id: int
    text: str


class DocxSource:
    def __init__(self, path: Path) -> None:
        self.path = path
        with zipfile.ZipFile(path) as z:
            self._document = etree.fromstring(z.read("word/document.xml"))
            names = set(z.namelist())
            self._footnotes = (
                etree.fromstring(z.read("word/footnotes.xml"))
                if "word/footnotes.xml" in names
                else None
            )
            self._endnotes = (
                etree.fromstring(z.read("word/endnotes.xml"))
                if "word/endnotes.xml" in names
                else None
            )

    def body(self) -> list[BodyItem]:
        body = self._document.find("w:body", NS)
        items: list[BodyItem] = []
        p_index = 0
        for el in body:
            name = etree.QName(el).localname
            if name == "p":
                r = _read_paragraph(el, "footnoteReference")
                items.append(
                    BodyItem(
                        kind="p",
                        paragraph=Paragraph(
                            index=p_index,
                            raw_text=r.raw_text,
                            text=r.text,
                            footnote_ids=r.footnote_ids,
                            removed_marks=r.removed_marks,
                        ),
                    )
                )
                p_index += 1
            elif name == "tbl":
                text = " | ".join(
                    normalize("".join(t.text or "" for t in p.iter(_q("t"))))
                    for p in el.iter(_q("p"))
                )
                items.append(BodyItem(kind="table", table_text=text))
        return items

    def footnotes(self) -> list[RawFootnote]:
        if self._footnotes is None:
            return []
        out = []
        for fn in self._footnotes.findall("w:footnote", NS):
            if fn.get(_q("type")) in ("separator", "continuationSeparator", "continuationNotice"):
                continue
            fid = int(fn.get(_q("id")))
            parts = [_read_paragraph(p, "footnoteRef").text for p in fn.findall(".//w:p", NS)]
            text = normalize(" ".join(parts))
            # The hand-typed number sometimes follows <w:footnoteRef/> as plain text
            # ("2 Điểm này ..."); strip it only when it equals this footnote's id.
            text = re.sub(rf"^{fid}(?=\s)", "", text).strip()
            out.append(RawFootnote(id=fid, text=text))
        return out

    def real_endnote_count(self) -> int:
        if self._endnotes is None:
            return 0
        return sum(
            1
            for en in self._endnotes.findall("w:endnote", NS)
            if en.get(_q("type")) not in ("separator", "continuationSeparator")
        )
