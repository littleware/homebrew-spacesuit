# Spacesuit staging tap

This private tap installs the unsigned Spacesuit review build from the [previous staging source](https://github.com/littleware/spacesuit). The bottle targets Apple Silicon on macOS 27. The formula pins the full source commit and verifies the downloaded assets by SHA-256.

New release preparations use [spacesuit](https://github.com/littleware/spacesuit). The installed formula stays pinned to its matching source and bottle until the next verified release.

## Install

With a GitHub CLI login that has read access to this private tap, run the following commands.

```sh
gh auth setup-git
brew tap littleware/spacesuit
brew trust --formula littleware/spacesuit/spacesuit
HOMEBREW_GITHUB_API_TOKEN="$(gh auth token)" brew install littleware/spacesuit/spacesuit
spacesuit --version --format json
brew test littleware/spacesuit/spacesuit
```

A source build also needs read access to the staging source repository. Docker Desktop or OrbStack supplies the backend for local environments.

## Uninstall

```sh
brew uninstall littleware/spacesuit/spacesuit
```

See [maintainer instructions](MAINTAINING.md) for release preparation. This tap uses the [Apache License 2.0](LICENSE).
