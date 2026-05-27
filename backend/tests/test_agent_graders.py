from app.agent.graders import citation_check, grade_evidence
from app.agent.models import ToolSource


def _src(i: int, file_path: str, score: float = 0.8) -> ToolSource:
    return ToolSource(
        id=i,
        file_path=file_path,
        start_line=1,
        end_line=5,
        score=score,
        content="def handler(): pass",
        preview="def handler(): pass",
        tool_name="search_codebase",
    )


def test_grade_evidence_accepts_named_file_hit():
    grade = grade_evidence("How does extension/inject.js work?", [_src(1, "extension/inject.js", 0.4)])
    assert grade.is_sufficient
    assert grade.confidence > 0


def test_grade_evidence_rejects_empty_sources():
    grade = grade_evidence("How does auth work?", [])
    assert not grade.is_sufficient
    assert grade.suggested_query


def test_citation_check_requires_known_citations():
    sources = [_src(1, "app/main.py")]
    assert citation_check("It starts here [1].", sources).is_sufficient
    assert not citation_check("It starts here.", sources).is_sufficient
    assert not citation_check("It starts here [9].", sources).is_sufficient
