"""Loads and validates the golden set.

A golden case labels relevance with the evidence *text*, never with a chunk id, so
changing the chunker does not invalidate the labels. One JSON object per line:

    {"id": "q001", "module": "logistics", "question": "...",
     "evidence": ["span of the source text that answers it"], "answerable": true}

`answerable: false` marks a question the corpus cannot answer. Those cases are
counted and reported separately and are excluded from recall/MRR, because retrieval
metrics are undefined when nothing is relevant.
"""

from __future__ import annotations

import json
import re
from typing import Dict, Iterable, List

REQUIRED_FIELDS = ("id", "question", "evidence")
DEFAULT_MIN_COVERAGE = 0.85

_WORD = re.compile(r"[a-z0-9]+")


def normalise(text: str) -> str:
    """Lowercase and collapse whitespace so evidence spans match across formatting."""
    return " ".join((text or "").lower().split())


def tokens(text: str) -> List[str]:
    return _WORD.findall(normalise(text))


def is_relevant(chunk_text: str, evidence_spans: Iterable[str],
                min_coverage: float = DEFAULT_MIN_COVERAGE) -> bool:
    """True when the chunk carries the labelled evidence.

    Containment first (the usual case), then token coverage, which tolerates a
    chunk that drops a stop word or a hyphen inside the span.
    """
    chunk = normalise(chunk_text)
    chunk_tokens = set(tokens(chunk_text))
    for span in evidence_spans:
        span_norm = normalise(span)
        if not span_norm:
            continue
        if span_norm in chunk:
            return True
        span_tokens = set(tokens(span))
        if span_tokens and len(span_tokens & chunk_tokens) / len(span_tokens) >= min_coverage:
            return True
    return False


def validate(cases: List[Dict]) -> List[str]:
    """Returns a list of problems; empty means the file is usable."""
    problems: List[str] = []
    seen = set()
    for index, case in enumerate(cases, start=1):
        label = case.get("id") or f"line {index}"
        for field in REQUIRED_FIELDS:
            if field == "evidence":
                if not isinstance(case.get("evidence"), list):
                    problems.append(f"{label}: 'evidence' must be a list of strings")
                continue
            if not case.get(field):
                problems.append(f"{label}: missing '{field}'")
        if case.get("id") in seen:
            problems.append(f"{label}: duplicate id")
        seen.add(case.get("id"))
        evidence = case.get("evidence")
        if evidence is not None and not isinstance(evidence, list):
            problems.append(f"{label}: 'evidence' must be a list of strings")
        if case.get("answerable", True) and isinstance(evidence, list):
            if not any(str(span).strip() for span in evidence):
                problems.append(f"{label}: answerable case with no evidence text")
    return problems


def load_golden(path: str) -> List[Dict]:
    """Reads, validates and normalises the golden set. Raises ValueError with line numbers."""
    cases: List[Dict] = []
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON ({exc})") from exc
            if not isinstance(case, dict):
                raise ValueError(f"{path}:{line_no}: expected a JSON object")
            case.setdefault("answerable", True)
            case["evidence"] = [str(span) for span in case.get("evidence") or []]
            cases.append(case)

    problems = validate(cases)
    if problems:
        raise ValueError(f"{path}: {len(problems)} problem(s):\n  " + "\n  ".join(problems))
    return cases


def scorable(cases: List[Dict]) -> List[Dict]:
    """The cases recall/MRR are computed over: answerable, with evidence."""
    return [c for c in cases if c.get("answerable", True) and c.get("evidence")]
