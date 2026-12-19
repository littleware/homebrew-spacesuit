# Contributing to the tap

Use a Git client with SHA-256 object support (Git 2.30 or newer), Python
3.11 or newer and Ruby. Run the following from the repository root.

```sh
python3 -B -m unittest discover -s .github/scripts -p 'test_*.py'
bash -n .github/scripts/physical-precheck.sh
ruby -c .github/scripts/test_formula_relocation.rb
```

Change the [formula template](.github/templates/spacesuit.rb.in) and its tests
together. Follow [the release procedure](MAINTAINING.md) when updating the
formula. Submit focused pull requests under the [Apache License 2.0](LICENSE).
See the [code of conduct](CODE_OF_CONDUCT.md) and [support guide](SUPPORT.md).
