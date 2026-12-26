# DataReleaseCheck

[![Tests](https://github.com/ds-aziz/DataReleaseCheck/actions/workflows/ci.yml/badge.svg)](https://github.com/ds-aziz/DataReleaseCheck/actions/workflows/ci.yml)

A small, dependency-free Python CLI for release-readiness checks on data repositories: declared files, source, version, license and attribution metadata, SHA-256 integrity, optional CSV record counts, and explicitly requested directory metadata notices.

**Status:** version 0.1.0, initial public source release (alpha). The local CLI has been tested on Python 3.12 and 3.13, and the initial [hosted CI run](https://github.com/ds-aziz/DataReleaseCheck/actions/runs/51940833772) passed on Python 3.10–3.13; see VERIFICATION.md. Package-index availability has not been confirmed and no PyPI release is claimed. Passing these checks does not establish legal compliance, scientific validity, privacy, or publication suitability.

## Getting started

Python 3.10+ is required. The CLI has no runtime dependencies.

From the source tree:

```bash
python -m pip install .
datarelease check examples/release-manifest.json
datarelease check examples/invalid-manifest.json --format json
```

Without installation:

```bash
PYTHONPATH=src python -m datareleasecheck check examples/release-manifest.json
```

On Windows PowerShell, set `$env:PYTHONPATH = "src"` before using the module entry point.

Create a template in a new file (the default is `release-manifest.json`):

```bash
datarelease init
datarelease init my-manifest.json
```

Init creates only the manifest, never scans or overwrites files. Its placeholders deliberately fail release checks until you replace them; it does not create data or compute hashes automatically.

## Manifest schema v1

All paths are relative to the manifest's enclosing directory, using forward slashes, with no absolute or parent path components.

```json
{
  "schema_version": 1,
  "datasets": [
    {
      "id": "my-dataset",
      "version": "2026-12-26",
      "source_url": "https://example.org/example",
      "license": "CC-BY-4.0",
      "attribution": "Actual dataset author and citation",
      "files": [
        {"path": "data/records.csv", "sha256": "<64 hex digits>", "csv_rows": 3}
      ]
    }
  ],
  "scan_directories": ["data"]
}
```

- Each dataset needs a unique ID, identifiable version, explicit HTTP(S) source URL, license string and attribution. Document the actual primary source or version-specific landing page; metadata is self-reported and never fetched or independently verified. An id may contain alphanumeric, dot, hyphen, underscore characters and begins with an alphanumeric. Unknown or blank license/attribution values are flagged for review. Arbitrary nonblank license strings are accepted; this is not SPDX or legal compatibility validation.
- Files must be explicitly listed, regular and remain inside the manifest directory. Include the expected SHA-256 independently obtained from a trusted source or release snapshot. To calculate a local file's checksum if appropriate: `python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('data/records.csv').read_bytes()).hexdigest())"` (small files only). Comparing a newly computed hash against itself does not establish provenance.
- Optional `csv_rows` checks UTF-8 CSV data record count, excluding the first header record by default. Set `csv_header: false` for headerless CSV. Quoted multiline fields count as one record. Blank records count as records. These checks do not validate columns, schema, correctness or quality.
- Optional `scan_directories` is an explicit opt-in list. Only those directories are walked for metadata. A data-like file >=10 MiB not declared is a notice, not an error. Hidden paths, symlinks, junctions, excessive depth (12) and entries (10,000) are not followed. The scan is intentionally heuristic and does not inspect undeclared contents.
- Example fixture provenance is deliberately illustrative and its URL is not a real download. See `examples/DATA_LICENSE.md`. Code and data rights are independent: project code is MIT-licensed, while the synthetic demonstration dataset is dedicated under CC0 1.0.
- Unknown fields are ignored in schema v1; misspelled required fields fail the appropriate check.

## Quick demo

The included synthetic positive fixture reports `PASS` with zero errors. The negative fixture intentionally reports four problems: missing attribution, an unknown license, an incorrect SHA-256 value, and an incorrect CSV record count. Run the two examples above to reproduce the results. The fixtures are synthetic and do not require internet access.

## Output and automation

`datarelease check release-manifest.json --format json` emits stable findings sorted by location/code/severity/message. Report version 1 contains `status`, `exit_code`, counts and `findings[]` (severity, rule code, indexed location, message). Reports do not echo URLs, dataset metadata, asset names or contents. Indexed locations map to the manifest without printing potentially sensitive fields.

| Exit | Meaning |
| --- | --- |
| 0 | All implemented checks pass (notices may exist) |
| 1 | Validation violations (e.g., missing attribution or checksum mismatch) |
| 2 | Malformed config, inaccessible manifest, invalid invocation or unexpected error |

A CI pipeline can run `datarelease check release-manifest.json` and fail on 1 or 2. The included workflow is configured to test this project's synthetic examples across Python 3.10–3.13. Hosted CI results are not claimed until a workflow run is verified.

## Safety and limitations

Offline operation: no network requests, data uploads, secret search, automatic fixes, deletions, or remote file downloads. Check reads the specified manifest and only explicitly declared asset files, with no absolute paths, parent traversal, Symlinks/junctions, hidden paths, common secret paths, or special files. The optional scan reads filesystem metadata only. A malicious manifest might explicitly reference a sensitive file under its own directory that has an ordinary name: inspect untrusted manifests and use an isolated directory. Do not use this tool concurrently with untrusted writers; POSIX asset opens use descriptor-relative no-follow flags where supported, but portable filesystems and metadata scans cannot guarantee immunity to races. Reject untrusted or concurrent edits during a check.

A matching hash only proves the local bytes match the declared value. Source and rights still need independent human confirmation. This tool is a lightweight policy layer, not a replacement for metadata standards or data validation frameworks. For richer tabular packaging and validation, consider [Frictionless Data](https://framework.frictionlessdata.io/).

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

See CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md and CHANGELOG.md.
