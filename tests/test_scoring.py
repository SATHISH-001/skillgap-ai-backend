import pytest

from app.utils.scoring import GapInput, compute


def spec_example():
    return [GapInput("java", "Java", 90, 25, 80), GapInput("sb", "Spring Boot", 80, 25, 70), GapInput("react", "React", 80, 20, 60),
            GapInput("docker", "Docker", 70, 15, 30), GapInput("aws", "AWS", 60, 15, 10)]


def test_specification_example():
    readiness, coverage, res = compute(spec_example())
    assert round(readiness, 1) == 68.0 and coverage == 100
    gaps = {r.name: r.gap for r in res}
    assert gaps == {"Java": 10, "Spring Boot": 10, "React": 20, "Docker": 40, "AWS": 50}
    assert {r.name: r.status for r in res}["AWS"] == "missing"  # assessed 10 < 20 threshold
    assert {r.name: r.status for r in res}["React"] == "weak"


def test_nothing_assessed_is_not_zero():
    readiness, coverage, res = compute([GapInput("a", "A", 80, 10, declared=True), GapInput("b", "B", 70, 10)])
    assert readiness is None and coverage == 0
    assert {r.status for r in res} == {"unverified"} and all(r.weighted_shortfall is None for r in res)


def test_partial_coverage_uses_assessed_only():
    readiness, coverage, _ = compute([GapInput("a", "A", 80, 30, 80), GapInput("b", "B", 70, 70)])
    assert readiness == 100 and coverage == 30


def test_missing_and_strong_and_priority_order():
    _, _, res = compute([GapInput("a", "A", 80, 10, 95), GapInput("b", "B", 80, 10, 10), GapInput("c", "C", 80, 20, not_learned=True), GapInput("d", "D", 80, 5)])
    st = {r.name: r.status for r in res}
    assert st == {"A": "strong", "B": "missing", "C": "missing", "D": "unverified"}
    assert [r.name for r in sorted(res, key=lambda r: r.priority)] == ["C", "B", "D", "A"]


def test_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        compute([GapInput("a", "A", 0, 10)])
