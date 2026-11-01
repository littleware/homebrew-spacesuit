# Spacesuit Homebrew tap

Install [Spacesuit](https://github.com/littleware/spacesuit) on Apple Silicon and
Intel Macs using Homebrew bottles or a source build.

## Install

```sh
brew install littleware/spacesuit/spacesuit
spacesuit --version
```

Homebrew selects the appropriate bottle. Docker Desktop or OrbStack is required
to run local environments; install and start your preferred backend separately.
For private releases, follow the [authentication instructions](MAINTAINING.md#private-testing).

The current private test version is `0.1.0-pre.e1b258a0a5e2`. Its Apple Silicon
macOS 27 bottle is hosted as a GitHub Release asset in the private Spacesuit
repository; repository read access is sufficient. Other Mac configurations use
the source build. This test version is unsigned; signing is deferred until
public release.

## Upgrade and uninstall

```sh
brew upgrade littleware/spacesuit/spacesuit
brew uninstall littleware/spacesuit/spacesuit
```

Uninstall removes the CLI and its completions. It does not delete your projects
or containers. Use Spacesuit's environment-removal commands before uninstalling
if you want those removed too.

## Build from source

```sh
brew install --build-from-source littleware/spacesuit/spacesuit
brew test littleware/spacesuit/spacesuit
```

Homebrew installs the build dependencies declared in the
[formula](Formula/spacesuit.rb). Bottled installation does not require a
compiler. Completions and license notices are included with the CLI.

## Documentation

- [Spacesuit documentation](https://github.com/littleware/spacesuit/tree/main/docs)
- [Maintaining and publishing this tap](MAINTAINING.md)

## License

This tap is licensed under the [Apache License 2.0](LICENSE).
