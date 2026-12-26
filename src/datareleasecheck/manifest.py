"""Manifest loading and safe relative-path handling. No network operations."""
import json
import os
from pathlib import Path, PurePosixPath
import stat

MAX_MANIFEST_BYTES = 2 * 1024 * 1024

class ManifestError(ValueError):
    pass

class PathViolation(ValueError):
    pass

def _pairs(items):
    output = {}
    for key, value in items:
        if key in output:
            raise ManifestError("Duplicate JSON key.")
        output[key] = value
    return output

def _invalid_constant(_value):
    raise ManifestError("Non-finite JSON number is invalid.")

def is_link_or_reparse(info):
    # Windows junctions/reparse points existed before Path.is_junction() in 3.12.
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )

def load_manifest(path):
    path = Path(path)
    try:
        info = path.lstat()
        if is_link_or_reparse(info) or not stat.S_ISREG(info.st_mode):
            raise ManifestError("Manifest must be a regular file, not a symbolic link.")
        with path.open("rb") as stream:
            content = stream.read(MAX_MANIFEST_BYTES + 1)
    except OSError as exc:
        raise ManifestError("Unable to open the manifest.") from exc
    if len(content) > MAX_MANIFEST_BYTES:
        raise ManifestError("Manifest exceeds the 2 MiB size limit.")
    try:
        result = json.loads(content.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_constant=_invalid_constant)
    except (UnicodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ManifestError("Manifest is not valid UTF-8 JSON or contains ambiguous values.") from exc
    if not isinstance(result, dict):
        raise ManifestError("Manifest must be a JSON object.")
    if type(result.get("schema_version")) is not int or result["schema_version"] != 1:
        raise ManifestError("schema_version must be the integer 1.")
    if not isinstance(result.get("datasets"), list):
        raise ManifestError("datasets must be a list.")
    if "scan_directories" in result and not isinstance(result["scan_directories"], list):
        raise ManifestError("scan_directories must be a list.")
    return result, path.parent.resolve(strict=True)

def relative_parts(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise PathViolation("Expected a nonempty relative POSIX path.")
    if any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value) or "\\" in value or ":" in value:
        raise PathViolation("Control characters, drive names, and backslashes are forbidden.")
    parts = value.split("/")
    if any(p in {"", ".", ".."} for p in parts) or PurePosixPath(value).is_absolute():
        raise PathViolation("Absolute, empty, dot, and parent path components are forbidden.")
    # Reject Windows aliases/device names on every platform.
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)),
                *(f"LPT{i}" for i in range(1,10))}
    if any(p.endswith((" ", ".")) or p.split(".")[0].upper() in reserved for p in parts):
        raise PathViolation("Ambiguous or reserved path component.")
    # Hidden directories and common secret filenames are not release assets.
    if any(p.startswith(".") or p.lower() in {"id_rsa", "id_ed25519", "credentials.json",
                                               "secrets.json", "private_key.pem"} for p in parts):
        raise PathViolation("Hidden or common secret paths are excluded from release checks.")
    return parts

def safe_local(root, value, directory=False):
    parts = relative_parts(value)
    target = root
    for index, part in enumerate(parts):
        target = target / part
        try:
            info = target.lstat()
            mode = info.st_mode
        except FileNotFoundError:
            raise
        except OSError as exc:
            raise PathViolation("Path is inaccessible.") from exc
        if is_link_or_reparse(info):
            raise PathViolation("Symbolic links and junctions are forbidden.")
        is_final = index == len(parts) - 1
        if not is_final or directory:
            if not stat.S_ISDIR(mode):
                raise PathViolation("A path component is not a directory.")
        elif not stat.S_ISREG(mode):
            raise PathViolation("Dataset assets must be regular files.")
    try:
        target.resolve(strict=True).relative_to(root)
    except (ValueError, OSError) as exc:
        raise PathViolation("Path escapes the manifest directory.") from exc
    return target

def open_asset(root, value):
    """Read only explicitly declared regular files; protect POSIX traversal by directory fds."""
    target = safe_local(root, value)
    if os.name == "posix" and os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"):
        parts = relative_parts(value)
        parent_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in parts[:-1]:
                fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             dir_fd=parent_fd)
                os.close(parent_fd)
                parent_fd = fd
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=parent_fd)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise PathViolation("Dataset assets must be regular files.")
                stream = os.fdopen(fd, "rb")
            except BaseException:
                os.close(fd)
                raise
            return stream
        finally:
            os.close(parent_fd)
    # Portable fallback: reject links and require containment before opening.
    stream = target.open("rb")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise PathViolation("Dataset assets must be regular files.")
    return stream
