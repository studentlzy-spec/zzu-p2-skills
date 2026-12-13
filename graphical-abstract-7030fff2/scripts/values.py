"""Verify numeric series rows against their CSV/TSV evidence sources."""
import csv, hashlib, io, pathlib
from decimal import Decimal, InvalidOperation
_NULLS = {"", "nan", "na", "n/a", "null", "none", "-"}
def _table(root, rel):
    if not isinstance(rel, str) or not rel.strip():
        return None, None, ["missing file reference"]
    try:
        target = (root / rel).resolve()
        target.relative_to(root.resolve())
    except (ValueError, OSError):
        return None, None, ["path escapes root"]
    if not target.is_file():
        return None, None, ["source file not found"]
    data = target.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, sha, ["source bytes are not valid UTF-8"]
    try:
        delim = csv.Sniffer().sniff(text[:4096], delimiters=",\t").delimiter
    except csv.Error:
        delim = "\t" if pathlib.PurePath(rel).suffix.lower() in (".tsv", ".tab") else ","
    return list(csv.reader(io.StringIO(text), delimiter=delim)), sha, []
def _decimal(value):
    text = "" if value is None else str(value).strip()
    if text.lower() in _NULLS:
        return None
    try:
        num = Decimal(text)
    except InvalidOperation:
        return None
    return num if num.is_finite() else None
def _index(header, name, local, field):
    if name in (None, ""):
        return None
    hits = [i for i, h in enumerate(header) if h.strip() == str(name)]
    if len(hits) == 1:
        return hits[0]
    local.append("%s %r %s" % (field, name, "ambiguous" if hits else "not found"))
    return None
def _cell(entry, b, header, cells, src, local):
    i = _index(header, src.get("column"), local, "column")
    li = _index(header, src.get("label_column"), local, "label_column")
    ui = _index(header, src.get("unit_column"), local, "unit_column")
    raw, lb, ub = [cells[j] if j is not None and j < len(cells) else None for j in (i, li, ui)]
    b["raw"], b["label"], b["unit"] = raw, lb, ub
    if raw is None:
        local.append("missing evidence for column %r" % src.get("column"))
        return
    if raw != raw.strip() or any(ord(c) < 32 or c == "\ufffd" for c in raw):
        local.append("suspicious bytes in cell")
    want, got = _decimal(entry.get("value")), _decimal(raw)
    if want is None:
        local.append("invalid value %r" % entry.get("value"))
    elif got is None:
        local.append("non-numeric cell %r" % raw)
    elif want != got:
        local.append("numeric mismatch: expected %s got %s" % (want, got))
    for expected, actual, field in ((entry.get("label"), lb, "label_column"), (entry.get("unit"), ub, "unit_column")):
        if src.get(field) and (not actual or str(expected) != actual):
            local.append("%s mismatch: %r != %r" % (field[:-7], expected, actual))
def verify_series(rows, root):
    out = {"issues": [], "bindings": [], "by_cell": {}}
    root = root if isinstance(root, pathlib.Path) else pathlib.Path(root)
    if not isinstance(rows, list):
        return {"issues": ["rows must be a list"], "bindings": [], "by_cell": {}}
    for entry in rows:
        if not isinstance(entry, dict):
            out["issues"].append("entry is not a mapping")
            continue
        raw_src, rid = entry.get("source"), entry.get("id")
        src = raw_src if isinstance(raw_src, dict) else {}
        file, row, col = src.get("file"), src.get("row"), src.get("column")
        b = {"id": rid, "file": file, "row": row, "column": col, "sha256": None, "raw": None, "unit": None, "label": None}
        out["bindings"].append(b)
        local = [] if isinstance(raw_src, dict) else ["missing source"]
        if rid is None:
            local.append("missing id")
        miss = [f for f in ("file", "row", "column") if src.get(f) in (None, "")]
        if miss:
            local.append("missing source " + ", ".join(miss))
        if not isinstance(row, int) or isinstance(row, bool) or row < 1:
            local.append("source.row must be a positive integer")
        try:table, b["sha256"], extra = _table(root, file)
        except (csv.Error,OSError) as exc: table,extra=None,[str(exc)]
        if src.get('sha256') and src['sha256']!=b["sha256"]:local.append("source version changed")
        if not table:local.append("no readable source rows")
        local.extend(extra)
        if table:
            head = [h.strip() for h in table[0]]
            local += ["duplicate header %r" % n for n in sorted({n for n in head if head.count(n) > 1})]
            if isinstance(row, int) and not isinstance(row, bool) and row >= 1:
                if row >= len(table):
                    local.append("row %d not present" % row)
                else:
                    _cell(entry, b, table[0], table[row], src, local)
        key = "%s:%s:%s" % (file, row, col)
        out["by_cell"].setdefault(key, []).append(rid)
        b["issues"]=local
        out["issues"].extend("%s: %s" % (key, m) for m in local)
    return out
