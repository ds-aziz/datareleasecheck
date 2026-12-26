"""Command-line interface; reports never echo source URLs, file contents or secrets."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__
from .checks import check_manifest
from .report import Report

EXAMPLE = {
    "schema_version": 1,
    "datasets": [{
        "id": "example-dataset",
        "version": "replace-with-version",
        "source_url": "https://example.org/dataset",
        "license": "unknown",
        "attribution": "",
        "files": [{"path": "data/example.csv", "sha256": "", "csv_rows": 0}]
    }],
    "scan_directories": []
}

def main(argv=None):
    parser = argparse.ArgumentParser(prog="datarelease", description="Check locally declared dataset release metadata and integrity.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Create a template manifest; scan nothing.")
    init.add_argument("path", nargs="?", default="release-manifest.json")
    check = commands.add_parser("check", help="Validate a local manifest.")
    check.add_argument("path")
    check.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    if args.command == "init":
        try:
            with Path(args.path).open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(EXAMPLE, indent=2) + "\n")
        except OSError:
            print("Error: unable to create manifest; existing files are never overwritten.", file=sys.stderr)
            return 2
        print("Manifest template created. Replace placeholders before running check.")
        return 0
    try:
        report = check_manifest(args.path)
    except Exception:
        report = Report()
        report.add("fatal", "CHECK_FAILED", "manifest", "Unexpected local validation error.")
    print(report.render(args.format))
    return report.exit_code
