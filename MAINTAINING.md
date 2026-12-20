# Updating the Spacesuit formula

1. Obtain the signed prerelease bundle and its independently reviewed
   `SHA256SUMS` digest from the [Spacesuit release workflow](https://github.com/littleware/spacesuit).
   Verify signatures, provenance, source revision and anonymous availability
   of the source and collaboration payload. Use one build attempt throughout.
2. From the tap root, render the formula on a new branch. Use an absolute
   path for `BUNDLE`. Render to a temporary file so a failed check preserves
   the previous formula.

   ```sh
   set -eu
   mkdir -p Formula
   output=$(mktemp)
   python3 -B .github/scripts/prepare-release.py --bundle "$BUNDLE" \
     --checksums-sha256 "$CHECKSUMS_SHA256" > "$output"
   ruby -c "$output"
   cp "$output" Formula/spacesuit.rb
   rm "$output"
   ```

3. Review the exact Git revision, version, payload URL, checksum and binding.
   Submit the formula and any installation instructions in a pull request.
   Keep workflow changes separate. Run **brew test-bot** in `source` mode
   on the reviewed branch. Confirm both native builds, local pours, tests,
   attestations and uploaded bottle files for that commit.
4. With release authorization, dispatch **Publish bottles** on `main`
   using the formula pull request number and its complete head ID. This
   workflow writes packages, opens a bottle metadata pull request and
   tests both architectures in `public` mode before merging. The workflow
   needs permission to create pull requests. Check the resulting formula
   and the anonymous installation run against the merged content.
5. Supply the verified bottle commit and run ID to the Spacesuit publisher.
   Confirm the formula version and both bottle checksums before promoting
   the release.

Local prechecks use `--local-payload` and a disposable Homebrew prefix.
A formula containing a local file URL must never be committed or published.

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
