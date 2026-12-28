# infra/

- `nginx/`: the production web image (frontend and reverse proxy).
- `edge/`: Caddy for the public site (HTTPS), and `preflight.sh`, which refuses weak passwords.
- `prometheus/`, `grafana/`: monitoring, provisioned from these files.
- `tests/check_stack.py`: checks a running production stack from the outside.
- `tests/check_public.py`: checks the public site from another machine.
- `tests/vm/run.py`: the whole public deployment on an empty Ubuntu virtual machine.
- `tests/scan_images.py`: known vulnerabilities in the production images, written to
  [docs/image-scan.md](../docs/image-scan.md).
- `loadtest/`: load test with a simulated LLM ([docs/load-test.md](../docs/load-test.md)).
- `ci/`: override that lets CI start the stack without the model or a key.
- `postgres/init/`: SQL run by the development database on a fresh volume.

`docker-compose.yml` (development), `compose.prod.yml` (production on one machine) and
`compose.public.yml` (on top of it: a public site with HTTPS) are at the repo root.
