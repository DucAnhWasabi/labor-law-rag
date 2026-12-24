"""Loading of data/raw/metadata.yaml."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class LawMetadata:
    file: str
    title: str
    document_number: str
    consolidated_number: str
    consolidated_date: dt.date
    default_effective_from: dt.date
    effective_to: dt.date | None
    coverage_until: dt.date
    not_included: tuple[str, ...]  # amending laws not consolidated into the text
    source_page: str
    sha256: str
    path: Path  # absolute path of the .docx


def load_metadata(raw_dir: Path) -> LawMetadata:
    data = yaml.safe_load((raw_dir / "metadata.yaml").read_text(encoding="utf-8"))
    return LawMetadata(
        file=data["file"],
        title=data["title"],
        document_number=data["document_number"],
        consolidated_number=data["consolidated_number"],
        consolidated_date=data["consolidated_date"],
        default_effective_from=data["default_effective_from"],
        effective_to=data["effective_to"],
        coverage_until=data["coverage_until"],
        not_included=tuple(data.get("not_included") or ()),
        source_page=data["source_page"],
        sha256=data["sha256"],
        path=raw_dir / data["file"],
    )
