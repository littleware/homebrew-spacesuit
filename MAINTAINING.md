# Updating the Spacesuit formula

Ask the [Spacesuit release skill](https://github.com/spacesuitdev/spacesuit/blob/main/.agents/skills/spacesuit-release/SKILL.md)
to prepare the next release, or start **Release Spacesuit** on source main.
The source prepares the version, notes and signed draft. No tap input is needed.
Its one publication approval covers the tap. The source sends the exact
approved source revision, package version, checksum-list digest and tap
main revision. See [release setup](https://github.com/spacesuitdev/spacesuit/blob/main/release/signing.md)
for the GitHub App, Actions permissions and `SPACESUIT_RELEASE_BOT`.
Keep that variable name in [the tap's actionlint configuration](.github/actionlint.yaml)
so Homebrew checks the workflows against this repository's variables.
The app has dispatch and read access. The tap uses its own workflow token
for signed commits, PRs, uploads and the squash merge.

1. **Publish bottles** accepts only the configured app on the expected
   public main. It fetches the public prerelease checksum list, release
   metadata and collaboration resource. It checks the approved digest,
   version and source before rendering the formula with its payload binding.
   The first formula PR also replaces the pending-release text in the README.
2. **Homebrew source** builds, exercises and attests the Apple Silicon
   and Intel bottles. The publisher polls the dispatched run ID until it
   completes, then checks the workflow, revision, event, mode, attempt and
   results of both native jobs. It downloads both artifacts by dispatched
   run ID and verifies their provenance against the exact formula commit.
   It uses Homebrew's registry path `ghcr.io/spacesuitdev/spacesuit/spacesuit`.
3. The metadata PR carries the reviewed formula, Homebrew's
   `manifest_sha256` for the registry index and both bottle hashes.
   **Homebrew public** must install, test, reinstall and remove both bottles
   anonymously and verify provenance. Only then does the tap squash-merge
   that head. It checks the merge signature, parent and complete tree against
   the tested revision before closing the source PR and returning the run ID.
   Spacesuit checks the result against this tap's main before going stable.

### Recovery and local review

When GitHub returns 404 for a dispatched run, the publisher reads that
same ID again after delays of 2, 5 and 10 seconds. A fourth 404 or any
other error stops the check. These retries never dispatch another build.

Inspect the linked runs before resuming from the source workflow. Identical
source or metadata proposals can be reused. If the matching formula already
landed, the tap repeats the public checks on main without uploading again.
If an upload failed before its metadata commit, check the registry first.
Never replace an existing version or delete a conflicting proposal to retry.

To inspect the formula locally, run the following from the tap root with
the verified candidate directory and digest. This writes only to a temporary
file.

```sh
set -eu
output=$(mktemp)
python3 -B .github/scripts/prepare-release.py --bundle "$BUNDLE" \
  --checksums-sha256 "$CHECKSUMS_SHA256" > "$output"
ruby -c "$output"
cat "$output"
rm "$output"
```

Local prechecks use `--local-payload` and a disposable Homebrew prefix.
A formula containing a local file URL must never be committed or published.

## Build dependencies

The pinned Homebrew core bottles for both Macs have provenance on GitHub
that predates the embedded attestations used by newer Homebrew releases.
The source jobs use Homebrew 7.0.21 with attestation verification enabled
to install the build dependencies. They restore the runner's Homebrew
before building Spacesuit. Uploads and public installs use the runner's
Homebrew throughout. When refreshing core, check both architectures for
embedded provenance before removing the verifier pin.

## Rust library notices

Homebrew builds the CLI with its own Rust compiler. Its generated notice can
have an empty section for external crates. Keep that file as
`HOMEBREW_RUST_LIBRARY_LICENSES.html` and install the complete upstream
`COPYRIGHT-library.html` as `RUST_LIBRARY_LICENSES.html`. The formula uses
the matching Rust archive only for that document. Neither the archive nor
its compiler belongs in the bottle.

When updating the pinned Homebrew core revision, check `rustc --version --verbose`
on both builders. If Rust changes, update the template's expected commit and
the two archive URLs and checksums from the corresponding
[Rust distribution manifest](https://static.rust-lang.org/dist/channel-rust-1.98.0.toml).
Verify each archive before extracting `rustc/share/doc/rust/COPYRIGHT-library.html`
under its top-level directory. Review the actual external crate credits,
including `gimli` and `rustc-demangle`. Compare the two documents byte for byte
before updating the shared SHA-256 in the formula test. Run `brew test` on
both poured bottles and check that the Homebrew copy is unchanged.
