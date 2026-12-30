"""Readiness rules. Source and licensing fields describe claims; never fetch URLs."""
import csv
import hashlib
import io
import os
import re
import stat
from urllib.parse import urlsplit
from .manifest import ManifestError, PathViolation, is_link_or_reparse, load_manifest, open_asset, relative_parts, safe_local
from .report import Report

SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
PLACEHOLDERS = {"unknown", "unspecified", "tbd", "n/a", "none", "unlicensed", "not sure"}
DATA_EXTENSIONS = {".csv", ".tsv", ".json", ".jsonl", ".parquet", ".feather", ".arrow",
                   ".xlsx", ".npz", ".npy", ".zip", ".tar", ".gz", ".h5", ".hdf5", ".sqlite", ".db"}
NOTICE_SIZE = 10 * 1024 * 1024
SCAN_MAX_ENTRIES = 10000
SCAN_MAX_DEPTH = 12

def _nonblank(value):
    return isinstance(value, str) and bool(value.strip())

def _source_valid(value):
    if not _nonblank(value) or any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c == "\\" for c in value):
        return False
    try:
        parsed = urlsplit(value)
        _ = parsed.port  # Invalid/non-numeric ports raise ValueError.
        return parsed.scheme.lower() in {"https", "http"} and bool(parsed.hostname) and (
            parsed.username is None and parsed.password is None)
    except ValueError:
        return False

def _measure(root, path, hash_required):
    """Count the same safely opened byte stream used for the checksum."""
    result = hashlib.sha256() if hash_required else None
    size = 0
    with open_asset(root, path) as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(block)
            if result is not None:
                result.update(block)
    return result.hexdigest() if result is not None else None, size

def _count_csv(root, path, header):
    with open_asset(root, path) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            if header:
                next(rows, None)
            return sum(1 for _ in rows)

def _check_asset(report, root, asset, location, declared):
    if not isinstance(asset, dict):
        report.add("error", "FILE_OBJECT", location, "Each file must be an object.")
        return
    path, checksum = asset.get("path"), asset.get("sha256")
    valid_path, valid_hash = True, True
    try:
        parts = relative_parts(path)
    except PathViolation:
        report.add("error", "FILE_PATH_UNSAFE", location, "Path is not an allowed local relative path.")
        valid_path = False
    if not isinstance(checksum, str) or not SHA256.fullmatch(checksum):
        report.add("error", "SHA256_REQUIRED", location, "Expected a 64-character hexadecimal SHA-256.")
        valid_hash = False
    size_bytes = asset.get("size_bytes")
    size_check = "size_bytes" in asset
    if size_check and (type(size_bytes) is not int or size_bytes < 0):
        report.add("error", "SIZE_BYTES_INVALID", location, "size_bytes must be a nonnegative integer.")
        size_check = False
    row_count = asset.get("csv_rows")
    header = asset.get("csv_header", True)
    row_check = "csv_rows" in asset
    if row_check and (type(row_count) is not int or row_count < 0):
        report.add("error", "CSV_ROWS_INVALID", location, "csv_rows must be a nonnegative integer.")
        row_check = False
    if "csv_header" in asset and type(header) is not bool:
        report.add("error", "CSV_HEADER_INVALID", location, "csv_header must be true or false.")
        row_check = False
    if "csv_header" in asset and "csv_rows" not in asset:
        report.add("error", "CSV_ROWS_REQUIRED", location, "csv_header requires csv_rows.")
    if not valid_path:
        return
    normalized = "/".join(parts)
    if normalized.casefold() in declared:
        report.add("error", "FILE_DUPLICATE", location, "File is declared more than once (case-insensitive).")
        return
    declared[normalized.casefold()] = normalized
    try:
        safe_local(root, path)
    except FileNotFoundError:
        report.add("error", "FILE_MISSING", location, "Declared file does not exist.")
        return
    except (PathViolation, OSError):
        report.add("error", "FILE_PATH_UNSAFE", location, "File or a path component is unsafe or inaccessible.")
        return
    if valid_hash or size_check:
        try:
            actual, actual_size = _measure(root, path, valid_hash)
        except (OSError, PathViolation):
            report.add("error", "FILE_READ_FAILED", location, "Could not safely read declared file.")
        else:
            if size_check and actual_size != size_bytes:
                report.add("error", "SIZE_BYTES_MISMATCH", location,
                           f"Expected {size_bytes} bytes; found {actual_size}.")
            if valid_hash:
                report.checked_files += 1
                if actual != checksum.lower():
                    report.add("error", "SHA256_MISMATCH", location, "Computed SHA-256 differs from the declaration.")
    if row_check:
        if not path.lower().endswith(".csv"):
            report.add("error", "CSV_EXTENSION_REQUIRED", location, "csv_rows is supported for .csv files only.")
            return
        try:
            actual_rows = _count_csv(root, path, header)
        except (OSError, PathViolation, UnicodeError, csv.Error):
            report.add("error", "CSV_READ_FAILED", location, "CSV could not be parsed as UTF-8 CSV.")
            return
        if actual_rows != row_count:
            report.add("error", "CSV_ROWS_MISMATCH", location, f"Expected {row_count} data records; found {actual_rows}.")

def _scan(report, root, folders, declared):
    """Explicit opt-in directory metadata scan; never read undeclared file contents."""
    visited = set()
    entries = 0
    for idx, folder in enumerate(folders):
        location = f"scan_directories[{idx}]"
        try:
            base = safe_local(root, folder, directory=True)
        except (PathViolation, OSError):
            report.add("error", "SCAN_PATH_UNSAFE", location, "Scan directory is missing, unsafe, or inaccessible.")
            continue
        stack = [(base, 0)]
        while stack:
            current, depth = stack.pop()
            key = os.path.normcase(str(current))
            if key in visited:
                continue
            visited.add(key)
            if depth > SCAN_MAX_DEPTH:
                report.add("notice", "SCAN_DEPTH_LIMIT", location, "Depth limit reached; results are incomplete.")
                continue
            try:
                relative = current.relative_to(root).as_posix()
                safe_local(root, relative, directory=True)
                paths = []
                for child in current.iterdir():
                    entries += 1
                    if entries > SCAN_MAX_ENTRIES:
                        report.add("notice", "SCAN_ENTRY_LIMIT", location, "Metadata scan entry limit reached; results are incomplete.")
                        return
                    paths.append(child)
                for child in sorted(paths, key=lambda p: p.name):
                    rel = child.relative_to(root).as_posix()
                    try:
                        relative_parts(rel)
                    except PathViolation:
                        continue
                    info = child.lstat()
                    mode = info.st_mode
                    if is_link_or_reparse(info):
                        continue
                    if stat.S_ISDIR(mode):
                        stack.append((child, depth + 1))
                    elif stat.S_ISREG(mode) and child.suffix.lower() in DATA_EXTENSIONS:
                        existing = declared.get(rel.casefold())
                        # Case-insensitive duplicate checks must not hide distinct
                        # files on a case-sensitive filesystem. Resolve only case aliases.
                        is_declared = existing == rel
                        if existing is not None and not is_declared:
                            try:
                                is_declared = child.samefile(root / existing)
                            except OSError:
                                pass
                        if not is_declared and info.st_size >= NOTICE_SIZE:
                            report.add("notice", "UNDECLARED_LARGE_DATA_FILE", location,
                                       "A data-like file of at least 10 MiB is not declared (contents not read).")
            except (OSError, PathViolation):
                report.add("notice", "SCAN_INCOMPLETE", location, "A declared scan directory was inaccessible.")

def check_manifest(manifest_path):
    report = Report()
    try:
        manifest, root = load_manifest(manifest_path)
    except (ManifestError, OSError) as exc:
        report.add("fatal", "MANIFEST_INVALID", "manifest", str(exc) if isinstance(exc, ManifestError) else "Unable to access manifest directory.")
        return report
    datasets = manifest["datasets"]
    if not datasets:
        report.add("error", "DATASETS_EMPTY", "datasets", "Declare at least one dataset.")
    seen, declared = set(), {}
    for idx, dataset in enumerate(datasets):
        location = f"datasets[{idx}]"
        report.checked_datasets += 1
        if not isinstance(dataset, dict):
            report.add("error", "DATASET_OBJECT", location, "Each dataset must be an object.")
            continue
        dataset_id = dataset.get("id")
        if not isinstance(dataset_id, str) or not ID.fullmatch(dataset_id):
            report.add("error", "DATASET_ID_REQUIRED", location, "Dataset id must be a nonempty identifier.")
        elif dataset_id.casefold() in seen:
            report.add("error", "DATASET_ID_DUPLICATE", location, "Dataset id is not unique.")
        else:
            seen.add(dataset_id.casefold())
        if not _nonblank(dataset.get("version")) or dataset["version"].strip().lower() in PLACEHOLDERS:
            report.add("error", "VERSION_REQUIRED", location, "Document an identifiable dataset version or dated snapshot.")
        if not _source_valid(dataset.get("source_url")):
            report.add("error", "SOURCE_URL_INVALID", location, "Document an explicit HTTP(S) provenance URL without credentials.")
        if not _nonblank(dataset.get("license")) or dataset["license"].strip().lower() in PLACEHOLDERS:
            report.add("error", "LICENSE_REVIEW_REQUIRED", location, "Record the dataset license or seek human clarification.")
        if not _nonblank(dataset.get("attribution")) or dataset["attribution"].strip().lower() in PLACEHOLDERS:
            report.add("error", "ATTRIBUTION_REQUIRED", location, "Provide explicit dataset attribution.")
        files = dataset.get("files")
        if not isinstance(files, list) or not files:
            report.add("error", "FILES_REQUIRED", location, "Declare at least one included file.")
            continue
        for fidx, asset in enumerate(files):
            _check_asset(report, root, asset, f"{location}.files[{fidx}]", declared)
    _scan(report, root, manifest.get("scan_directories", []), declared)
    return report
