from __future__ import annotations

import re

from app.agent.models import EvidenceGrade, ToolSource
from app.retrieval.file_hints import extract_file_hints, file_path_matches_hint


def grade_evidence(question: str, sources: list[ToolSource]) -> EvidenceGrade:
    if not sources:
        return EvidenceGrade(
            confidence=0.0,
            is_sufficient=False,
            reason="No sources were found.",
            suggested_query=f"{question} implementation code path",
        )

    scores = [max(0.0, min(1.0, float(s.score))) for s in sources]
    top = max(scores)
    avg = sum(scores) / len(scores)
    hints = extract_file_hints(question)
    hint_hits = 0
    if hints:
        for s in sources:
            if any(file_path_matches_hint(s.file_path, h) for h in hints):
                hint_hits += 1

    confidence = (top * 0.55) + (avg * 0.35)
    if hints:
        confidence += min(0.1, hint_hits / max(len(sources), 1) * 0.1)
    confidence = max(0.0, min(1.0, confidence))

    if confidence >= 0.48 or (hints and hint_hits > 0 and top >= 0.35):
        return EvidenceGrade(
            confidence=confidence,
            is_sufficient=True,
            reason="Retrieved evidence appears relevant enough to answer.",
            suggested_focus_files=[s.file_path for s in sources[:3]],
        )

    focus = [s.file_path for s in sources[:2]]
    return EvidenceGrade(
        confidence=confidence,
        is_sufficient=False,
        reason="Evidence is weak or not specific enough.",
        suggested_query=f"{question} relevant function route handler implementation",
        suggested_focus_files=focus,
    )


_CITE_RE = re.compile(r"\[(\d+)\]")


def citation_check(answer: str, sources: list[ToolSource]) -> EvidenceGrade:
    if not answer.strip():
        return EvidenceGrade(0.0, False, "Answer is empty.")

    available = {str(s.id) for s in sources}
    cited = set(_CITE_RE.findall(answer))
    if not sources:
        return EvidenceGrade(0.0, False, "No sources were available for citation.")
    if not cited:
        return EvidenceGrade(0.25, False, "Answer contains no citations.")
    unknown = cited - available
    if unknown:
        return EvidenceGrade(
            0.35,
            False,
            f"Answer cites unknown source ids: {', '.join(sorted(unknown))}.",
        )

    density = min(1.0, len(cited) / max(1, min(4, len(sources))))
    return EvidenceGrade(
        confidence=max(0.55, density),
        is_sufficient=True,
        reason="Answer cites available evidence.",
    )
