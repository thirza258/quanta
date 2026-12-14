#!/bin/sh
# Build the Compose images with the commit every run's provenance records.
#
# The build context has no .git, so the backend image only knows its commit if the
# build passes QUANTA_GIT_COMMIT (backend/Dockerfile). This script always does, from
# the checkout it runs in, and tags the image with the short commit unless
# QUANTA_IMAGE is set. Arguments go to `docker compose build`.
#
# A checkout with uncommitted changes to tracked files is refused: the image would
# not be the commit it records. QUANTA_ALLOW_DIRTY=1 builds it anyway and records
# "<commit>-dirty", so the provenance says so.
set -eu
cd "$(dirname "$0")/.."
commit=$(git rev-parse HEAD)
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  if [ "${QUANTA_ALLOW_DIRTY:-}" != 1 ]; then
    echo "error: the checkout has uncommitted changes, so the image would not be $commit." >&2
    echo "Commit them, or set QUANTA_ALLOW_DIRTY=1 to record $commit-dirty." >&2
    exit 1
  fi
  commit="$commit-dirty"
fi
QUANTA_GIT_COMMIT="$commit"
QUANTA_IMAGE="${QUANTA_IMAGE:-quanta-backend:$(git rev-parse --short=12 HEAD)}"
export QUANTA_GIT_COMMIT QUANTA_IMAGE
echo "building with QUANTA_GIT_COMMIT=$QUANTA_GIT_COMMIT QUANTA_IMAGE=$QUANTA_IMAGE"
exec docker compose build "$@"
