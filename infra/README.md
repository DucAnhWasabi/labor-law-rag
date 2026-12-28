# infra/

- `nginx/`: the production web image (frontend and reverse proxy).
- `prometheus/`, `grafana/`: monitoring, provisioned from these files.
- `tests/check_stack.py`: checks a running production stack from the outside.
- `tests/scan_images.py`: known vulnerabilities in the production images, written to
  [docs/image-scan.md](../docs/image-scan.md).
- `loadtest/`: load test with a simulated LLM ([docs/load-test.md](../docs/load-test.md)).
- `ci/`: override that lets CI start the stack without the model or a key.
- `postgres/init/`: SQL run by the development database on a fresh volume.

`docker-compose.yml` (development) and `compose.prod.yml` (production) are at the repo root.
