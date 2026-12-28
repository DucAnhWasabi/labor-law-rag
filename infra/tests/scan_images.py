"""Known HIGH and CRITICAL vulnerabilities with a fix, per image of the production stack
and the public site.

    python infra/tests/scan_images.py        # needs Docker and the built images; ~2 min

Writes docs/image-scan.md. Uses the Trivy version that CI uses.
"""

import datetime as dt
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = (ROOT / ".github/workflows/ci.yml").read_text("utf-8")
TRIVY = re.search(r"TRIVY: (\S+)", CI)[1]
DUMMY = {
    k: "x" for k in ("POSTGRES_PASSWORD", "GRAFANA_ADMIN_PASSWORD", "LLM_API_KEY", "PUBLIC_DOMAIN")
}


def out(*cmd: str) -> str:
    env = {**os.environ, **DUMMY, "MSYS_NO_PATHCONV": "1"}
    return subprocess.run(cmd, check=True, capture_output=True, env=env, cwd=ROOT).stdout.decode()


def scan(image: str) -> dict[str, dict[str, set[str]]]:
    """part of the image -> severity -> CVE ids"""
    report = json.loads(
        out(
            *("docker", "run", "--rm", "-v", "/var/run/docker.sock:/var/run/docker.sock"),
            *("-v", "trivy:/root/.cache", TRIVY, "image", "--quiet", "--scanners", "vuln"),
            *("--ignore-unfixed", "--severity", "HIGH,CRITICAL", "--format", "json", image),
        )
    )
    parts: dict = defaultdict(lambda: {"CRITICAL": set(), "HIGH": set()})
    for r in report.get("Results") or []:
        for v in r.get("Vulnerabilities") or []:
            where = "system packages" if r["Class"] == "os-pkgs" else r["Target"]
            where = "bundled plugins" if "plugins-bundled" in where else where
            parts[where][v["Severity"]].add(v["VulnerabilityID"])
    return parts


def main() -> None:
    listed = out(
        *("docker", "compose", "-f", "compose.prod.yml", "-f", "compose.public.yml"),
        *("config", "--images"),
    ).split()
    rows = []
    for image in sorted(set(listed)):
        parts = scan(image)
        name = image.split("@")[0]
        if not parts:
            rows.append(f"| {name} | - | 0 | 0 |")
        for where, found in sorted(parts.items()):
            rows.append(f"| {name} | {where} | {len(found['CRITICAL'])} | {len(found['HIGH'])} |")
        print(*rows[-max(1, len(parts)) :], sep="\n", flush=True)
    text = "\n".join(
        [
            "# Known vulnerabilities in the production images",
            "",
            f"Written by `python infra/tests/scan_images.py` on {dt.date.today()} with "
            f"{TRIVY.split('@')[0]}. Different CVE ids of severity HIGH or CRITICAL that have a "
            "fix somewhere; 0 does not mean that an image has no flaw.",
            "",
            "| image | part | CRITICAL | HIGH |",
            "|---|---|---|---|",
            *rows,
            "",
        ]
    )
    (ROOT / "docs/image-scan.md").write_text(text, "utf-8", newline="\n")


if __name__ == "__main__":
    main()
