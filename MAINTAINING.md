# Maintaining the Spacesuit tap

User installation instructions are in the [README](README.md).

## Publish a version

1. Open a PR updating [the formula](Formula/spacesuit.rb) to the immutable
   release source and version. Pin the full Git `revision` and set the explicit
   package version. Remove the old `tag` and bottle block when preparing the
   new formula. This allows bottles to be tested before the final release tag
   is created. Retain source-build support. Private prerelease versions must
   sort below the intended stable release.
   For the signed public pipeline, first stage Spacesuit's verified non-latest
   prerelease, then render the formula from its frozen candidate bundle:

   ```sh
   python3 .github/scripts/prepare-release.py --bundle "$BUNDLE" \
     --checksums-sha256 "$CHECKSUMS_SHA256" > Formula/spacesuit.rb
   ```

   The template retains the source build and installs the exact checksummed
   collaboration resource from that release. It builds the existing Rust setup
   executable into `libexec`; Homebrew's post-install step uses it to register
   the canonical prefix and payload hashes after relocation. `brew test`
   verifies that binding and the frozen resource digest. No Slack feature is
   excluded from this package.
2. Manually run **brew test-bot** on the reviewed formula branch with mode
   `source` and let both native checks pass. Each job builds from source,
   audits the formula, builds a bottle, then pours and tests it. Homebrew skips
   post-install when building bottles; the binding is created and checked only
   after the bottle is poured into its actual installation prefix.
   The formula's network-enabled fetch phase prepares Cargo dependencies and
   dependency notices, including upstream license files. The offline install
   phase packages those notices from the same build directory.
3. Review the PR, then manually run **Publish bottles** on `main`, supplying
   its number and full reviewed head SHA. Leave the source PR open for this
   step. Keep that PR limited to the formula and any accompanying README edit;
   the publisher enforces this scope.
4. Homebrew's `brew pr-pull` uploads the tested bottles to GitHub Packages and
   proposes their metadata in a separate PR. The workflow downloads and pours
   those bottles on both architectures, tests reinstall/removal, and only then
   squash-merges that PR. Failed tests or a changed source head prevent
   completion. A failed publication leaves its PR open for inspection.
5. For a public release, the publisher selects `public` verification mode.
   Both native jobs use a fresh bottle cache and no download credentials,
   exercise install/reinstall/configuration/removal, and verify the downloaded
   bottle's GitHub build provenance. Use that successful run ID and its exact
   head as inputs to Spacesuit's public publisher. The tested formula must
   match the merged formula on `main`.

Both workflows run only when manually dispatched. Branch pushes and merges do
not start Mac runners or publish a release. Use `preflight` mode to check source
access on Linux before starting builds. Repository protections also apply to
publication; workflows do not bypass them or push directly to `main`.

## Build configuration

- [Formula/spacesuit.rb](Formula/spacesuit.rb) defines the release source,
  version, dependencies and bottle checksums.
- [tests.yml](.github/workflows/tests.yml) defines the runner matrix, dependency
  snapshot, job limits and qualification commands. CI uses bottled build
  dependencies to avoid compiling the compiler. Review the configured snapshot
  when updating those dependencies.
- [publish.yml](.github/workflows/publish.yml) defines publication checks,
  permissions and the protected-PR flow.

Keep exact dependency versions, snapshot hashes and job limits in those files.
Record version-specific qualification results in the private release tracker.

## Actions setup

- Configure `SPACESUIT_SOURCE_TOKEN` as a fine-grained Actions secret with
  **Contents: read** on `littleware/spacesuit` and the staging tap for new candidates.
  Keep the previous source accessible while its formula is still in use.
- The tap's `GITHUB_TOKEN` reads its own checks/artifacts and publishes its own
  bottle package. Allow Actions to create pull requests. Jobs request their
  required permissions; the repository default can remain read-only.
- Protect the default branch with required PRs, squash merging and signed
  commits; block force pushes and deletion, with no bypass actors. The publisher
  waits for both native checks before merging.

Store credential values in GitHub Actions secrets, never in documentation,
formulae, workflow files or remote URLs.

## Private testing

While the tap and source are private, Git must be authenticated to GitHub to
tap or build from source. The current private validation bottles are hosted as
GitHub Release assets in the private staging tap repository. They do
not require GitHub Packages or registry permissions. With an existing GitHub
CLI login that can read that repository:

```sh
export HOMEBREW_GITHUB_API_TOKEN="$(gh auth token)"
brew install littleware/spacesuit/spacesuit
unset HOMEBREW_GITHUB_API_TOKEN
```

The private release download strategy resolves the exact tag and filename to
GitHub's authenticated asset API; Homebrew verifies the bottle checksum before
installation. Keep credential values out of formulae, shell output and logs.
Public release assets can use ordinary URLs without this private strategy.

Build and test private validation bottles locally, using `brew bottle --json`
with a `--root-url` under the intended GitHub release. Upload only the reviewed
bottle and checksum files to the private tap prerelease named for the frozen Spacesuit
commit. Submit its formula metadata through a PR, then test an actual download
from an empty cache before merging. Do not invoke the hosted registry publisher
for this private validation path. The existing registry workflows remain a
separate publication mechanism; they never change repository/package visibility.
Signing and public release remain owner-deferred.

## Physical Mac precheck before signing

For an owner-authorized published private test version, first publish the tested
payload in a non-latest prerelease tagged `homebrew-test-<source prefix>` in the
private staging tap repository. Verify the repository is still private and
download/verify the frozen assets before preparing the formula:

```sh
gh api repos/littleware/homebrew-spacesuit --jq '.visibility'
gh api "repos/littleware/homebrew-spacesuit/releases/tags/$TEST_TAG" > "$RELEASE_JSON"
python3 .github/scripts/prepare-release.py --bundle "$BUNDLE" \
  --checksums-sha256 "$CHECKSUMS_SHA256" \
  --asset-repository littleware/homebrew-spacesuit \
  --private-release-json "$RELEASE_JSON" > Formula/spacesuit.rb
```

This emits a version below the eventual stable release, an unsigned-build
caveat and the checksummed, tag-specific asset URL. Source builds need a
repository-read credential in `HOMEBREW_GITHUB_API_TOKEN` for that private
resource, in addition to Git authentication. Supply it only in the build
process environment; never write its value into the formula or logs. Homebrew
handles the authenticated download. Poured bottles already contain the verified
resource and need only the private tap read access described above.
Keep the normal source-build, standard bottle and PR publication path; record
each architecture actually built and installed. A local native-ARM64 check
does not establish native Intel execution or signed/public distribution.

The new installation can be exercised privately before signing or public
cutover. Use a reviewed input directory containing `release.json` with the
frozen `sourceRevision` and product `version`, the real
`collaboration.bundle.json` built from that source, and `SHA256SUMS` covering
those files. Retain the reviewed checksum-list digest separately. These are
precheck inputs, not a signed release bundle. The owning Spacesuit checkout's
`packaging/collaboration/build_bundle.py --source-bundle` validates the payload
again while Homebrew installs it. The renderer defaults to
`littleware/spacesuit`. Set `SPACESUIT_SOURCE_REPOSITORY` for a physical
precheck against a different reviewed source.

The renderer checks both input files against the reviewed checksums before
computing the SHA-256 of the full source revision, a zero byte and the exact
bundle bytes. The formula passes this value to the installer through
`SPACESUIT_COLLABORATION_BINDING`. Regenerate the formula when either input
changes. Keep the source pin and the bottle from the same verified build.

Run on a Mac with Homebrew 6 or newer, Python 3.11+ and GitHub CLI access to the
private source. `gh auth setup-git` configures the existing GitHub login for Git; do
not embed a token in a clone URL or formula. Stop if Spacesuit is already
installed in Homebrew or its command exists in Homebrew's `bin` directory.
A separate Mac user still shares that Homebrew prefix. Preserve any native
Spacesuit installation; this procedure only manages the temporary test formula.
Keep the input directory until checks and cleanup finish because the temporary
formula refers to its local payload.

From a separate checkout of this tap, set `BUNDLE` to the absolute precheck
input directory on the Mac and `CHECKSUMS_SHA256` to its reviewed digest:

```sh
bash .github/scripts/physical-precheck.sh "$BUNDLE" "$CHECKSUMS_SHA256"
```

The helper explicitly uses Bash and stops on a failed prerequisite. Configure
private-source Git authentication before running it; the helper does not
change global Git authentication. It prints the temporary tap and bottle
directory before installation. A failure leaves its fixtures for inspection;
a successful run removes its test installation and tap, retaining the bottle.
The [formula trust commands](https://docs.brew.sh/Tap-Trust)
grant and remove trust for this one temporary formula. The checks exercise
source compilation, bottle installation and binding at the current prefix,
the exact collaboration payload, configuration, completions, notices,
reinstall and removal. The helper writes a local bottle URL and checksum
into the temporary formula and verifies that both operations poured a bottle.
Re-pouring into the same prefix does not prove
changed-prefix relocation. Retain the concise
command results and source revision; the temporary tap, bottle files and build
caches are disposable. Never commit the locally rendered formula or publish
its bottle: it contains a machine-local resource URL. Actual public downloads,
signing/notarization and the Slack conversation journey remain separate checks.

## Homebrew/core submission

The tap uses a source formula, locked Cargo build, functional test, build-only
dependencies and standard Homebrew bottles. A stable public release and
Homebrew's acceptance review are required for a core submission. Homebrew/core
builds and hosts its own bottles if the formula is accepted; this tap's bottles
serve users of this tap.
