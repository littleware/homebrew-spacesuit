#!/usr/bin/env bash
set -euo pipefail

fail() { printf 'Physical Mac precheck: %s\n' "$1" >&2; exit 1; }
[[ $# == 2 ]] || fail 'usage: physical-precheck.sh ABSOLUTE_BUNDLE_DIRECTORY SHA256SUMS_DIGEST'
bundle=$1
checksum=$2
[[ $bundle == /* && -d $bundle ]] || fail 'the bundle directory must be absolute and present'
[[ $checksum =~ ^[0-9a-f]{64}$ ]] || fail 'the reviewed checksum must be 64 lowercase hexadecimal characters'
[[ $(uname -s) == Darwin ]] || fail 'a native Mac is required'
script_directory=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
formula=spacesuit-local/precheck/spacesuit
tap=spacesuit-local/precheck

# List the complete installed set: a failed read must not mean "absent".
installed=$(brew list --formula --versions)
if grep -Eq '^([^[:space:]]+/)?spacesuit([[:space:]]|$)' <<< "$installed"; then
  fail 'Spacesuit is already installed in Homebrew; preserve it and stop'
fi
brew_prefix=$(brew --prefix)
tap_directory="$(brew --repository)/Library/Taps/spacesuit-local/homebrew-precheck"
[[ ! -e $brew_prefix/bin/spacesuit && ! -L $brew_prefix/bin/spacesuit ]] ||
  fail 'Homebrew bin already contains a Spacesuit command; preserve it and stop'
[[ ! -e $tap_directory && ! -L $tap_directory ]] || fail 'the temporary tap already exists'
rendered=$(python3 -B "$script_directory/prepare-release.py" --bundle "$bundle" \
  ${SPACESUIT_SOURCE_REPOSITORY:+--repository "$SPACESUIT_SOURCE_REPOSITORY"} --checksums-sha256 "$checksum" --local-payload)

scratch=$(mktemp -d "${TMPDIR:-/tmp}/spacesuit-bottle-precheck.XXXXXX")
[[ -d $scratch && -z $(ls -A "$scratch") ]] || fail 'the bottle directory is not empty'
printf 'Precheck bottle directory: %s\nTemporary tap: %s\n' "$scratch" "$tap_directory"
# Failures deliberately retain these fixtures for inspection; no cleanup trap.
brew tap-new "$tap"
printf '%s\n' "$rendered" > "$tap_directory/Formula/spacesuit.rb"
brew trust --formula "$formula"
brew install --build-bottle "$formula"
cd "$scratch"
brew bottle --json "$formula"
bottles=(./*.bottle.tar.gz)
[[ ${#bottles[@]} == 1 && -f ${bottles[0]} ]] || fail 'expected exactly one local bottle'
brew uninstall "$formula"
# Homebrew removes formula-specific trust on uninstall; renew it for the pour.
brew trust --formula "$formula"
HOMEBREW_DEVELOPER=1 brew install --force-bottle "${bottles[0]}"
brew test "$formula"
HOMEBREW_DEVELOPER=1 brew reinstall --force-bottle "${bottles[0]}"
brew test "$formula"
prefix=$(brew --prefix "$formula")
brew uninstall "$formula"
[[ ! -e $prefix && ! -e $brew_prefix/bin/spacesuit && ! -L $brew_prefix/bin/spacesuit ]] ||
  fail 'the test installation was not fully removed'
brew untrust --formula "$formula"
brew untap "$tap"
printf 'Passed: source build, local bottle install/reinstall, payload binding, formula tests and removal.\n'
printf 'Temporary tap removed; local bottle retained at %s\n' "$scratch"
printf 'This verifies the current prefix; changed-prefix relocation, signing and public downloads remain separate.\n'
