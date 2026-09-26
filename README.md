# Spacesuit Homebrew tap

The dedicated tap for [Spacesuit](https://github.com/littleware/spacesuit), with
source builds and standard Homebrew bottles for Apple Silicon and Intel Macs.
This repository has independent history and contains only Spacesuit packaging.

## Install

Once a formula update has been published:

```sh
brew install littleware/spacesuit/spacesuit
spacesuit --version
```

Homebrew selects the appropriate bottle. Docker Desktop or OrbStack is required
to run local environments; install and start your preferred backend separately.

```sh
brew upgrade littleware/spacesuit/spacesuit
brew uninstall littleware/spacesuit/spacesuit
```

Uninstall removes the CLI and its completions. It does not delete your projects
or containers. Use Spacesuit's environment-removal commands before uninstalling
if you want those removed too.

## Private testing

The tap and source are currently private. Git must be authenticated to GitHub
to tap or build from source. Private bottles additionally require GitHub Packages
read access. Homebrew downloads them directly using its
`HOMEBREW_DOCKER_REGISTRY_TOKEN` setting. For an existing GitHub CLI login with
`read:packages` access:

```sh
export HOMEBREW_DOCKER_REGISTRY_TOKEN="$(gh auth token | base64 | tr -d '\n')"
brew install littleware/spacesuit/spacesuit
unset HOMEBREW_DOCKER_REGISTRY_TOKEN
```

Keep credentials out of shell history, formula files and remote URLs. These
credentials are unnecessary once the repositories and bottle package are public.

```sh
brew install --build-from-source littleware/spacesuit/spacesuit
brew test littleware/spacesuit/spacesuit
```

Source builds use the locked Rust dependencies and generate dependency notices.
Rust and cargo-about are build dependencies; bottled installation needs neither.
Completions and license notices are installed with the CLI.

## Publish a version

1. Open a PR updating `Formula/spacesuit.rb` to the immutable release source and
   version. The current private test version sorts below the first stable release.
   When source releases become public, use the stable release archive URL and
   SHA-256 instead of the private Git source. Preserve source build support.
2. Manually run **brew test-bot** on the reviewed formula branch with mode
   `source` and let both native checks pass. Each job builds from
   source, runs audits and the formula test, builds a bottle, then reinstalls and
   tests that bottle. Online audits are deferred while the source is private.
3. Review the PR, then manually run **Publish bottles** on `main`, supplying its
   number and full reviewed head SHA. Leave the source PR open for this step.
4. Homebrew's `brew pr-pull` uploads the tested bottles to GitHub Packages and
   proposes their metadata in a separate PR. The workflow downloads and pours
   those published bottles on both architectures using checks on that PR's exact
   commit, tests reinstall/removal, and
   only then squash-merges that PR. Failed tests or a changed source head prevent
   completion. A failed publication leaves its PR open for inspection.

Both workflows run only when manually dispatched. Branch pushes and merges do
not start paid Mac runners. Use `preflight` mode to check private source access
on Linux first. Source builds also require that check before starting the Mac
jobs. Superseded runs on the same branch/mode are cancelled. Source jobs have
eight-minute (Apple Silicon) and 16-minute (Intel) limits; published-bottle jobs
have a seven-minute limit each. Architecture-independent tap syntax is checked
once; both architectures build, audit and test their actual packages.
Timeouts remain failures and never qualify a release.

The packaging builds use upstream Homebrew/core snapshot
`f12daddaa72b27c7c2e239093de71304d9805666`, which provides Rust 1.98.0 bottles
for both architectures. Rust 1.98.1 currently lacks an Intel bottle. CI requires
bottled build dependencies and never spends runner time compiling Rust itself.
Review this snapshot when updating build dependencies; it does not change the
formula's standard dependency declarations or Spacesuit's runtime dependencies.

No release is published merely by pushing a branch. Repository rules still apply
to the publication PR. The workflows never bypass them or push directly to main.

### Actions setup

- `SPACESUIT_SOURCE_TOKEN`: fine-grained token with **Contents: read** for
  `littleware/spacesuit`, needed only while the source is private.
- The tap's `GITHUB_TOKEN` reads its own checks/artifacts and publishes its own
  bottle package. Allow Actions to create pull requests. Jobs request only their
  required permissions; the repository's default can remain read-only.
- The default branch requires a squash-merged PR and signed commits, and blocks
  force pushes and deletion, with no bypass actors. These match Spacesuit's
  repository rules. The publisher waits for both native checks before merging.
- Keep the bottle package private during private testing. Before public release,
  verify anonymous installation against the public source, tap and package.

## Future Homebrew/core submission

This uses a conventional source formula, locked Cargo build, functional test,
build-only dependencies and standard Homebrew bottles. A stable public release
and Homebrew's acceptance review are still required. Homebrew/core builds and
hosts its own bottles if the formula is accepted; this tap's bottles are for
users of this tap and do not pre-approve a core submission.
