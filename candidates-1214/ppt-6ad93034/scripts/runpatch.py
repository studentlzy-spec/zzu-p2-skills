"""Safe literal text replacement inside one PowerPoint TextFrame.

Only direct ``<a:r>`` runs (and their ``<a:t>`` text nodes) are edited.  Run
formatting, hyperlink XML and all other XML are left untouched.  A needle may
span adjacent runs of a single paragraph, but not a soft break, field, other
non-run content, a paragraph boundary, or hyperlinked text.

Distribution policy: the unchanged common prefix and suffix of ``before`` and
``after`` stay in their original runs.  Only the differing middle is removed;
the replacement middle is inserted into the run containing the first changed
character (or appended to the last character's run when the change is at the
very end).  Other affected runs are shortened/emptied as needed.

All validation/computation happens before any XML is written.  A write failure
rolls back already-written text nodes before re-raising.
"""

from pptx.oxml.ns import qn

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_BAD_BREAKS = set("\n\r\v\f\u2028\u2029")


def _run_text(r):
    t = r.find(qn("a:t"))
    return t.text if t is not None and t.text is not None else ""


def _is_linked(r):
    rPr = r.find(qn("a:rPr"))
    if rPr is None:
        return False
    return (
        rPr.find(qn("a:hlinkClick")) is not None
        or rPr.find(qn("a:hlinkMouseOver")) is not None
    )


def _set_t(t, text):
    t.text = text
    if text != text.strip():
        t.set(XML_SPACE, "preserve")


def _paragraph_info(paragraph):
    """Return (runs, joinable, starts, texts) for one paragraph.

    ``joinable[i]`` is True when run i and run i+1 are adjacent with no other
    paragraph child (soft break, field, ...) between them.
    """
    p = paragraph._p
    runs = []
    joinable = []
    last = None
    barrier = False
    for child in p.iterchildren():
        if child.tag == qn("a:r"):
            runs.append(child)
            if last is not None:
                joinable.append(not barrier)
            last = len(runs) - 1
            barrier = False
        else:
            barrier = True
    starts = []
    texts = []
    pos = 0
    for r in runs:
        text = _run_text(r)
        starts.append(pos)
        texts.append(text)
        pos += len(text)
    return runs, joinable, starts, texts


def _locate_char(starts, texts, pos):
    for i, (start, text) in enumerate(zip(starts, texts)):
        if start <= pos < start + len(text):
            return i, pos - start
    raise ValueError("internal error: character position not found")


def _all_occurrences(haystack, needle):
    found = []
    start = 0
    while True:
        i = haystack.find(needle, start)
        if i < 0:
            return found
        found.append(i)
        start = i + 1  # include overlapping occurrences


def _affixes(before, after):
    n = min(len(before), len(after))
    prefix = 0
    while prefix < n and before[prefix] == after[prefix]:
        prefix += 1
    suffix = 0
    limit = n - prefix
    while (
        suffix < limit
        and before[len(before) - 1 - suffix] == after[len(after) - 1 - suffix]
    ):
        suffix += 1
    return prefix, suffix


def replace_in_frame(tf, before, after):
    """Replace exactly one literal ``before`` with ``after`` in ``tf``.

    Returns a JSON-compatible dict with ``before``, ``after``,
    ``paragraph_index`` and ``touched`` (frame-wide run indices actually
    written).  Raises ``ValueError`` for empty needles, line breaks in the
    replacement, and no/ambiguous/unsafe matches.  Identical before/after is a
    no-op with an empty ``touched`` list.
    """
    if not isinstance(before, str) or not before:
        raise ValueError("before must be a non-empty string")
    if not isinstance(after, str):
        raise ValueError("after must be a string")
    bad = _BAD_BREAKS.intersection(after)
    if bad:
        raise ValueError("replacement must not contain line breaks")

    raw = []  # (paragraph_index, match_start, match_end, info, base_run_index)
    base = 0
    for pi, paragraph in enumerate(tf.paragraphs):
        runs, joinable, starts, texts = _paragraph_info(paragraph)
        haystack = "".join(texts)
        for i in _all_occurrences(haystack, before):
            raw.append((pi, i, i + len(before), (runs, joinable, starts, texts), base))
        base += len(runs)

    if not raw:
        raise ValueError("needle not found: %r" % (before,))
    if len(raw) > 1:
        raise ValueError(
            "ambiguous match: %d occurrences (including overlaps)" % len(raw)
        )

    pi, match_start, match_end, (runs, joinable, starts, texts), base = raw[0]
    start_run, _ = _locate_char(starts, texts, match_start)
    end_run, _ = _locate_char(starts, texts, match_end - 1)

    for j in range(start_run, end_run):
        if not joinable[j]:
            raise ValueError(
                "target spans a soft break, field or other non-run content "
                "in paragraph %d" % pi
            )
    for r in runs[start_run : end_run + 1]:
        if _is_linked(r):
            raise ValueError(
                "target touches hyperlinked text in paragraph %d; unsafe" % pi
            )

    prefix, suffix = _affixes(before, after)
    remove_from = match_start + prefix
    remove_to = match_end - suffix
    middle = after[prefix : len(after) - suffix]

    if remove_from == remove_to and not middle:
        return {
            "before": before,
            "after": after,
            "paragraph_index": pi,
            "touched": [],
        }

    if remove_from < match_end:
        insert_run, _ = _locate_char(starts, texts, remove_from)
    else:
        insert_run, _ = _locate_char(starts, texts, remove_from - 1)

    touched = {insert_run}
    for i, (start, text) in enumerate(zip(starts, texts)):
        end = start + len(text)
        if max(remove_from, start) < min(remove_to, end):
            touched.add(i)

    changes = []
    for i in sorted(touched):
        start, text = starts[i], texts[i]
        end = start + len(text)
        a = max(remove_from, start)
        b = min(remove_to, end)
        new_text = (
            text[: a - start]
            + (middle if i == insert_run else "")
            + text[b - start :]
        )
        if new_text != text:
            t = runs[i].find(qn("a:t"))
            if t is None:
                raise ValueError("cannot write to run without a:t")
            changes.append((i, t, new_text))

    backup = []
    try:
        for _, t, new_text in changes:
            backup.append((t, t.text, t.get(XML_SPACE)))
            _set_t(t, new_text)
    except Exception:
        for t, old_text, old_space in reversed(backup):
            t.text = old_text
            if old_space is None:
                t.attrib.pop(XML_SPACE, None)
            else:
                t.set(XML_SPACE, old_space)
        raise

    return {
        "before": before,
        "after": after,
        "paragraph_index": pi,
        "touched": [base + i for i, _, _ in changes],
    }


def _selftest():
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    tf = slide.shapes.add_textbox(
        Inches(1), Inches(1), Inches(4), Inches(2)
    ).text_frame

    p = tf.paragraphs[0]
    r1 = p.add_run()
    r1.text = "The "
    r1.font.italic = True
    r2 = p.add_run()
    r2.text = "quick brown"
    r2.font.bold = True
    r3 = p.add_run()
    r3.text = " fox"
    r3.font.underline = True

    result = replace_in_frame(tf, "brown fox", "red cat")
    assert result["touched"] == [1, 2], result
    assert p.text == "The quick red cat", p.text
    assert r1.font.italic and r2.font.bold and r3.font.underline
    assert r2.text == "quick red cat" and r3.text == ""

    # Common suffix kept in the original (second) run.
    p2 = tf.add_paragraph()
    a = p2.add_run()
    a.text = "ab"
    a.font.bold = True
    b = p2.add_run()
    b.text = "cd"
    b.font.italic = True
    result = replace_in_frame(tf, "abcd", "abXd")
    assert result["touched"] == [4], result
    assert p2.text == "abXd", p2.text
    assert a.text == "ab" and b.text == "Xd"
    assert a.font.bold and b.font.italic

    # A needle spanning a soft break must be rejected.
    p3 = tf.add_paragraph()
    p3.add_run().text = "foo"
    p3.add_line_break()
    p3.add_run().text = "bar"
    try:
        replace_in_frame(tf, "foobar", "x")
        raise AssertionError("expected soft-break rejection")
    except ValueError as exc:
        assert "spans" in str(exc), exc

    # Empty needle, bad replacement and ambiguity.
    for needle, repl, reason in [
        ("", "x", "empty"),
        ("The", "a\nb", "line break"),
    ]:
        try:
            replace_in_frame(tf, needle, repl)
            raise AssertionError("expected rejection: " + reason)
        except ValueError:
            pass

    tf2 = slide.shapes.add_textbox(
        Inches(1), Inches(4), Inches(2), Inches(1)
    ).text_frame
    tf2.paragraphs[0].add_run().text = "aa"
    try:
        replace_in_frame(tf2, "a", "b")
        raise AssertionError("expected ambiguity rejection")
    except ValueError as exc:
        assert "ambiguous" in str(exc), exc

    print("runpatch selftest OK")


if __name__ == "__main__":
    _selftest()
