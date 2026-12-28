# 0022. Public site: HTTPS, visitor addresses, refusal to start with weak passwords

- Status: accepted
- Date: 2026-12-29

## Context

The product of ADR 0020 listens on 127.0.0.1 only. It should now run on one x86-64 Linux server
(2 vCPUs, 8 GB) and be open to everybody, without changing the local setup or anything frozen
(ADR 0017). ADR 0020 named what was missing: HTTPS, and the address of each visitor.

## Decision

**An overlay**, `compose.public.yml`, on top of `compose.prod.yml`. The local product does not
use it and stays as it was. On the server, `COMPOSE_FILE` in `.env` names both files.

**Caddy in front of nginx.** It gets and renews the certificate from Let's Encrypt by itself and
sends HTTP to HTTPS. certbot would need a schedule, a shared folder and a reload of nginx. nginx
stays, because its list of allowed API paths is tested. Ports 80 and 443 are the only ones published.

**Visitor addresses.** Caddy trusts no proxy, so it replaces `X-Forwarded-For` with the address of
the connection. nginx believes only Caddy's fixed address, on a network that holds just the two.
The API still trusts exactly one entry. IPv4 only: Docker would show all IPv6 visitors as one address.

**Monitoring stays inside by missing networks, not by rules.** nginx and Grafana share no network
here, and no port is published. Grafana has a fixed internal address that only the server itself
reaches, so an SSH tunnel leads there.

**`preflight` runs first.** It refuses passwords that are shorter than 16 characters, contain a
common word such as the development default, or repeat a few characters, and a malformed domain.
Every other service depends on it. The rule is not applied to the local product.

**When the budget is used up**, the page says so and when to come back, links to `DEMO_VIDEO_URL`
if it is set, and leads to the text of the law, which costs nothing. The limit per address is 20
questions a day instead of 40, because all visitors share 80 calls.

**Tested on a virtual machine**, not on containers that pretend to be a server
(`infra/tests/vm/run.py`): firewall, swap and a restart need a real system. The certificates come
from Pebble, the test server of Let's Encrypt, over the same protocol.

## Consequences

- One more container and one more step per request. Caddy is built from source, because the official
  binary had known vulnerabilities; the first build on the server takes longer for it.
- Anyone behind the same address, such as an office or a mobile carrier, shares one limit.
- The fixed networks 10.231.17.0/29 and 10.231.18.0/29 must be free on the server.
- Docker publishes ports past ufw. That is harmless only while nothing else publishes one, so
  `infra/tests/check_public.py` tries the usual ports from outside.
- Let's Encrypt itself was not used in the tests: DNS, its limits and the way from the internet to
  the server are first tried on the real server.
