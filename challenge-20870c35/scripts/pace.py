"""Estimate (not measure) speech load from speaker notes (mixed Chinese/English)."""
import re, math

_STAGE = re.compile(r"\[[^\]]*\]|\u3010[^\u3011]*\u3011|\{[^}]*\}")
_HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-]*")


def _text(value):
    return _STAGE.sub(" ", value) if isinstance(value, str) else None


def _counts(text):
    return len(_HAN.findall(text)), len(_WORD.findall(_HAN.sub(" ", text)))


def _num(value, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value):return None
    return float(value) if minimum is None or value >= minimum else None


def _pace(value, default):
    number = _num(value, minimum=1e-9)
    return number if number else default


def estimate(plan: dict) -> dict:
    """Estimate speech duration per page from notes/transition text."""
    issues, advice, rows = [], [], []
    if not isinstance(plan, dict):
        return {"issues": ["plan must be a dict"], "per_page": [], "total_budget": 0.0,
                "projected_seconds": 0.0, "advice": []}
    pace = plan.get("pace")
    if not isinstance(pace, dict):
        if pace is not None:
            issues.append("pace must be a dict; using defaults")
        pace = {}
    han_per_min = _pace(pace.get("han_per_min"), 240.0)
    words_per_min = _pace(pace.get("words_per_min"), 130.0)
    slides = plan.get("slides")
    if not isinstance(slides, list):
        if slides is not None:
            issues.append("slides must be a list")
        slides = []

    def field(page, name, value, default=None):
        if value is None:
            return default
        result = _num(value, 0.0)
        if result is None:
            issues.append("page %d: bad %s" % (page, name))
            return default
        return result

    projected = summed = 0.0
    for index, slide in enumerate(slides, 1):
        if not isinstance(slide, dict):
            issues.append("page %d: slide must be a dict" % index); continue
        backup = bool(slide.get("backup", False))
        notes, transition = _text(slide.get("notes", "")), _text(slide.get("transition", ""))
        if notes is None or transition is None:
            issues.append("page %d: notes/transition must be strings" % index)
            notes, transition = notes or "", transition or ""
        han, words = _counts(notes + " " + transition)
        model = han / han_per_min * 60.0 + words / words_per_min * 60.0
        pause = field(index, "pause_seconds", slide.get("pause_seconds"), 0.0)
        budget = field(index, "seconds", slide.get("seconds"))
        measured = field(index, "measured_seconds", slide.get("measured_seconds"))
        if measured is not None and measured<=0:issues.append(f"page {index}: expected a positive rehearsal duration")
        model_total = model + pause
        chosen, source = (measured, "timed") if measured is not None else (model_total, "model")
        overrun = model_overrun = None
        if budget is not None:
            overrun, model_overrun = chosen - budget, model_total - budget
            if measured is not None and overrun > 0 and not backup:
                issues.append("page %d: measured overrun %.1fs" % (index, overrun))
            elif measured is None and model_overrun > 0:
                advice.append("page %d: conservative estimate %.1fs over budget" % (index, model_overrun))
        rows.append({"page": index, "backup": backup, "budget": budget,
                     "estimate_seconds": round(model_total, 1), "chosen_seconds": round(chosen, 1),
                     "source": source, "han": han, "words": words,
                     "overrun_seconds": None if overrun is None else round(overrun, 1),
                     "model_overrun_seconds": None if model_overrun is None else round(model_overrun, 1)})
        if not backup:
            summed += budget or 0.0
            projected += chosen

    raw = plan.get("seconds")
    total_budget = summed
    if raw is None:
        advice.append("no top-level seconds; budget derived from slide budgets")
    else:
        supplied = _num(raw, 0.0)
        if supplied is None:
            issues.append("seconds must be a non-negative number")
        else:
            total_budget = supplied
            if projected > supplied:
                advice.append("projected %.1fs exceeds main budget %.1fs" % (projected, supplied))
            elif supplied - projected <= 5.0:
                advice.append("projected within %.1fs of main budget" % (supplied - projected))
    if not rows:
        advice.append("no slides provided")
    elif any(r["budget"] is None for r in rows if not r["backup"]):
        advice.append("some non-backup slides lack a budget")
    return {"issues": issues, "per_page": rows, "total_budget": round(total_budget, 1),
            "projected_seconds": round(projected, 1), "advice": advice}
