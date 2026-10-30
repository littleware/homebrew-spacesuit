#!/usr/bin/env bash
# Run in a subshell so its authentication is removed even when a build fails.
set -euo pipefail
source_url=https://github.com/littleware/spacesuit.git
git config --global "http.$source_url.extraheader" ''
trap 'git config --global --unset-all "http.$source_url.extraheader" || true' EXIT
if ! GIT_TERMINAL_PROMPT=0 git -c credential.helper= ls-remote --exit-code "$source_url" HEAD >/dev/null 2>&1; then
  test -n "${SPACESUIT_SOURCE_TOKEN:-}" || { echo 'Private source access requires SPACESUIT_SOURCE_TOKEN.' >&2; exit 1; }
  source_authorization=$(printf 'x-access-token:%s' "$SPACESUIT_SOURCE_TOKEN" | base64 | tr -d '\n')
  echo "::add-mask::$source_authorization"
  git config --global --add "http.$source_url.extraheader" "Authorization: basic $source_authorization"
  git ls-remote --exit-code "$source_url" HEAD >/dev/null
fi
if (($#)); then "$@"; fi
