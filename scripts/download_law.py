"""Download the consolidated Labor Code (Văn bản hợp nhất 18/VBHN-VPQH) into data/raw/.

Usage (from repo root):
    pip install -r scripts/requirements.txt
    python scripts/download_law.py            # skip if file exists and sha256 matches
    python scripts/download_law.py --force    # always re-download

Rules enforced:
- Only hosts under chinhphu.vn / cdnchinhphu.vn are contacted (checked after redirects too).
- TLS certificates are always verified (urllib default context).
- On any failure the script exits non-zero; it never fabricates content.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import re
import ssl
import sys
import tempfile
import unicodedata
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import certifi
import docx
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"
OUT_FILE = RAW_DIR / "18-vbhn-vpqh-2026.docx"
META_FILE = RAW_DIR / "metadata.yaml"

PAGE_URL = "https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-18-vbhn-vpqh-468971.htm"
# Registrable domains we accept. cdnchinhphu.vn is the government CDN that the
# official congbao.chinhphu.vn page links to for downloads (approved explicitly).
ALLOWED_DOMAINS = ("chinhphu.vn", "cdnchinhphu.vn")
USER_AGENT = "labor-law-rag-downloader/0.1"
# Full certificate + hostname verification against Mozilla's CA bundle (certifi).
# Needed because the CDN chains to GlobalSign Root R46, which a Windows machine's
# pre-loaded root store may lack (Python does not trigger Windows root auto-update).
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
TIMEOUT_S = 60

METADATA_STATIC = {
    "title": "Bộ luật Lao động (Văn bản hợp nhất)",
    "document_number": "45/2019/QH14",
    "consolidated_number": "18/VBHN-VPQH",
    "consolidated_date": dt.date(2026, 2, 12),
    "default_effective_from": dt.date(2021, 1, 1),
    "effective_to": None,
    # Last date this consolidated text is known to be complete (later amendments,
    # e.g. Luật 52/2026/QH16, are not included).
    "coverage_until": dt.date(2027, 2, 28),
    # Amending laws known to exist but not consolidated into this text.
    "not_included": ["Luật 52/2026/QH16"],
}

DOC_NUMBER_RE = re.compile(r"\b18\s*/\s*VBHN-VPQH\b")
ARTICLE_RE = re.compile(r"^Điều\s+(\d+)\.")
SECTION_RE = re.compile(r"^(Chương|Mục)\s+[IVXLCDM\d]+\b")


class DownloadError(RuntimeError):
    pass


def host_allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(
        host == d or host.endswith("." + d) for d in ALLOWED_DOMAINS
    )


def fetch(url: str) -> tuple[bytes, str]:
    """GET `url`, enforcing the domain allow-list on the request and the final URL."""
    if not host_allowed(url):
        raise DownloadError(f"Refusing non-allowed URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=SSL_CONTEXT) as resp:
        final_url = resp.geturl()
        if not host_allowed(final_url):
            raise DownloadError(f"Redirected to non-allowed URL: {final_url}")
        if resp.status != 200:
            raise DownloadError(f"HTTP {resp.status} for {url}")
        return resp.read(), final_url


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def find_docx_link(page_html: str, base_url: str) -> str:
    parser = _LinkParser()
    parser.feed(page_html)
    candidates = [
        urljoin(base_url, html.unescape(h))
        for h in parser.links
        if re.search(r"\.docx($|[?&#])", html.unescape(h), re.IGNORECASE)
    ]
    candidates = [c for c in candidates if host_allowed(c)]
    if not candidates:
        raise DownloadError("No .docx download link on an allowed domain found on the page")
    if len(set(candidates)) > 1:
        raise DownloadError(f"Ambiguous .docx links: {sorted(set(candidates))}")
    return candidates[0]


def normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\xa0", " ").strip()


def read_paragraphs(path: Path) -> list[str]:
    document = docx.Document(str(path))
    return [p for p in (normalize(par.text) for par in document.paragraphs) if p]


def verify(path: Path) -> list[str]:
    """Raise DownloadError unless `path` is the expected .docx. Returns its paragraphs."""
    head = path.read_bytes()[:512]
    if not head.startswith(b"PK"):
        snippet = head.decode("utf-8", "replace").lower()
        kind = "HTML" if "<html" in snippet or "<!doctype" in snippet else "non-zip"
        raise DownloadError(f"Downloaded file is {kind}, not a .docx")
    try:
        paragraphs = read_paragraphs(path)
    except Exception as exc:  # python-docx raises several types
        raise DownloadError(f"python-docx cannot open file: {exc}") from exc

    # The number sits in the signature table and is written "Số: 18 /VBHN-VPQH".
    document = docx.Document(str(path))
    table_text = [
        normalize(cell.text) for t in document.tables for row in t.rows for cell in row.cells
    ]
    full_text = "\n".join(paragraphs + table_text)
    if not DOC_NUMBER_RE.search(full_text):
        raise DownloadError("Document number '18/VBHN-VPQH' not found in text")
    numbers = {int(m.group(1)) for p in paragraphs if (m := ARTICLE_RE.match(p))}
    for required in (1, 220):
        if required not in numbers:
            raise DownloadError(f"'Điều {required}.' not found in text")
    return paragraphs


def extract_article(paragraphs: list[str], number: int) -> str:
    """Return the verbatim paragraphs of one article (heading up to the next heading)."""
    out: list[str] = []
    inside = False
    for p in paragraphs:
        m = ARTICLE_RE.match(p)
        if inside and (m or SECTION_RE.match(p)):
            break
        if m and int(m.group(1)) == number:
            inside = True
        if inside:
            out.append(p)
    return "\n".join(out)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_metadata() -> dict | None:
    if not META_FILE.exists():
        return None
    return yaml.safe_load(META_FILE.read_text(encoding="utf-8"))


def write_metadata(source_url: str, sha256: str, downloaded_at: str) -> dict:
    meta = {
        "file": OUT_FILE.name,
        **METADATA_STATIC,
        "source_url": source_url,
        "source_page": PAGE_URL,
        "downloaded_at": downloaded_at,
        "sha256": sha256,
    }
    META_FILE.write_text(
        yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return meta


def download() -> dict:
    page_bytes, page_final = fetch(PAGE_URL)
    docx_url = find_docx_link(page_bytes.decode("utf-8", "replace"), page_final)
    print(f"Found .docx link: {docx_url}")

    data, final_url = fetch(docx_url)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=RAW_DIR, suffix=".part", delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        verify(tmp_path)
        tmp_path.replace(OUT_FILE)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    now = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    return write_metadata(final_url, sha256_of(OUT_FILE), now)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="re-download even if up to date")
    args = ap.parse_args()

    try:
        meta = load_metadata()
        if (
            not args.force
            and OUT_FILE.exists()
            and meta
            and meta.get("sha256") == sha256_of(OUT_FILE)
        ):
            print("File exists and sha256 matches metadata; skipping download.")
        else:
            meta = download()
        paragraphs = verify(OUT_FILE)
    except (DownloadError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print(
            "Download failed. Please download the .docx manually into data/raw/.", file=sys.stderr
        )
        return 1

    print(f"URL:     {meta['source_url']}")
    print(f"Size:    {OUT_FILE.stat().st_size:,} bytes")
    print(f"SHA-256: {meta['sha256']}")
    for n in (1, 25, 220):
        print(f"\n===== Điều {n} =====")
        print(extract_article(paragraphs, n) or "(not found)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
