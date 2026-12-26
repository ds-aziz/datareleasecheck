# DataReleaseCheck

[![Tests](https://github.com/ds-aziz/DataReleaseCheck/actions/workflows/ci.yml/badge.svg)](https://github.com/ds-aziz/DataReleaseCheck/actions/workflows/ci.yml)

A small Python command-line tool for checking a dataset before sharing or publishing it. It checks whether declared files are present, SHA-256 checksums match, and source, version, license and attribution are documented. For CSV files, it can also check the expected record count.

Everything runs locally. Python 3.10 or newer is required; there are no runtime dependencies.

## Quick start

Download the [wheel](https://github.com/ds-aziz/DataReleaseCheck/releases/download/v0.1.0/datareleasecheck-0.1.0-py3-none-any.whl) and install it with `python -m pip install datareleasecheck-0.1.0-py3-none-any.whl`.

Or clone the repository and run the following from the project directory:

```bash
python -m pip install .
datarelease check examples/release-manifest.json
```

The included synthetic example passes with zero errors. To see what a failing check looks like:

```bash
datarelease check examples/invalid-manifest.json --format json
```

This intentionally fails for four reasons: missing attribution, an unknown license, a wrong checksum and a wrong CSV record count.

## Check your own data

```bash
datarelease init
datarelease check release-manifest.json
```

Edit the generated manifest before running the check. List your datasets, sources, licenses and expected checksums, using paths relative to the manifest. The template contains placeholders and won't pass until you fill them in.

See the [manifest reference](docs/manifest.md) for the full schema, CSV options, optional directory scan and a worked example.

Use `--format json` for machine-readable output:

```bash
datarelease check release-manifest.json --format json
```

Exit codes are `0` for a pass (notices may still be present), `1` for validation failures and `2` for an invalid invocation, inaccessible or malformed manifest, or unexpected error. This makes the same command usable in CI.

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

You can also run the CLI without installing it using `PYTHONPATH=src python -m datareleasecheck check examples/release-manifest.json`. In PowerShell, set `$env:PYTHONPATH = "src"` first.

Version 0.1.0 is an alpha release. The initial [CI run](https://github.com/ds-aziz/DataReleaseCheck/actions/runs/51940833772) passed on Python 3.10–3.13. See [test results](VERIFICATION.md). Available on GitHub; not on PyPI yet.

A passing check means the files and manifest meet the implemented checks. It does not establish data rights, privacy, scientific validity or publication suitability. Read the [safety notes](docs/manifest.md#safety) before using an untrusted manifest.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)

Code is [MIT licensed](LICENSE). The synthetic examples are [CC0](examples/DATA_LICENSE.md).
