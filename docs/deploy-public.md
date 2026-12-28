# Public site: from an empty server to an HTTPS link

For one x86-64 server with 2 vCPUs, 8 GB of memory and 40 GB of disk, at any provider. Reasons:
[ADR 0022](decisions/0022-public-deployment.md). Everything about running it later that is not
different here is in the [runbook](runbook.md).

You need: an account at a cloud provider, a [Groq API key](https://console.groq.com/keys), and a
domain name. A free subdomain is enough; this page uses [DuckDNS](https://www.duckdns.org).

The site is open to everybody and answers with your Groq key. Three limits hold it down: 5
questions a minute and 20 a day per address, and 80 a day for all visitors together.

## 1. The server

Create a virtual machine with:

- **Ubuntu 24.04 or 26.04 LTS, x86-64** (not ARM), 2 vCPUs, 8 GB of memory, a disk of 40 GB
- a **public IPv4 address that stays** when the machine is stopped (AWS: Elastic IP)
- your SSH public key; no login with a password

In the provider's own firewall (AWS: security group) allow incoming TCP **22** from your address
only, and **80** and **443** from everywhere. Port 80 must be open: Let's Encrypt uses it, and
visitors who type `http://` are sent to HTTPS.

Set an alert on the monthly cost in the provider's console now, before anything runs.

## 2. The domain

On DuckDNS, create a name and enter the IPv4 address of the server. **Leave the IPv6 field
empty.** Any other provider works too: an A record, no AAAA record. Check from your computer:

```bash
nslookup YOUR-NAME.duckdns.org      # must show the address of the server, and only that
```

## 3. Prepare the server

```bash
ssh ubuntu@SERVER_ADDRESS
git clone https://github.com/DucAnhWasabi/labor-law-rag.git
cd labor-law-rag
sudo scripts/setup_server.sh
sudo reboot
```

The script installs Docker, opens SSH, 80 and 443 in the firewall and nothing else, turns on
automatic security updates, adds 4 GB of swap, and writes `.env` with two random passwords. It can
be run again at any time. Security updates that need it restart the server at 20:00 server time;
the site then comes back by itself.

While the repository is private, `git clone` asks for a login: use a
[deploy key](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys#deploy-keys)
with read access.

## 4. Settings

```bash
ssh ubuntu@SERVER_ADDRESS
cd labor-law-rag
nano .env
```

| Name | Value |
|---|---|
| `PUBLIC_DOMAIN` | `YOUR-NAME.duckdns.org`, without `https://` |
| `LLM_API_KEY` | the Groq key |
| `DEMO_VIDEO_URL` | link to the demo video, shown when the answers of the day are used up; may stay empty |

Leave the passwords as they are. With a default or short password, or a malformed domain, nothing
starts, and `docker compose logs preflight` says why.

**Try the certificate first if you are unsure about the domain.** Let's Encrypt limits failed
attempts. Its staging server is generous, but browsers do not trust its certificates:

```bash
echo 'ACME_CA=https://acme-staging-v02.api.letsencrypt.org/directory' >> .env   # remove it afterwards
```

## 5. Start

```bash
docker compose up -d --build --wait
```

The first start took **25 minutes** on the test machine: 8 to build, 3 to download the model
(2.3 GB) and 14 to embed the Code. The site already answers during that time and says that it is starting. If the
connection may break, start it inside `tmux`.

If it ends with an error, run the same command again: a download may have failed, and finished
parts are kept. If it fails again, `docker compose logs --tail 50 edge init api` shows the reason.

| Symptom | Cause |
|---|---|
| the browser warns about the certificate, `edge` logs `challenge failed` | the domain does not point here, port 80 is closed at the provider, or an AAAA record exists |
| `service "preflight" didn't complete successfully` | `docker compose logs preflight` |
| `init` failed | the model download broke off: run the command again |

## 6. Check

From your own computer, not from the server (needs Python, no LLM call):

```bash
python infra/tests/check_public.py YOUR-NAME.duckdns.org
```

It checks the certificate, the redirect, that monitoring and other ports cannot be reached, and that
forged addresses do not get around the rate limit. Then open `https://YOUR-NAME.duckdns.org` and
ask a question.

## 7. Grafana

It cannot be reached from the internet. From your computer:

```bash
ssh -L 8088:10.231.18.2:3000 ubuntu@SERVER_ADDRESS
```

While that is open: <http://localhost:8088/grafana/>, user `admin`, password from
`grep GRAFANA .env` on the server. If port 8088 is taken on your computer, stop the local product.

## 8. Update, and going back

```bash
scripts/update_server.sh              # the newest version of main
scripts/update_server.sh --rollback   # the version before the last update
```

The first backs up the database, builds while the old version still runs, and switches; the site is
away while the model loads. The images of the previous version stay, so going back builds nothing.
`docker compose` needs no `-f` on the server: `.env` names the files.

A newer version may have changed the database so that the old code cannot start ("Can't locate
revision" in the log of `init`). Then also restore the backup made before the update:
`scripts/restore.sh backups/FILE.dump --replace`.

Docker itself is not part of the automatic updates, because updating it restarts everything. Once a
month: `sudo apt update && sudo apt upgrade`.

## 9. Backup

```bash
scripts/backup.sh                               # on the server: backups/laborlaw-<time>.dump
crontab -e                                      # daily, at 02:15 server time:
15 2 * * * cd ~/labor-law-rag && scripts/backup.sh >> ~/backup.log 2>&1
```

A copy on the same disk does not survive the loss of the server. From your computer:

```bash
scp -r ubuntu@SERVER_ADDRESS:labor-law-rag/backups ./labor-law-backups
```

The files hold what visitors wrote as feedback: keep them private and delete old ones. Worth
keeping apart: `.env`. The law and the model can always be loaded again, and certificates are
issued anew. Test a backup with `scripts/restore.sh backups/FILE.dump`, which changes nothing.

## 10. Switching it off for good

`docker compose down` stops the site but **not the bill**. The provider charges for what exists.

1. Copy the last backup if you want the feedback (step 9).
2. **Terminate** or delete the machine. "Stop" is not enough: the disk, and usually the address,
   go on costing.
3. Delete what can outlive the machine: the **disk**, **snapshots** and images, the **static IPv4
   address** (AWS: *release* the Elastic IP), and any storage bucket for backups.
4. Delete the name at DuckDNS. Otherwise it points to an address that somebody else will get.
5. Delete the Groq key in its console.
6. Look at the provider's list of running resources in every region you used, and at the bill of the next
   day. It should show nothing new.

To pause for some days, stop the machine; disk and address are still charged. After starting it
again the site comes back by itself, as long as the address stayed the same.

## Measured

On a virtual machine with 2 vCPUs, started from an empty Ubuntu 26.04
([report](../eval/deploy/2026-12-29.md)). It had only 4.3 GiB of memory, about half of what is
recommended here, because the laptop that ran it had no more to give.

| | |
|---|---|
| Preparing the server (step 3) | 2 minutes |
| First start (step 5) | 25 minutes, plus 2 to download the images of other projects |
| After a restart of the server | 100 seconds |
| Update / going back | 82 / 58 seconds |
| One question, real model, over HTTPS (6 questions) | median 2.5 s, slowest 5.3 s |
| Memory in use while serving, without the file cache | 1.6 GiB, and 0.35 GiB of swap |
| Highest during the first start | 1.8 GiB, and 0.8 GiB of swap |
| Disk used | 20 GB |

**Users at once**, with a [simulated model](../eval/load/2026-12-28-2cpu.md): 4 pass (p95 2.7 s, 119
answers a minute). 8 passed in this run (p95 4.8 s) but not in an earlier one on the same machine,
so count on 4. In practice Groq's free plan stops much earlier.

An earlier run had one question of 14 seconds after a quiet time: the model had been pushed out of
memory and was read from disk again. With 8 GB this should be rare; it was not tried.

`scripts/setup_server.sh` was also run on Ubuntu 24.04, the rest was not.

## Known limits

- The first real use of Let's Encrypt is on your server. The tests used its test server, Pebble.
- Visitors behind one address (office, mobile carrier) share one limit.
- One server: an update interrupts the site while the model loads.
- The free Groq plan allows about 3 questions a minute for all visitors together. More see
  "the system is busy".
- Alerts show in Grafana but notify nobody ([runbook](runbook.md#monitoring)).
