# Maintaining the Spacesuit tap

User installation instructions are in the [README](README.md).

## Publish a version

1. Open a PR updating [the formula](Formula/spacesuit.rb) to the immutable
   release source and version. Use a checksummed release archive for public
   releases and retain source-build support. Private prerelease versions must
   sort below the intended stable release.
2. Manually run **brew test-bot** on the reviewed formula branch with mode
   `source` and let both native checks pass. Each job builds from source,
   audits and tests the formula, builds a bottle, then reinstalls and tests it.
3. Review the PR, then manually run **Publish bottles** on `main`, supplying
   its number and full reviewed head SHA. Leave the source PR open for this
   step. Keep that PR limited to the formula and any accompanying README edit;
   the publisher enforces this scope.
4. Homebrew's `brew pr-pull` uploads the tested bottles to GitHub Packages and
   proposes their metadata in a separate PR. The workflow downloads and pours
   those bottles on both architectures, tests reinstall/removal, and only then
   squash-merges that PR. Failed tests or a changed source head prevent
   completion. A failed publication leaves its PR open for inspection.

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
Record version-specific qualification results in the Spacesuit
[release evidence](https://github.com/littleware/spacesuit/tree/main/spec/reports/work-packages/WP-017).

## Actions setup

- Configure `SPACESUIT_SOURCE_TOKEN` as a fine-grained Actions secret with
  **Contents: read** on `littleware/spacesuit` while the source is private.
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
tap or build from source. Private bottles additionally require GitHub Packages
read access. Homebrew uses its `HOMEBREW_DOCKER_REGISTRY_TOKEN` setting for these
downloads. With an existing GitHub CLI login that has `read:packages` access:

```sh
export HOMEBREW_DOCKER_REGISTRY_TOKEN="$(gh auth token | base64 | tr -d '\n')"
brew install littleware/spacesuit/spacesuit
unset HOMEBREW_DOCKER_REGISTRY_TOKEN
```

Keep credential values out of shell history and logs. These download credentials
are unnecessary when the source, tap and bottle package are all public.

Keep packages private during private testing. Before public distribution,
update the source authentication and audit steps in the workflows, use the
public release archive in the formula, and verify anonymous installation from
the public tap and bottle package. Online audits are currently deferred while
the source is private. Retire these private-testing instructions when no longer
needed.

## Homebrew/core submission

The tap uses a source formula, locked Cargo build, functional test, build-only
dependencies and standard Homebrew bottles. A stable public release and
Homebrew's acceptance review are required for a core submission. Homebrew/core
builds and hosts its own bottles if the formula is accepted; this tap's bottles
serve users of this tap.
