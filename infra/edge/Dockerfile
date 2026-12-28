# The way in from the internet (compose.public.yml): HTTPS and certificates. Context: infra/edge.
# Caddy 2.11.9 built from source: on 2026-12-29 the official binary still had known
# vulnerabilities that newer versions of Go and of two libraries fix. go.sum pins everything.
# To update: docs/runbook.md, "Updating dependencies".
FROM golang:1.27.5-alpine3.24@sha256:73ccbb50bd7aee45389a12248d61e76f144a841429551fd6208201b535b09868 AS build
WORKDIR /src
COPY caddy/go.mod caddy/go.sum ./
RUN go mod download
COPY caddy/main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /caddy .

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
# This binary has no file capability, which would keep it from starting without capabilities.
# Docker lets any user open ports 80 and 443 inside a container.
COPY --from=build /caddy /usr/bin/caddy
RUN apk upgrade --no-cache \
    && adduser -D -H -u 10001 edge && mkdir -p /data /config && chown -R edge:edge /data /config
COPY Caddyfile /etc/caddy/Caddyfile
COPY --chmod=755 preflight.sh /usr/local/bin/preflight
USER edge
