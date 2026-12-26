# Verification: v0.1.0

Checks performed in a separate new workspace using only newly created synthetic files.

| Check | Observed result |
|---|---|
| Python 3.12.16 unittest discovery | 37 passed |
| Python 3.13.5 unittest discovery | 37 passed |
| Offline wheel build (no dependency downloads) | Success |
| Fresh virtual environment wheel installation | Success |
| Installed `datarelease --version` | 0.1.0 |
| Installed CLI valid fixture | Exit 0; 1 dataset, 1 file, 0 errors |
| Installed CLI negative fixture | Exit 1; missing attribution, unknown license, wrong SHA-256 and CSV count |
| Installed CLI missing manifest | Exit 2; generic MANIFEST_INVALID JSON |
| Installed CLI init | Creates template; re-init refuses overwrite (test) |
| Security boundary tests | Reject traversal, absolute/Windows paths, symlinks (file/directory), FIFO, hidden/secret paths; no network retrieval; opt-in metadata scan; no raw exception secrets in output |

This report records local checks for the initial release candidate. Python 3.10 and 3.11, Windows/macOS and remote CI execution were not available to verify in this environment. The GitHub Actions configuration includes the 3.10–3.13 matrix; hosted execution is not part of this local verification report. Wheel building succeeds on installed tooling, which emits a deprecation warning for the backward-compatible license-file metadata. Only the project source tree and synthetic fixtures were used for the local verification. No repository publication or package-index upload was performed during those local tests. The owner has approved MIT code licensing with copyright Aziz Ur Rehman and CC0 1.0 synthetic fixtures. PyPI name availability and any package-index publication remain separate, unverified steps.


## Hosted GitHub Actions verification

The first public source commit `a2681f36e9e5b1f7c0288fe937ca9f4f7376333e` passed [GitHub Actions run 51940833772](https://github.com/ds-aziz/datareleasecheck/actions/runs/51940833772). All four Ubuntu jobs (Python 3.10, 3.11, 3.12, and 3.13) completed successfully, including package installation, unittest discovery and positive/negative CLI examples. Windows and macOS are not yet verified.

## Unreleased source checks

The follow-up source audit passed 41 tests locally on Python 3.12 and 3.13. The local test build installed successfully, and positive, negative and missing-input CLI runs returned 0, 1 and 2. New Windows and macOS CI jobs are configured; results are not yet claimed. These changes are not part of the original v0.1.0 wheel.
