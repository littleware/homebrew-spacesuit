#!/usr/bin/env bash
# Run in a subshell so its authentication is removed even when a build fails.
set -euo pipefail
formula="$(dirname "${BASH_SOURCE[0]}")/../../Formula/spacesuit.rb"
source_url=$(sed -nE 's@^  url "(https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*\.git)",$@\1@p' "$formula")
[[ -n $source_url && $source_url != *$'\n'* ]] || { echo 'Expected one GitHub source URL in the formula.' >&2; exit 1; }
if [[ ${1:-} == --print-url ]]; then
  printf '%s\n' "$source_url"
  exit 0
fi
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
