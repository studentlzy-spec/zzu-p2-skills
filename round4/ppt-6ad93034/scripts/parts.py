"""Raw-byte inventory of every part in a PPTX ZIP plus an exact-path guard.

``inventory(before, after)`` hashes each archive member exactly as stored and
returns sorted added, removed, byte-changed and unchanged parts.  Duplicate
member names (exact or case-insensitive) and unsafe archive paths raise
``ValueError`` before a report is trusted.  ``guard(report, allowed)`` rejects
any difference outside an exact path allow-list; it never expands globs.
Callers may approve harmless XML rewrites by naming the affected part exactly,
which keeps the existing editor's save contract intact.
"""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

_SYMLINK = 0o120000


def _source_bytes(source):
    if isinstance(source, (bytes, bytearray, memoryview)):
        return bytes(source)
    if hasattr(source, "read"):
        data = source.read()
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise ValueError("source must yield bytes")
        return bytes(data)
    return Path(source).read_bytes()


def _path_problem(name):
    if not isinstance(name, str) or not name:
        return "empty name"
    if "\x00" in name:
        return "NUL byte"
    if name.startswith(("/", "\\")):
        return "absolute path"
    if len(name) > 1 and name[1] == ":" and name[0].isalpha():
        return "drive-qualified path"
    if "\\" in name:
        return "backslash separator"
    if any(part in ("", ".", "..") for part in name.split("/")):
        return "empty, dot or parent segment"
    return None


def _is_symlink(info):
    return (info.external_attr >> 16) & 0o170000 == _SYMLINK


def _problems(infos):
    names = [info.filename for info in infos]
    found = []

    exact = {}
    for name in names:
        exact[name] = exact.get(name, 0) + 1
    duplicates = sorted(name for name, count in exact.items() if count > 1)
    if duplicates:
        found.append("duplicate name(s): " + ", ".join(duplicates))

    folded = {}
    for name in set(names):
        folded.setdefault(name.casefold(), []).append(name)
    aliases = sorted(sorted(group) for group in folded.values() if len(group) > 1)
    if aliases:
        found.append(
            "case-insensitive duplicate(s): "
            + "; ".join(" / ".join(group) for group in aliases)
        )

    unsafe = []
    for info in infos:
        why = _path_problem(info.orig_filename) or _path_problem(info.filename)
        if why:
            unsafe.append("%r (%s)" % (info.filename, why))
        elif _is_symlink(info):
            unsafe.append("%r (symlink)" % info.filename)
    if unsafe:
        found.append("unsafe path(s): " + ", ".join(unsafe))
    return found


def _scan(source, label):
    data = _source_bytes(source)
    try:
        with ZipFile(BytesIO(data)) as archive:
            infos = archive.infolist()
            problems = _problems(infos)
            if problems:
                raise ValueError(
                    "%s archive rejected: %s" % (label, "; ".join(problems))
                )
            digests = {}
            for info in infos:
                digests[info.filename] = sha256(archive.read(info)).hexdigest()
            return data, digests
    except BadZipFile as exc:
        raise ValueError("%s is not a readable PPTX ZIP: %s" % (label, exc)) from exc


def inventory(before, after):
    """Compare every ZIP member by raw bytes and return a JSON-safe report.

    ``added`` and ``removed`` entries are ``{"name", "sha256"}`` dicts;
    ``changed`` entries carry both ``before_sha256`` and ``after_sha256``;
    ``unchanged`` is a sorted list of names.  Duplicate or unsafe member names
    in either archive fail closed with ``ValueError``.
    """
    left_data, left = _scan(before, "before")
    right_data, right = _scan(after, "after")

    left_names, right_names = set(left), set(right)
    added = sorted(right_names - left_names)
    removed = sorted(left_names - right_names)
    common = sorted(left_names & right_names)
    changed = [name for name in common if left[name] != right[name]]
    unchanged = [name for name in common if left[name] == right[name]]

    report = {
        "before_sha256": sha256(left_data).hexdigest(),
        "after_sha256": sha256(right_data).hexdigest(),
        "part_count": {"before": len(left), "after": len(right)},
        "added": [{"name": name, "sha256": right[name]} for name in added],
        "removed": [{"name": name, "sha256": left[name]} for name in removed],
        "changed": [
            {
                "name": name,
                "before_sha256": left[name],
                "after_sha256": right[name],
            }
            for name in changed
        ],
        "unchanged": unchanged,
    }
    report["counts"] = {
        key: len(report[key]) for key in ("added", "removed", "changed", "unchanged")
    }
    return report


def _report_names(entries, key):
    names = []
    if entries is None:
        return names
    if not isinstance(entries, list):
        raise ValueError("report[%r] must be a list" % key)
    for entry in entries:
        if isinstance(entry, str):
            name = entry
        elif isinstance(entry, dict) and isinstance(entry.get("name"), str):
            name = entry["name"]
        else:
            raise ValueError("report[%r] has a malformed entry" % key)
        names.append(name)
    return names


def _allowed_set(allowed):
    if allowed is None:
        return set()
    if isinstance(allowed, str):
        values = [allowed]
    elif isinstance(allowed, dict):
        values = list(allowed)
    else:
        try:
            values = list(allowed)
        except TypeError as exc:
            raise ValueError(
                "allowed must be an iterable of exact part names"
            ) from exc
    names = set()
    for value in values:
        if not isinstance(value, str) or not value:
            raise ValueError("allowed entries must be non-empty strings")
        why = _path_problem(value)
        if why:
            raise ValueError("unsafe allowed part %r: %s" % (value, why))
        names.add(value)
    return names


def guard(report, allowed):
    """Reject any added/removed/changed part not exactly named in ``allowed``.

    ``allowed`` is an iterable of exact ZIP member names (or a mapping whose
    keys are names).  Globs are treated literally, never expanded.  Duplicate,
    case-alias or unsafe names are rejected even when they appear in the
    allow-list.  The report is returned on success for convenient chaining.
    """
    if not isinstance(report, dict):
        raise ValueError("report must be an inventory dict")
    for key in (
        "duplicates",
        "duplicate_names",
        "exact_duplicates",
        "case_insensitive_duplicates",
        "casefold_duplicates",
        "unsafe",
        "unsafe_paths",
    ):
        if report.get(key):
            raise ValueError("inventory reports %s; refusing to continue" % key)

    allowed_names = _allowed_set(allowed)
    changed = set()
    for key in ("added", "removed", "changed"):
        changed.update(_report_names(report.get(key), key))

    unsafe = sorted(name for name in changed if _path_problem(name))
    if unsafe:
        raise ValueError("unsafe changed part(s): " + ", ".join(unsafe))

    folded = {}
    for name in changed:
        folded.setdefault(name.casefold(), []).append(name)
    aliases = sorted(sorted(group) for group in folded.values() if len(group) > 1)
    if aliases:
        raise ValueError(
            "case-insensitive duplicate changed part(s): "
            + "; ".join(" / ".join(group) for group in aliases)
        )

    unapproved = sorted(changed - allowed_names)
    if unapproved:
        raise ValueError("unapproved part(s): " + ", ".join(unapproved))
    return report
