# The machine that carries the test VM: QEMU, a test ACME server and the "users" (see run.py).
FROM ghcr.io/letsencrypt/pebble:2.10.3 AS pebble
FROM ghcr.io/letsencrypt/pebble-challtestsrv:2.10.3 AS dns

FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends qemu-system-x86 qemu-utils \
      cloud-image-utils openssh-client iproute2 iptables python3 curl ca-certificates openssl git kmod \
    && rm -rf /var/lib/apt/lists/*
COPY --from=pebble /app /usr/local/bin/pebble
COPY --from=dns /app /usr/local/bin/challtestsrv
