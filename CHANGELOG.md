# Changelog

## Unreleased

- Validate optional expected file sizes in bytes independently of SHA-256 checks.

## 0.1.1

- Reject Windows reparse points across supported Python versions and malformed source URL ports.
- Preserve scan notices for distinct files whose names differ only by case.
- Reject invalid Unicode path components and test all four cases.
- Update packaging to SPDX license metadata and add cross-platform CI jobs.
- Preserve the checksum-verified CSV fixture bytes in Git checkouts on Windows.

## 0.1.0

- Manifest v1 validation, offline file SHA-256, optional UTF-8 CSV counts.
- Deterministic text/JSON output and documented status codes.
- Explicit directory metadata notices; path traversal, symlink and special-file guards.
- Synthetic fixtures, tests, CLI packaging and CI.
