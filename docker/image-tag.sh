#!/bin/sh
# Print the GHCR tag for the dev image. The hash covers the Dockerfile and
# the entrypoint it copies. Same idea as nesso's deps-<hash> build-env tag:
# CI pushes the tag once, later jobs and laptops pull it.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
owner=$(printf '%s' "${1:-lorenzocaprari}" | tr '[:upper:]' '[:lower:]')
hash=$(sha256sum "$root/docker/dev.Dockerfile" "$root/docker/entrypoint.sh" | sha256sum | awk '{print substr($1, 1, 12)}')
printf 'ghcr.io/%s/kestrel-nav-dev:deps-%s\n' "$owner" "$hash"
