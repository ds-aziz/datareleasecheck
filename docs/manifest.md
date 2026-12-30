# Manifest reference

Schema version 1 describes datasets and the local files expected in a release. All paths are relative to the directory containing the manifest; use forward slashes. Absolute paths and parent path components are not allowed. Use UTF-8 JSON, with a maximum manifest size of 2 MiB. Duplicate keys are rejected.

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

The values above are placeholders, not an actual dataset. For a working example, see [release-manifest.json](../examples/release-manifest.json). The included fixture is synthetic and its example URL is illustrative, not a download.

- Each dataset requires a unique ID, version, HTTP(S) source URL without credentials, license and attribution. IDs are at most 128 characters long, begin with an alphanumeric character and may contain alphanumerics, dots, hyphens and underscores. IDs and declared file paths are checked for duplicates case-insensitively. Metadata is self-reported and never fetched or independently verified. Unknown or blank license and attribution values are flagged. Arbitrary nonblank license strings are accepted; SPDX and license compatibility are not validated.
- Each file must be explicitly listed, regular and inside the manifest directory. Use an expected SHA-256 checksum from a trusted source or an earlier release snapshot. For small files, calculate a local checksum with `python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('data/records.csv').read_bytes()).hexdigest())"`. Comparing a newly calculated hash against itself doesn't establish provenance.
- Optionally set `size_bytes` to the exact expected file size in bytes (a nonnegative integer). Obtain this from a trusted release snapshot. A mismatch is an error independently of the SHA-256 check; the checksum remains required. An empty file may have a declared size of zero.
- Set the optional `csv_rows` field to check the UTF-8 CSV data record count. The first record is treated as the header unless `csv_header: false` is set. Quoted multiline fields count as one record; blank records also count. Only files with a .csv extension support these options. Column names, schema, correctness and data quality are not checked.
- `scan_directories` is optional. Only the listed directories are walked for metadata. An undeclared data-like file of at least 10 MiB generates a notice rather than an error. Hidden paths, symlinks, junctions, depth beyond 12 and entries beyond 10,000 are not followed. The scan is heuristic and does not inspect undeclared file contents.
- Unknown fields are ignored. A misspelled required field fails the corresponding check.

`datarelease init` creates a new template named `release-manifest.json`; `datarelease init my-manifest.json` uses a custom name. It never overwrites or scans files, creates data, or computes checksums.

## JSON output

Use `datarelease check release-manifest.json --format json`. Report version 1 contains `status`, `exit_code`, counts and a `findings` array. Each finding has severity, rule code, indexed location and message. Findings are sorted by location, code, severity and message. Reports do not echo URLs, dataset metadata, asset names or contents; indexed locations map back to your manifest.

| Exit code | Meaning |
| --- | --- |
| 0 | All implemented checks pass; notices may still exist |
| 1 | Validation violations |
| 2 | Malformed config, inaccessible manifest, invalid invocation or unexpected error |

## Safety

datareleasecheck operates offline. It does not make network requests, upload files, search for secrets, automatically fix or delete data, or download remote assets.

The check reads the specified manifest and explicitly declared asset files. It rejects absolute paths, parent traversal, symlinks, junctions, hidden paths, common secret paths and special files. Optional scans read filesystem metadata only.

An untrusted manifest could still reference a sensitive file with an ordinary name inside its own directory. Review the manifest and use an isolated directory. Do not run checks concurrently with untrusted writers. POSIX asset opens use descriptor-relative no-follow flags where supported, but portable filesystems and metadata scans cannot guarantee immunity to races.

A matching hash only proves the local bytes match the declared value. Verify the source and rights independently. Passing is not proof of legal compliance, scientific validity, privacy or publication suitability. For richer tabular packaging and validation, consider [Frictionless Data](https://framework.frictionlessdata.io/).
