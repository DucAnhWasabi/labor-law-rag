# Known vulnerabilities in the production images

Written by `python infra/tests/scan_images.py` on 2026-12-29 with aquasec/trivy:0.77.0. Different CVE ids of severity HIGH or CRITICAL that have a fix somewhere; 0 does not mean that an image has no flaw.

| image | part | CRITICAL | HIGH |
|---|---|---|---|
| grafana/grafana:13.4.1 | bundled plugins | 0 | 7 |
| grafana/grafana:13.4.1 | system packages | 0 | 5 |
| labor-law-rag-api:local | - | 0 | 0 |
| labor-law-rag-edge:local | - | 0 | 0 |
| labor-law-rag-web:local | - | 0 | 0 |
| pgvector/pgvector:0.8.7-pg16-trixie | system packages | 0 | 20 |
| pgvector/pgvector:0.8.7-pg16-trixie | usr/local/bin/gosu | 1 | 29 |
| prom/node-exporter:v1.13.1 | bin/node_exporter | 0 | 5 |
| prom/prometheus:v3.17.0 | bin/prometheus | 0 | 5 |
| prom/prometheus:v3.17.0 | bin/promtool | 0 | 5 |
