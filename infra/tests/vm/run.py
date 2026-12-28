"""Tries the whole public deployment on an empty Ubuntu server: a real virtual machine.

    python infra/tests/vm/run.py [STEP ...]     # all steps: about an hour; default: all
    UBUNTU=24.04 python infra/tests/vm/run.py boot setup refuse    # the other LTS
    python infra/tests/vm/run.py --delete       # removes the VM and everything in it

The VM (QEMU/KVM in a privileged container, 2 vCPUs) starts from Ubuntu's official cloud image.
Certificates come from Pebble, Let's Encrypt's own test server, over the same protocol; they
live 10 minutes, so that a renewal is seen too. Two addresses play two visitors.
Needs Docker with KVM (Docker Desktop on Windows 11 has it) and LLM_API_KEY in .env: the step
`ask` sends 6 questions to the real model. The key goes to the VM only; --delete removes it.
The numbers go to eval/deploy/<date>.json and .md. Standard library only.
"""

# ruff: noqa: E501  (shell commands)

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HOST, VOLUME = "labor-law-vm", "labor-law-vm-test"
UBUNTU = os.environ.get("UBUNTU", "26.04")
IMAGE = f"ubuntu-{UBUNTU}-server-cloudimg-amd64.img"
IMAGE_URL = f"https://cloud-images.ubuntu.com/releases/{UBUNTU}/release"
DOMAIN = "labor-law-test.duckdns.org"  # never looked up outside the test network
VIDEO = "https://video.example/demo"
MEMORY_MB = 4608  # an 8 GB server has more; the laptop that runs this has no more to give
QUESTIONS = [  # none from the evaluation set
    "Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?",
    "Công ty trả lương chậm thì phải trả thêm gì cho người lao động?",
    "Nghỉ Tết Âm lịch được mấy ngày?",
    "Hợp đồng lao động bằng lời nói có giá trị không?",
    "Làm thêm giờ vào ban đêm được trả lương thế nào?",
    "Người lao động được đình công trong trường hợp nào?",
]
STATE = ROOT / "eval/deploy" / "state.json"  # not in git; the report is written from it


def sh(*cmd: str, stdin: bytes | None = None, check: bool = True) -> str:
    r = subprocess.run(
        cmd, input=stdin, capture_output=True, env={**os.environ, "MSYS_NO_PATHCONV": "1"}, cwd=ROOT
    )
    out = r.stdout.decode("utf-8", "replace")
    if check and r.returncode:
        err = r.stderr.decode("utf-8", "replace")
        sys.exit(f"failed ({r.returncode}): {' '.join(cmd)[:300]}\n{out[-3000:]}\n{err[-3000:]}")
    return out


def host(script: str, **kw) -> str:
    return sh("docker", "exec", "-i", HOST, "sh", "-c", script, **kw)


def vm(script: str, **kw) -> str:
    """Runs a script on the server as the user ubuntu, in the repository if it is there."""
    script = f"cd ~/labor-law-rag 2>/dev/null; set -e; {script}"
    ssh = "ssh -i /vm/id -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
    return host(
        f"{ssh} -o ConnectTimeout=5 -o ServerAliveInterval=15 ubuntu@192.168.77.2 "
        f"{shlex.quote('bash -c ' + shlex.quote(script))}", **kw,
    )  # fmt: skip


def wait_for(what: str, probe, seconds: float) -> float:
    started = time.monotonic()
    while time.monotonic() - started < seconds:
        if probe():
            return round(time.monotonic() - started, 1)
        time.sleep(1)
    sys.exit(f"waited {seconds} s for {what}")


def expect(name: str, ok: bool, detail: object = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}", flush=True)
    if not ok:
        sys.exit(f"{name}: {detail}")


def note(**values: object) -> None:
    state = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {}
    state.update(values)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
    print("    ", json.dumps(values, ensure_ascii=False), flush=True)


def bundle() -> bytes:
    """The working tree as a commit on `main`, without touching the repository's own index."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp, "index"))}

        def git(*a: str) -> str:
            return subprocess.run(
                ["git", *a], cwd=ROOT, env=env, check=True, capture_output=True, text=True
            ).stdout.strip()

        subprocess.run(["git", "read-tree", "HEAD"], cwd=ROOT, env=env, check=True)
        git("add", "-A")
        for script in ("scripts/setup_server.sh", "scripts/update_server.sh"):
            git("update-index", "--chmod=+x", script)
        commit = git("commit-tree", git("write-tree"), "-p", "HEAD", "-m", "version under test")
        file = Path(tmp, "b")
        git("update-ref", "refs/vmtest/main", commit)
        git("bundle", "create", str(file), "refs/vmtest/main")
        git("update-ref", "-d", "refs/vmtest/main")
        return file.read_bytes()


def fetch(path: str = "/", more: str = "") -> str:
    return host(
        f"curl -s -m 20 --cacert /run/test/ca.pem --resolve {DOMAIN}:443:192.168.77.2 "
        f"{more} https://{DOMAIN}{path}", check=False,
    )  # fmt: skip


def serial() -> str:
    return host(
        f"echo | openssl s_client -connect 192.168.77.2:443 -servername {DOMAIN} 2>/dev/null "
        "| openssl x509 -noout -serial", check=False,
    ).strip()  # fmt: skip


def memory() -> dict[str, int]:
    out = vm("free -m; docker stats --no-stream --format '{{.Name}} {{.MemUsage}}'")
    total, used = re.search(r"Mem:\s+(\d+)\s+(\d+)", out).groups()
    swap = re.search(r"Swap:\s+\d+\s+(\d+)", out)[1]
    unit = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
    rows = re.findall(r"labor-law-rag-prod-(\S+)-1 ([\d.]+)(KiB|MiB|GiB)", out)
    return {
        "machine_total": int(total), "machine_used": int(used), "swap_used": int(swap),
        **{name: round(float(n) * unit[u]) for name, n, u in rows},
    }  # fmt: skip


# --- steps --------------------------------------------------------------------------------


def boot() -> None:
    """An empty server."""
    sh("docker", "build", "-q", "-t", "labor-law-vm-host", "infra/tests/vm")
    sh("docker", "rm", "-f", HOST, check=False)
    sh("docker", "volume", "create", VOLUME)
    sh("docker", "run", "--rm", "-v", f"{VOLUME}:/vm", "-w", "/vm", "labor-law-vm-host", "sh", "-ec",
       f"rm -f disk.qcow2; curl -fsSL -o SHA256SUMS {IMAGE_URL}/SHA256SUMS; "
       f"grep '{IMAGE}$' SHA256SUMS >sum; sha256sum -c sum >/dev/null 2>&1 || "
       f"curl -fsSL -o {IMAGE} {IMAGE_URL}/{IMAGE}; sha256sum -c sum")  # fmt: skip
    sh("docker", "run", "-d", "--name", HOST, "--privileged", "--memory", "5g", "--memory-swap", "5g",
       "-v", f"{VOLUME}:/vm", "-v", "/lib/modules:/lib/modules:ro", "-v", f"{ROOT}/infra/tests:/tests:ro",
       "-e", f"IMAGE={IMAGE}", "-e", "CPUS=2", "-e", f"MEMORY_MB={MEMORY_MB}", "-e", "CERT_SECONDS=600",
       "labor-law-vm-host", "sh", "/tests/vm/host.sh")  # fmt: skip
    wait_for("the VM", lambda: "ready" in vm("echo ready", check=False), 180)
    vm("cloud-init status --wait >/dev/null || true")
    host("curl -sk https://127.0.0.1:15000/roots/0 >/run/test/ca.pem")
    system = vm(
        ". /etc/os-release; echo $PRETTY_NAME; nproc; free -m | awk '/Mem/ {print $2}'; "
        "grep -m1 'model name' /proc/cpuinfo | cut -d: -f2"
    )
    name, cpus, mib, cpu = system.splitlines()
    note(
        system=name, cpu=cpu.strip(), cpus=int(cpus), memory_mib=int(mib), date=str(dt.date.today())
    )


def setup() -> None:
    """Clone, then setup_server.sh twice."""
    vm("cd ~; rm -rf ~/labor-law-rag ~/origin.git ~/b; cat >~/b; git init -q --bare -b main ~/origin.git; "
       "git -C ~/origin.git fetch -q ~/b refs/vmtest/main:refs/heads/main; "
       "git clone -q ~/origin.git ~/labor-law-rag", stdin=bundle())  # fmt: skip
    times = []
    state = ("sha256sum .env; grep -c swapfile /etc/fstab; swapon --noheadings --show=NAME; "
             "sudo ufw status | sort -u; cat /etc/apt/sources.list.d/docker.sources")  # fmt: skip
    seen = []
    for _ in range(2):
        started = time.monotonic()
        out = vm("sudo scripts/setup_server.sh 2>&1")
        times.append(round(time.monotonic() - started))
        seen.append(vm(state))
    expect("second run changes nothing", seen[0] == seen[1] and "kept as it is" in out, seen)
    print(out[-900:])
    rules = set(re.findall(r"^(\S+)\s+ALLOW", seen[1], re.M))
    expect("firewall lets in SSH, 80 and 443 only", rules == {"22/tcp", "80/tcp", "443/tcp"}, rules)
    expect(".env can be read by its owner only", vm("stat -c %a%U .env").strip() == "600ubuntu")
    expect("automatic updates are on",
           vm("systemctl is-active unattended-upgrades; apt-config dump APT::Periodic::Unattended-Upgrade")
           .split()[0] == "active")  # fmt: skip
    note(setup_seconds=times[0], setup_again_seconds=times[1])


def refuse() -> None:
    """Bad passwords: nothing starts."""
    bad = {
        "default": ("laborlaw", "x7Kq9mPz2VwLr4Tn8BcD", "POSTGRES_PASSWORD is a default"),
        "short": ("x7Kq9mPz2VwLr4Tn8BcD", "x7Kq9m", "GRAFANA_ADMIN_PASSWORD is shorter"),
        "repeated": ("abababababababababab", "x7Kq9mPz2VwLr4Tn8BcD", "repeats the same"),
        "same": ("x7Kq9mPz2VwLr4Tn8BcD",) * 2 + ("are the same",),
        "empty": ("", "x7Kq9mPz2VwLr4Tn8BcD", "set POSTGRES_PASSWORD"),
    }
    vm("LLM_API_KEY=x PUBLIC_DOMAIN=x docker compose down 2>&1")
    vm("LLM_API_KEY=x PUBLIC_DOMAIN=x docker compose build -q preflight 2>&1")
    started = time.monotonic()
    vm("for i in 1 2 3; do LLM_API_KEY=x PUBLIC_DOMAIN=x docker compose pull -q db grafana prometheus "
       "node-exporter 2>&1 && exit; done; exit 1")  # fmt: skip
    note(pull_images_seconds=round(time.monotonic() - started))
    for name, (db, grafana, message) in bad.items():
        env = f"POSTGRES_PASSWORD={db} GRAFANA_ADMIN_PASSWORD={grafana} PUBLIC_DOMAIN={DOMAIN} LLM_API_KEY=x"
        out = vm(f"{env} docker compose up -d db grafana edge 2>&1 && echo STARTED; "
                 f"{env} docker compose logs preflight 2>&1 || true; docker ps -q | wc -l", check=False)  # fmt: skip
        refused = message in out and "STARTED" not in out and out.strip().endswith("0")
        expect(f"refused to start: {name} password", refused, out)
        expect(
            "  and the value is not printed", not db or db not in out.replace("laborlaw_", ""), out
        )
    out = vm("PUBLIC_DOMAIN=https://x.test LLM_API_KEY=x docker compose run --rm --no-deps preflight 2>&1",
             check=False)  # fmt: skip
    expect("refused: a domain with https://", "PUBLIC_DOMAIN must be" in out, out)
    vm("LLM_API_KEY=x PUBLIC_DOMAIN=x docker compose down --volumes 2>&1")


def start() -> None:
    """First start: build, model download, ingestion, certificate."""
    key = re.search(r"^LLM_API_KEY=(.+?)\s*$", (ROOT / ".env").read_text("utf-8"), re.M)[1]
    vm("mkdir -p ~/acme-test; cat >~/acme-test/acme.crt",
       stdin=host("cat /run/test/acme.crt").encode())  # fmt: skip
    vm("printf 'acme_ca_root /etc/caddy/global.d/acme.crt\\nrenew_interval 20s\\n' >~/acme-test/test.caddy; "
       "read -r key; sed -i "
       f"-e 's|^PUBLIC_DOMAIN=.*|PUBLIC_DOMAIN={DOMAIN}|' -e 's|^DEMO_VIDEO_URL=.*|DEMO_VIDEO_URL={VIDEO}|' "
       "-e 's|^COMPOSE_FILE=.*|COMPOSE_FILE=compose.prod.yml:compose.public.yml:infra/tests/vm/compose.yml|' "
       '-e "s|^LLM_API_KEY=.*|LLM_API_KEY=$key|" .env', stdin=(key + "\n").encode())  # fmt: skip
    started = time.monotonic()
    vm(
        "nohup sh -c 'docker compose up -d --build --wait; echo exit $?' >~/up.log 2>&1 </dev/null &"
    )
    marks: dict[str, int] = {}
    peak = {"machine_used": 0, "init": 0, "swap_used": 0}

    def mark(name: str) -> None:
        if name not in marks:
            marks[name] = round(time.monotonic() - started)
            print(f"     {marks[name]:>5} s  {name}", flush=True)

    while True:
        if "certificate" not in marks and serial():
            mark("certificate")
            expect("says that it is starting", "Đang khởi động" in fetch() and "STARTING" in
                   fetch("/api/meta"))  # fmt: skip
        m = memory()
        peak = {k: max(v, m.get(k, 0)) for k, v in peak.items()}
        if "init" in m:
            mark("images built, model download starts")
        if "init" in m and "model downloaded, embedding starts" not in marks:
            files = vm(
                "docker exec labor-law-rag-prod-init-1 sh -c "
                "'du -sm /models; find /models -name \"*.incomplete\" | wc -l'",
                check=False,
            ).split()
            if len(files) == 3 and int(files[0]) > 2000 and files[2] == "0":
                mark("model downloaded, embedding starts")
        log = vm("tail -1 ~/up.log", check=False)
        if log.startswith("exit "):
            break
        if time.monotonic() - started > 5400:
            sys.exit("not up after 90 minutes")
        time.sleep(5)
    mark("everything healthy")
    expect("the stack is up", vm("tail -1 ~/up.log").strip() == "exit 0", vm("tail -30 ~/up.log"))
    expect("the site answers", '<div id="root">' in fetch())
    note(first_start_seconds=marks, first_start_peak_mib=peak,
         disk_used=vm("df -h --output=used / | tail -1").strip())  # fmt: skip


def outside() -> None:
    """check_public.py from two addresses; Grafana through the tunnel only; a renewal."""
    print(host(f"python3 /tests/check_public.py {DOMAIN} --connect 192.168.77.2 "
               "--ca /run/test/ca.pem --sources 192.168.77.11 192.168.77.12"))  # fmt: skip
    open_ports = host(
        "python3 - <<'P'\nimport socket\nfrom concurrent.futures import ThreadPoolExecutor\n"
        "def t(p):\n s=socket.socket(); s.settimeout(1.5)\n"
        " return p if s.connect_ex(('192.168.77.2',p))==0 else 0\n"
        "with ThreadPoolExecutor(1500) as e: print(sorted(filter(None,e.map(t,range(1,65536)))))\nP"
    ).strip()
    expect(
        "of all 65,535 ports only 22, 80 and 443 are open",
        open_ports == "[22, 80, 443]",
        open_ports,
    )
    tunnel = host(
        "ssh -i /vm/id -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -f "
        "-o ExitOnForwardFailure=yes -L 127.0.0.1:8088:10.231.18.2:3000 ubuntu@192.168.77.2 sleep 5; "
        "curl -s -m 5 -o /dev/null -w '%{http_code} ' http://localhost:8088/grafana/login; "
        "curl -s -m 5 -o /dev/null -w '%{http_code}' http://localhost:8088/grafana/api/search"
    )
    expect(
        "Grafana: login page through the SSH tunnel, 401 without login", tunnel == "200 401", tunnel
    )
    out = vm("docker exec labor-law-rag-prod-prometheus-1 wget -qO- "
             "'http://127.0.0.1:9090/api/v1/query?query=up'")  # fmt: skip
    expect("Prometheus reads both targets", out.count('"1"]') == 2, out)
    vm("docker compose stop nginx 2>&1")
    down = fetch("/api/meta", "--interface 192.168.77.12")
    vm("docker compose start nginx 2>&1")
    expect("nginx down: the page is told so in the usual form", '"STARTING"' in down, down)
    logs = vm("docker compose logs --no-color edge nginx api 2>&1")
    seen = [x for x in logs.splitlines() if "192.168.77.11" in x or "192.168.77.12" in x]
    expect("no visitor's address in any log", not seen and "certificate" in logs, seen[:3])
    wait_for("nginx", lambda: '<div id="root">' in fetch(), 60)
    first = serial()
    seconds = wait_for("a renewed certificate", lambda: serial() not in ("", first), 660)
    expect("the certificate renews by itself, and the site stays up", '<div id="root">' in fetch())
    note(certificate_lifetime_s=600, renewed_after_waiting_s=seconds)


def ask() -> None:
    """The real model over HTTPS, then an empty budget."""
    rows = []
    for q in QUESTIONS:
        body = json.dumps({"question": q}, ensure_ascii=False)
        out = host(
            f"curl -s -m 60 --interface 192.168.77.12 --cacert /run/test/ca.pem --resolve "
            f"{DOMAIN}:443:192.168.77.2 -H 'Content-Type: application/json' -d @- "
            f"-w '\\n%{{time_total}} %{{http_code}}' https://{DOMAIN}/api/ask", stdin=body.encode(),
        )  # fmt: skip
        answer, last = out.rsplit("\n", 1)
        seconds, status = last.split()
        a = json.loads(answer)
        expect(f"{status} in {seconds} s: {q}", status == "200", answer[:300])
        rows.append({"seconds": round(float(seconds), 2), "steps_ms": a.get("latency_ms"),
                     "refused": a["refused"], "cited": len(a["citations"])})  # fmt: skip
        time.sleep(20)  # below Groq's tokens a minute and our 5 questions a minute
    note(real_model=rows, memory_after_questions_mib=memory())
    vm("LLM_DAILY_REQUEST_BUDGET=1 docker compose up -d --wait api 2>&1")
    out = fetch(
        "/api/ask", "-H 'Content-Type: application/json' -d '{\"question\":\"Thôi việc?\"}'"
    )
    expect("empty budget: says so", "DAILY_BUDGET_EXHAUSTED" in out and "retry_after" in out, out)
    expect("  the page gets the video link", VIDEO in fetch("/api/meta"))
    expect("  an Article can still be read", "Khoản" in fetch("/api/articles/129"))
    vm("docker compose up -d --wait 2>&1")


def reboot() -> None:
    """The site comes back by itself."""
    vm("sudo reboot", check=False)
    time.sleep(8)
    seconds = wait_for("the site after a reboot", lambda: '"source"' in fetch("/api/meta"), 600)
    more = wait_for("the model after a reboot",
                    lambda: "unhealthy" not in (s := vm("docker ps --format '{{.Status}}'", check=False))
                    and s.count("(healthy)") == 7, 600)  # fmt: skip
    expect(
        "swap and firewall are back", "swapfile" in vm("swapon --show; sudo ufw status | head -1")
    )
    note(after_reboot_seconds=round(8 + seconds + more))


def update() -> None:
    """update_server.sh to a new commit and back; backup and restore."""
    vm("rm -rf ~/work; git clone -q ~/origin.git ~/work; cd ~/work; git config user.name t; "
       "git config user.email t@t.test; sed -i 's|<title>.*</title>|<title>Version two</title>|' "
       "frontend/index.html; git commit -qam 'version two'; git push -q origin main")  # fmt: skip
    old = vm("git rev-parse --short HEAD").strip()
    times = {}
    for name, args, title in (("update", "", True), ("rollback", "--rollback", False)):
        started = time.monotonic()
        out = vm(f"scripts/update_server.sh {args} 2>&1")
        times[f"{name}_seconds"] = round(time.monotonic() - started)
        print("     " + out.strip().splitlines()[-1])
        expect(f"{name}: the site shows the right version", ("Version two" in fetch()) is title)
    expect("back at the first version", vm("git rev-parse --short HEAD").strip() == old)
    out = vm("scripts/restore.sh $(ls -t backups/*.dump | head -1) 2>&1")
    expect("the backup restores, same top-8", "backup is good" in out, out)
    out = vm("scripts/restore.sh $(ls -t backups/*.dump | head -1) --replace 2>&1")
    expect("and can replace the database", "now serving the backup" in out, out)
    expect("the public site is still public", '<div id="root">' in fetch() and "129" in
           fetch("/api/articles/129"))  # fmt: skip
    note(**times)


def load() -> None:
    """The load test of docs/load-test.md on this machine (simulated LLM)."""
    vm("docker compose stop 2>&1")
    out = vm("python3 infra/loadtest/run.py --users 1,2,4,8 --name 2cpu 2>&1")
    print(out)
    folder = ROOT / "eval/load"
    for ext in ("json", "md"):
        name = vm(f"ls -t eval/load/*2cpu.{ext} | head -1").strip()
        note(load_report=Path(name).name)
        (folder / Path(name).name).write_text(vm(f"cat {name}"), "utf-8", newline="\n")
    vm("docker compose up -d --wait 2>&1")


def report() -> None:
    """eval/deploy/<date>.md from what the steps noted."""
    s = json.loads(STATE.read_text("utf-8"))
    first, peak, mem = (
        s["first_start_seconds"],
        s["first_start_peak_mib"],
        s["memory_after_questions_mib"],
    )
    asked = sorted(r["seconds"] for r in s["real_model"])
    minutes = lambda x: f"{x / 60:.1f} min"  # noqa: E731
    lines = [
        "# The public deployment on an empty server", "",
        "Produced by `python infra/tests/vm/run.py` (method in its docstring).", "",
        f"- {s['date']}: virtual machine with {s['cpus']} vCPUs and {s['memory_mib']} MiB of memory "
        f"(less than the 8 GB planned: the laptop had no more to give), {s['system']}, "
        f"on a laptop ({s['cpu']}) that ran other programs too",
        "- certificates from Pebble, the test server of Let's Encrypt; real language model (Groq)", "",
        "| | |", "|---|---|",
        f"| `setup_server.sh` on the empty server | {s['setup_seconds']} s |",
        f"| the same again, nothing to do | {s['setup_again_seconds']} s |",
        f"| download of the images of other projects, before the first start | {s['pull_images_seconds']} s |",
        *(f"| first start: {name} | after {minutes(sec)} |" for name, sec in first.items()),
        f"| highest memory in use during the first start: machine / `init` / swap | {peak['machine_used']} / "
        f"{peak['init']} / {peak['swap_used']} MiB |",
        f"| disk used after the first start | {s['disk_used']} |",
        f"| the site after a restart of the server | {s['after_reboot_seconds']} s |",
        f"| update to a new version / back | {s['update_seconds']} s / {s['rollback_seconds']} s |",
        f"| certificate that lives {s['certificate_lifetime_s']} s: renewed after waiting | "
        f"{s['renewed_after_waiting_s']:.0f} s |", "",
        f"## {len(asked)} questions to the real model, over HTTPS", "",
        f"Median {statistics.median(asked):.2f} s, slowest {asked[-1]:.2f} s; one at a time. "
        "Under load, with a simulated model: [the load test on this machine]"
        f"(../load/{s['load_report']}).", "",
        "| question | seconds | of that: embedding, search, model (ms) |", "|---|---|---|",
        *(f"| {n} | {r['seconds']} | {r['steps_ms']['embed_ms']:.0f}, {r['steps_ms']['retrieve_ms']:.0f}, {r['steps_ms']['llm_ms']:.0f} |" for n, r in enumerate(s["real_model"], 1)), "",
        "## Memory after these questions (MiB)", "",
        "| " + " | ".join(mem) + " |", "|" + "---|" * len(mem),
        "| " + " | ".join(str(v) for v in mem.values()) + " |", "",
        "`machine_used` is what `free` reports, without the file cache that holds the model file.", "",
    ]  # fmt: skip
    path = STATE.with_name(f"{s['date']}.md")
    path.write_text("\n".join(lines), "utf-8", newline="\n")
    path.with_suffix(".json").write_text(STATE.read_text("utf-8"), "utf-8", newline="\n")
    print(f"wrote {path}")


STEPS = [boot, setup, refuse, start, outside, ask, reboot, update, load, report]


def main() -> int:
    ap = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__
    )
    ap.add_argument("step", nargs="*", help=", ".join(s.__name__ for s in STEPS))
    ap.add_argument("--delete", action="store_true")
    args = ap.parse_args()
    if args.delete:
        sh("docker", "rm", "-f", HOST, check=False)
        sh("docker", "volume", "rm", VOLUME, check=False)
        return 0
    if sys.platform == "win32":  # a laptop that falls asleep ruins the timings
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    for step in STEPS:
        if not args.step or step.__name__ in args.step:
            print(f"== {step.__name__}: {step.__doc__}", flush=True)
            step()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
