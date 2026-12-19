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
