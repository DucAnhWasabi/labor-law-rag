# data/

- `raw/` — legal source documents exactly as obtained (e.g. the Labor Code 2019,
  Law No. 45/2019/QH14, and guiding decrees). Record the source URL and retrieval date
  for each file.
- `processed/` — parsed and chunked output (by Chương/Mục/Điều/Khoản), produced by
  scripts, never edited by hand.

`processed/` is git-ignored. In `raw/`, only explicitly whitelisted files are
committed (see `.gitignore`): currently `18-vbhn-vpqh-2026.docx` (needed by CI to
re-run ingestion) and `metadata.yaml`. Its sha256 is recorded in `metadata.yaml`;
`scripts/download_law.py` re-verifies it.
