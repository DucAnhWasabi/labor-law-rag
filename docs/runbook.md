# Runbook: production on one machine

Everything runs from the repository root with Docker Compose 2.24 or later. Below, `dc` is short for:

```bash
alias dc='docker compose -f compose.prod.yml'
```

Another env file than `.env`: `export COMPOSE_ENV_FILES=/path/to/env` (the scripts honour it too).

## What runs

| Service | Role | Reachable from |
|---|---|---|
| nginx | frontend, API proxy, Grafana at `/grafana/` | `127.0.0.1:8088` only (`HTTP_PORT`) |
| api | the API, one process; metrics on port 9464 | nginx, Prometheus |
| init | migrations, model download, ingestion; exits | - |
| db | PostgreSQL 16 with pgvector | api, init |
| prometheus | metrics, kept 30 days or 1 GB | grafana |
| node-exporter | CPU, RAM and disk of the machine | prometheus |
| grafana | dashboard and alerts | nginx |

**On Docker Desktop, Node Exporter measures the Linux virtual machine that runs Docker, not
Windows or macOS.** The RAM and disk panels show what the virtual machine has. On a Linux
server they show the server.

## Start

1. `cp .env.example .env`, then set `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD` and
   `LLM_API_KEY`. Without any one of them Compose stops and names it.
2. `docker compose -f compose.prod.yml up -d --build --wait`
3. Open <http://localhost:8088>. Optional: `python infra/tests/check_stack.py` checks the
   stack from outside without an LLM call.

The first start downloads the embedding model (2.3 GB) and embeds the Code. `dc logs -f init`
shows progress; expect 15 to 20 minutes. Later starts reuse both.

Both passwords are applied only when their volume is first created. To change them later, set
the new value in `.env` and also:

```bash
dc exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB'     # then: \password
dc exec grafana grafana cli admin reset-admin-password NEW_PASSWORD
dc up -d --wait
```

## Stop

```bash
dc stop        # keeps containers and data
dc down        # removes containers, keeps data
```

`dc down --volumes` also deletes the database, the metrics and the model. Back up first.

After a reboot the services come back by themselves once Docker runs, unless they were stopped.

## Logs

```bash
dc ps -a                        # state and health of every service
dc logs --tail 100 -f api
dc logs --since 30m nginx       # time, method, path, status, bytes, seconds
```

Logs hold no question, answer or client address, and are limited to 5 files of 10 MB per service.

| Symptom | Look at |
|---|---|
| `api` does not start | `dc logs init`: a migration or the model download failed |
| "Hệ thống đang khởi động hoặc tạm dừng" in the UI | nginx runs but the API does not: `dc ps -a`, `dc logs api` |
| `SERVER_BUSY` | more questions at once than fit ([load test](load-test.md)) |
| `api` restarts, exit code 137 | out of memory: see the RAM figures below |

## Monitoring

`/grafana/`, user `admin`. The dashboard shows requests, errors, time per step, tokens, the
budget left, refusals, cache hits and what the output filter removed.

Nine alert rules are provisioned (`infra/grafana/provisioning/alerting/rules.yml`). **They show
in Grafana but notify nobody**: add a contact point and a notification policy in Grafana to
get mail or chat messages.

## Backup

```bash
scripts/backup.sh               # backups/laborlaw-<time>.dump and .sha256
```

It runs while the service is up. The file holds user feedback: keep it private, and copy it
off the machine. The scripts need bash (Git Bash on Windows). For a daily backup on Linux:

```cron
15 3 * * * cd /opt/labor-law-rag && scripts/backup.sh >> /var/log/laborlaw-backup.log 2>&1
```

Old files are not deleted automatically.

## Restore

```bash
scripts/restore.sh backups/FILE.dump             # is this backup good? changes nothing
scripts/restore.sh backups/FILE.dump --replace   # and then serve it
```

Both restore into a new, empty database and check it: number of chunks, and the top-8 of the
56 dev questions against the frozen run. `--replace` then stops the API, swaps the databases
by renaming and starts it again. The old one is kept, and the command to delete it is printed.

On a new machine, start the stack first, then restore with `--replace`.

## Update, and going back to an earlier version

Give every version its own image tag, and back up before updating:

```bash
scripts/backup.sh
git pull
export APP_VERSION=$(git rev-parse --short HEAD)      # or set it in .env
dc up -d --build --wait
dc restart prometheus grafana                         # reads changed monitoring files
```

To go back, check out the old commit and use its images, which are still on the machine:

```bash
git checkout OLD_COMMIT
export APP_VERSION=OLD_COMMIT_SHORT
dc up -d --wait
```

If the newer version added a migration, the old code does not know it and `init` fails with
"Can't locate revision". Then restore the backup made before the update with `--replace`.

`docker image ls labor-law-rag-api` lists the versions kept. Each API image is about 2 GB.

## Groq quota used up

There are two limits, and the user can still read every Article in both cases.

| Error code | Meaning | What to do |
|---|---|---|
| `DAILY_BUDGET_EXHAUSTED` | our own limit over 24 hours: 150,000 tokens or 80 calls | wait: it frees up hour by hour |
| `LLM_QUOTA_EXHAUSTED` | Groq refused: its daily quota is used up (free plan: 200,000 tokens, 100 calls) | wait; check whether something else uses the same key |
| `LLM_BUSY` | Groq's limit per minute (free plan: 8,000 tokens) | wait a minute; about 3 questions fit in one |

What was used, by hour:

```bash
dc exec db sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -c "SELECT * FROM llm_usage_hourly ORDER BY hour DESC LIMIT 24"'
```

With a paid Groq plan, raise `LLM_DAILY_TOKEN_BUDGET` and `LLM_DAILY_REQUEST_BUDGET` in `.env`
and run `dc up -d --wait`. **Do not switch to another model to get around the quota**: the
evaluation holds only for the frozen one (ADR 0017).

## Updating dependencies

`backend/requirements.lock` holds exact versions with hashes. It is written by uv inside the
base image, never by hand:

```bash
docker run --rm -v "$PWD/backend:/src" -w /src python:3.12.16-slim-trixie sh -c \
  'pip install -q uv==0.14.0 && uv pip compile pyproject.toml --extra embeddings \
   --torch-backend cpu --generate-hashes --no-annotate --emit-index-url -o requirements.lock'
```

This keeps the versions already in the file. Add `--upgrade-package NAME` to move one, or
`--upgrade` for all. The file must keep its `--extra-index-url https://download.pytorch.org/whl/cpu`
line, which uv does not write: put it back. In Git Bash, set `MSYS_NO_PATHCONV=1` first.

After changing torch, transformers or tokenizers, prove that the answers are still the frozen
ones: run `python -m app.evaluation.parity` (needs bge-m3 and the database, no LLM).

Base images are pinned by digest in `compose.prod.yml`, `backend/Dockerfile.prod`,
`infra/nginx/Dockerfile` and `.github/workflows/ci.yml`: change tag and digest together.
CI fails when a dependency or one of our images has a known serious vulnerability with a fix.

The images of other projects are at the newest release of their major version as of 2026-12-28:
PostgreSQL 16 with pgvector 0.8.7, Prometheus 3.17.0, Node Exporter 1.13.1, Grafana 13.4.1
(pgvector 1.0 is a new major version and was not taken). Serious vulnerabilities remain in them,
listed in [image-scan.md](image-scan.md). They can only be fixed by new releases. What limits them:
no published port, no root, read-only file systems, and no way out to the internet. Grafana alone is reachable
through nginx, behind its login. To look for newer releases and rewrite the list:

```bash
python infra/tests/scan_images.py      # needs the built images; about 2 minutes
```

After an update: `python infra/tests/check_stack.py`, `scripts/restore.sh` on a fresh backup, and
a look at the dashboard.

## Moving to EC2

Not done, and no AWS resource exists for this project. What it would take:

**RAM: take 8 GiB.** Measured on 2026-12-28 on the machine of the [load test](load-test.md):

| | MiB |
|---|---|
| API after some questions, with the model pages it uses (`/proc/1/status`) | 1,915 |
| API under load, 4 workers (`eval/load/2026-12-28.md`) | 1,993 |
| Grafana (`docker stats`, like the rows below) | 399 |
| Prometheus | 83 |
| PostgreSQL | 53 |
| Node Exporter, nginx | 35 |
| **Everything while serving** | **about 2,560** |
| `init` during the first ingestion, highest value seen; the API is not running then | 2,281 |

4 GiB would leave little for the system, for building images and for the file cache that holds
the 2.3 GB model. It was not tried.

**First start: 18.6 minutes** from a clean clone with 8 CPUs. Of that, 11 minutes went to
embedding the Code, with 4 of the CPUs busy, and about 3 to the model download. With fewer
CPUs it takes longer. Later starts took about 30 seconds.


1. An x86-64 instance with Ubuntu, 30 GB of disk, and Docker from Docker's own repository.
   The lock file and the image digests were tested on x86-64 only.
2. Security group: no inbound port for the application. nginx listens on 127.0.0.1, so reach
   it with an SSH tunnel: `ssh -L 8088:127.0.0.1:8088 ubuntu@HOST`, then <http://localhost:8088>.
3. Clone the repository, create `.env` with `chmod 600 .env`, start as above, and run
   `python3 infra/tests/check_stack.py`.
4. Copy backups off the instance, for example to a private S3 bucket.

**Before opening it to the public** two things are missing:

- HTTPS, from a proxy on the host or a load balancer.
- Client addresses. nginx trusts nobody's `X-Forwarded-For`, so behind another proxy all
  visitors look like one address and share one rate limit of 5 questions a minute. Add
  `set_real_ip_from` with the address of that proxy, and `real_ip_header X-Forwarded-For`, to
  `infra/nginx/nginx.conf`, then test again that a forged address does not get through.
  The same sharing already happens on Docker Desktop.
