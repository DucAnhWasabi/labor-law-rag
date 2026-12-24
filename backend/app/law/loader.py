"""One-call entry point: verify the source file, parse it, run the integrity check."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from app.law.docx_reader import DocxSource
from app.law.integrity import IntegrityReport, check
from app.law.metadata import LawMetadata, load_metadata
from app.law.models import ParsedLaw
from app.law.parser import parse_items


class SourceError(ValueError):
    pass


@dataclass(frozen=True)
class LoadedLaw:
    meta: LawMetadata
    law: ParsedLaw
    integrity: IntegrityReport


def load_law(raw_dir: Path) -> LoadedLaw:
    meta = load_metadata(raw_dir)
    digest = hashlib.sha256(meta.path.read_bytes()).hexdigest()
    if digest != meta.sha256:
        raise SourceError(f"sha256 mismatch for {meta.path}: {digest} != {meta.sha256}")
    src = DocxSource(meta.path)
    if src.real_endnote_count():
        raise SourceError("Endnotes present; parser only handles footnotes")
    items = src.body()
    law = parse_items(items, src.footnotes(), default_effective_from=meta.default_effective_from)
    return LoadedLaw(meta=meta, law=law, integrity=check(law, items))
