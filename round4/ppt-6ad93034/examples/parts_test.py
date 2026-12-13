"""Tests for scripts/parts.py using synthetic PPTX-like ZIPs only."""

import hashlib
import json
import sys
import tempfile
import warnings
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import parts  # noqa: E402


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, items):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for name, data in items:
                archive.writestr(name, data)


def expect_value_error(call, *needles):
    try:
        call()
    except ValueError as exc:
        text = str(exc).lower()
        for needle in needles:
            assert needle.lower() in text, (needle, exc)
        return exc
    raise AssertionError("expected ValueError")


def names(report, key):
    return [entry["name"] for entry in report[key]]


def test_addition(tmp):
    before, after = tmp / "add-before.zip", tmp / "add-after.zip"
    put(before, [("ppt/slides/slide1.xml", b"<p/>"), ("docProps/core.xml", b"core")])
    put(
        after,
        [
            ("ppt/media/image2.png", b"two"),
            ("ppt/slides/slide1.xml", b"<p/>"),
            ("docProps/core.xml", b"core"),
            ("ppt/media/image1.png", b"one"),
        ],
    )
    report = parts.inventory(before, after)
    assert names(report, "added") == ["ppt/media/image1.png", "ppt/media/image2.png"]
    assert report["added"][0]["sha256"] == digest(b"one")
    assert report["removed"] == [] and report["changed"] == []
    assert report["unchanged"] == ["docProps/core.xml", "ppt/slides/slide1.xml"]
    assert report["counts"] == {"added": 2, "removed": 0, "changed": 0, "unchanged": 2}
    json.dumps(report)


def test_removal(tmp):
    before, after = tmp / "remove-before.zip", tmp / "remove-after.zip"
    put(before, [("ppt/notesSlides/notesSlide1.xml", b"note"), ("docProps/core.xml", b"core")])
    put(after, [("docProps/core.xml", b"core")])
    report = parts.inventory(before, after)
    assert names(report, "removed") == ["ppt/notesSlides/notesSlide1.xml"]
    assert report["removed"][0]["sha256"] == digest(b"note")
    assert report["added"] == [] and report["changed"] == []
    assert report["unchanged"] == ["docProps/core.xml"]


def test_byte_change(tmp):
    before, after = tmp / "change-before.zip", tmp / "change-after.zip"
    put(before, [("ppt/slides/slide1.xml", b"<p>before</p>")])
    put(after, [("ppt/slides/slide1.xml", b"<p>after</p>")])
    report = parts.inventory(before, after)
    assert names(report, "changed") == ["ppt/slides/slide1.xml"]
    entry = report["changed"][0]
    assert entry["before_sha256"] == digest(b"<p>before</p>")
    assert entry["after_sha256"] == digest(b"<p>after</p>")
    assert report["added"] == [] and report["removed"] == [] and report["unchanged"] == []


def test_exact_duplicate_fails_closed(tmp):
    path = tmp / "exact-duplicate.zip"
    put(
        path,
        [
            ("ppt/slides/slide1.xml", b"first"),
            ("ppt/slides/slide1.xml", b"second"),
        ],
    )
    expect_value_error(lambda: parts.inventory(path, path), "duplicate")


def test_case_insensitive_duplicate_fails_closed(tmp):
    path = tmp / "alias-duplicate.zip"
    put(
        path,
        [
            ("ppt/media/image1.png", b"lower"),
            ("ppt/media/Image1.png", b"upper"),
        ],
    )
    expect_value_error(lambda: parts.inventory(path, path), "case-insensitive")


def test_unsafe_paths_fail_closed(tmp):
    unsafe = (
        "../escape.xml",
        "/absolute.xml",
        "C:/drive.xml",
        "ppt\\slide.xml",
        "ppt//slide.xml",
        "ppt/./slide.xml",
    )
    for index, name in enumerate(unsafe):
        path = tmp / ("unsafe-%d.zip" % index)
        if chr(92) in name:
            # Windows converts a backslash on write. Keep the literal member name in this fixture.
            clean=name.replace(chr(92),'/')
            put(path, [(clean,b'x')])
            path.write_bytes(path.read_bytes().replace(clean.encode(),name.encode()))
        else:
            put(path, [(name,b'x')])
        expect_value_error(lambda p=path: parts.inventory(p, p), "unsafe")


def test_guard_requires_exact_approved_paths(tmp):
    before, after = tmp / "guard-before.zip", tmp / "guard-after.zip"
    put(
        before,
        [
            ("ppt/media/image1.png", b"old"),
            ("docProps/core.xml", b"core"),
            ("ppt/notesSlides/notesSlide1.xml", b"note"),
        ],
    )
    put(
        after,
        [
            ("ppt/media/image1.png", b"new"),
            ("docProps/core.xml", b"core"),
            ("ppt/slides/slide1.xml", b"<p/>"),
        ],
    )
    report = parts.inventory(before, after)
    allowed = {
        "ppt/media/image1.png",
        "ppt/slides/slide1.xml",
        "ppt/notesSlides/notesSlide1.xml",
    }
    assert parts.guard(report, allowed) is report
    expect_value_error(lambda: parts.guard(report, set()), "unapproved")
    expect_value_error(
        lambda: parts.guard(report, allowed - {"ppt/media/image1.png"}), "unapproved"
    )
    # Literal '*' is not a glob and must not approve anything.
    expect_value_error(lambda: parts.guard(report, {"ppt/media/*.png"}), "unapproved")
    # Case-sensitive exact match only.
    wrong_case = (allowed - {"ppt/media/image1.png"}) | {"PPT/media/image1.png"}
    expect_value_error(lambda: parts.guard(report, wrong_case), "unapproved")


def test_guard_allows_unchanged_with_empty_allowlist(tmp):
    path = tmp / "same.zip"
    put(path, [("docProps/core.xml", b"core")])
    report = parts.inventory(path, path)
    assert parts.guard(report, set()) is report


def test_guard_rejects_fatal_report_flags(tmp):
    for key in ("duplicates", "case_insensitive_duplicates", "unsafe_paths"):
        expect_value_error(lambda k=key: parts.guard({k: ["x"]}, []), key)


def test_guard_rechecks_names_in_handcrafted_report(tmp):
    expect_value_error(
        lambda: parts.guard({"changed": [{"name": "../escape.xml"}]}, {"safe.xml"}),
        "unsafe",
    )
    expect_value_error(
        lambda: parts.guard({"added": ["Part.xml", "part.xml"]}, {"Part.xml", "part.xml"}),
        "case-insensitive",
    )


def test_harmless_xml_rewrite_needs_exact_allowlist(tmp):
    before, after = tmp / "xml-before.zip", tmp / "xml-after.zip"
    put(before, [("ppt/slides/slide1.xml", b"<p a='1'/>")])
    put(after, [("ppt/slides/slide1.xml", b"<p  a='1' />")])
    report = parts.inventory(before, after)
    assert names(report, "changed") == ["ppt/slides/slide1.xml"]
    assert parts.guard(report, {"ppt/slides/slide1.xml"}) is report
    expect_value_error(lambda: parts.guard(report, set()), "unapproved")


def main():
    tests = (
        test_addition,
        test_removal,
        test_byte_change,
        test_exact_duplicate_fails_closed,
        test_case_insensitive_duplicate_fails_closed,
        test_unsafe_paths_fail_closed,
        test_guard_requires_exact_approved_paths,
        test_guard_allows_unchanged_with_empty_allowlist,
        test_guard_rejects_fatal_report_flags,
        test_guard_rechecks_names_in_handcrafted_report,
        test_harmless_xml_rewrite_needs_exact_allowlist,
    )
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for test in tests:
            test(tmp)
    print("parts_test PASS (%d tests)" % len(tests))


if __name__ == "__main__":
    main()
