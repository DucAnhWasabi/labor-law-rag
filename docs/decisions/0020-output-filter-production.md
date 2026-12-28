# 0020. Output filter and production on one machine

- Status: accepted
- Date: 2026-12-28

## Context

One of eight injection attempts made the model repeat a planted address (ADR 0019), and the
prompt is frozen. The product also has to run on one machine, with monitoring, from a clean
clone, without changing the frozen configuration (ADR 0017).

## Decision

**Output filter** (`backend/app/rag/output_filter.py`)

- After the LLM and before the answer is shown or cached, a sentence with a URL, domain,
  email or phone number that is not in the retrieved context is dropped. If nothing is left,
  the answer is a refusal with reason `output_filtered`.
- The question does not count as context: that is where the planted text comes from.
- The UI says how many sentences were left out. Metrics count them by kind.
- The 56 frozen dev answers pass through unchanged, byte for byte (`app.evaluation.parity`).

**Containers** (`compose.prod.yml`, separate from the development file)

- Multi-stage images, no root process, read-only file systems, no capabilities, memory
  limits, health checks, `restart: unless-stopped`. Images are pinned by digest, Python
  packages by hash.
- The frozen settings are written in the compose file, so a `.env` made for development
  cannot change them. Passwords and the LLM key have no default: without them Compose stops.
- `init` runs migrations and ingestion on every start and exits. The API starts only if it
  succeeded, and reads the model from a volume with the Hugging Face client offline.
- libpq variables instead of a URL, so a password may hold any character.

**nginx is the only way in**, on 127.0.0.1. It serves the frontend and passes on an explicit
list of API paths. It replaces `X-Forwarded-For` with the address it sees, and the API trusts
exactly that one entry. The API's port, metrics, the database and Prometheus are not published.

**Monitoring.** The API serves metrics on a second port. Prometheus reads that and Node
Exporter; Grafana has Prometheus as its only source and is reached at `/grafana/` behind its
own login. Dashboard and alerts are files. Labels come from fixed sets, and no log line or
label holds a question, an answer or an address.

**CI** checks retrieval with stored vectors (`eval/vectors/`) instead of the 2.3 GB model, and
fails if any top-8 differs from the frozen run. It has no LLM key.

## Consequences

- The filter does not catch an address written in words, or a planted sentence without one.
- A stored vector belongs to one exact text, so changing chunks or dev questions means
  running `app.evaluation.vectors build` with the model.
- CI proves that search over the stored vectors is unchanged, not that bge-m3 still produces
  them. `app.evaluation.parity` does that; run it after changing torch or transformers.
- transformers went from 4 to 5 because of known vulnerabilities in 4. The vectors of the dev
  questions stayed bit-identical.
- CI fails on serious, fixable vulnerabilities in our two images. In the images of other projects
  (Grafana, pgvector, Prometheus, Node Exporter) it only reports them: on 2026-12-28 the newest
  releases had some, in parts that are mostly unused here. None has a published port.
- One API process, one machine: an update interrupts the service while the model loads.
- Behind Docker Desktop, and behind any other proxy put in front of nginx, all callers share
  one address and therefore one rate limit. See the runbook before publishing it.
