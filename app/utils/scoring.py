"""Deterministic, explainable skill-gap scoring (specification section 14).

Gap_i                = max(0, R_i - A_i)
Weighted shortfall_i = w_i * (1 - min(A_i / R_i, 1))
Readiness            = 100 * sum(w * min(A/R, 1)) / sum(w)       over ASSESSED required skills only
Coverage             = 100 * sum(w of assessed skills) / sum(w of all required skills)
An unassessed skill is never scored as zero.
"""
from dataclasses import dataclass

MISSING_BELOW = 20.0  # an assessed level below this is labelled "missing" (evidence source: assessment)


@dataclass
class GapInput:
    skill_id: str
    name: str
    required: float          # R, 1-100
    weight: float            # w > 0
    assessed: float | None = None   # A, 0-100, None = not assessed
    declared: bool = False
    not_learned: bool = False


@dataclass
class GapResult:
    skill_id: str
    name: str
    required_level: float
    assessed: float | None
    weight: float
    gap: float | None
    weighted_shortfall: float | None
    status: str              # strong | weak | unverified | missing
    evidence_source: str
    priority: int = 0


def classify(g: GapInput) -> str:
    if g.assessed is not None:
        if g.assessed < MISSING_BELOW:
            return "missing"
        return "strong" if g.assessed >= g.required else "weak"
    return "missing" if g.not_learned else "unverified"


def evidence_source(g: GapInput) -> str:
    if g.assessed is not None:
        return "assessment"
    if g.not_learned:
        return "confirmed not learned"
    return "self-declared, not assessed" if g.declared else "no evidence"


def compute(inputs: list[GapInput]) -> tuple[float | None, float, list[GapResult]]:
    for g in inputs:
        if g.required <= 0 or g.weight <= 0:
            raise ValueError("required level and weight must be positive")

    total_w = sum(g.weight for g in inputs)
    assessed = [g for g in inputs if g.assessed is not None]
    assessed_w = sum(g.weight for g in assessed)
    coverage = 100 * assessed_w / total_w if total_w else 0.0
    readiness = (100 * sum(g.weight * min(g.assessed / g.required, 1) for g in assessed) / assessed_w) if assessed_w else None

    results: list[GapResult] = []
    for g in inputs:
        status = classify(g)
        if g.assessed is not None:
            gap = max(0.0, g.required - g.assessed)
            shortfall = g.weight * (1 - min(g.assessed / g.required, 1))
        else:
            gap = shortfall = None
        results.append(GapResult(g.skill_id, g.name, g.required, g.assessed, g.weight, gap, shortfall, status, evidence_source(g)))

    # Ordering (not a score): assessed/confirmed shortfalls by size, then unverified by weight, then met targets.
    def key(r: GapResult):
        if r.status == "strong":
            return (2, -r.weight)
        if r.status == "unverified":
            return (1, -r.weight)
        return (0, -(r.weighted_shortfall if r.weighted_shortfall is not None else r.weight))

    for n, r in enumerate(sorted(results, key=key), start=1):
        r.priority = n
    return readiness, coverage, results
