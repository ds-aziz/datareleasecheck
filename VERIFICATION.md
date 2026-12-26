# Verification

## Current patch candidate (0.1.1)

The wheel was built from the patch candidate and tested after installation in a clean virtual environment.

| Check | Observed result |
|---|---|
| Local Python 3.12 and 3.13 unit tests | 41 passed on each |
| Fresh wheel installation | Success |
| Installed CLI version | 0.1.1 |
| Valid synthetic fixture | Exit 0; no errors |
| Invalid synthetic fixture | Exit 1; four validation errors |
| Missing manifest | Exit 2 |
| Wheel SHA-256 | `9d9d9db52e13a299c6b1e31cad41508b8c9c27eda9cdefbd6b37cdfcf06c1181` |

The hosted [cross-platform CI run](https://github.com/ds-aziz/datareleasecheck/actions/runs/51944181424) passed all six jobs on the preceding source revision `15666f676a70c8bcf967fa370747dd49aa58896e`: Ubuntu Python 3.10–3.13, Windows Python 3.10, and macOS Python 3.13. This revision includes the validation fixes and CSV checkout-byte fix. The patch candidate changes the version, test expectation and release documentation; the exact release revision will have its own CI run.

A Git checkout with `core.autocrlf=true` previously changed the example CSV checksum. The new `.gitattributes` keeps the byte-for-byte fixture intact. The corrected Windows job passed.

## Initial release (0.1.0)

The initial source [CI run](https://github.com/ds-aziz/datareleasecheck/actions/runs/51940833772) passed four Ubuntu jobs on Python 3.10–3.13. The original 0.1.0 wheel remains unchanged. The new patch is separate.

Only synthetic fixtures were used for tests. No PyPI publication or independent certification of dataset rights, provenance, privacy, or scientific validity is claimed.
