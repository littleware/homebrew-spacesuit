# Spacesuit for Homebrew

This tap contains the tools for distributing the [Spacesuit CLI](https://github.com/littleware/spacesuit)
on Apple Silicon and Intel Macs. The first release is pending. No installable
formula or bottles are available yet.

## After the first release

```sh
brew tap littleware/spacesuit
brew install littleware/spacesuit/spacesuit
brew test littleware/spacesuit/spacesuit
spacesuit --version
```

Review the tap before accepting Homebrew's trust prompt. Upgrades use
`brew upgrade littleware/spacesuit/spacesuit`. To remove the package, run
`brew uninstall littleware/spacesuit/spacesuit`. Homebrew manages the CLI
and its files. Your container runtime and project data have their own lifecycle.

See the [maintenance guide](MAINTAINING.md), [contributing guide](CONTRIBUTING.md)
and [security policy](SECURITY.md).

Copyright 2026 Einar Myhrer. Licensed under the [Apache License 2.0](LICENSE).
