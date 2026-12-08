#!/bin/sh
# Print the GHCR tag for the dev image. The hash covers the Dockerfile, the
# entrypoint, and every Conan input baked into CONAN_HOME (same idea as nesso's
# deps-<hash> build-env tag). CI pushes the tag once; later jobs and laptops
# pull it.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
owner=$(printf '%s' "${1:-lorenzocaprari}" | tr '[:upper:]' '[:lower:]')
hash=$(
  cd "$root" && {
    sha256sum \
      docker/dev.Dockerfile \
      docker/entrypoint.sh \
      conanfile.py \
      conan.lock \
      conan/global.conf \
      conan/profiles/gcc \
      conan/profiles/aarch64-gcc \
      conan/core-only/conanfile.py \
      conan/core-only/conan.lock \
      scripts/conan-export-recipes
    find conan/recipes -type f | sort | xargs -r sha256sum
  } | sha256sum | awk '{print substr($1, 1, 12)}'
)
printf 'ghcr.io/%s/kestrel-nav-dev:deps-%s\n' "$owner" "$hash"
