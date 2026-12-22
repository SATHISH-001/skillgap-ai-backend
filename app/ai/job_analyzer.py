"""Extract required/preferred skills from a pasted job description."""
import re
from dataclasses import dataclass

from app.ai.skill_extractor import clean_snippet
from app.ai.skill_normalizer import build_patterns
from app.models.models import Skill

OPTIONAL_HEADER = re.compile(r"(preferred|nice to have|good to have|bonus|a plus|desirable)", re.I)
REQUIRED_HEADER = re.compile(r"(requirements?|required|must have|qualifications|responsibilities|what you.ll need)", re.I)
ADVANCED = re.compile(r"\b(expert|advanced|strong|deep|proficien\w+|extensive)\b", re.I)
BASIC = re.compile(r"\b(basic|familiarity|exposure|awareness|working knowledge)\b", re.I)


@dataclass
class JobSkill:
    skill: Skill
    required: bool
    required_level: float
    weight: float
    evidence: str


def analyze_job(text: str, skills: list[Skill]) -> list[JobSkill]:
    patterns = build_patterns(skills)
    out: dict[str, JobSkill] = {}
    optional_section = False
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if 0 < len(stripped) < 60 and not stripped.endswith("."):
            if OPTIONAL_HEADER.search(stripped):
                optional_section = True
            elif REQUIRED_HEADER.search(stripped):
                optional_section = False
        optional = optional_section or bool(OPTIONAL_HEADER.search(stripped))
        for p in patterns:
            m = p.regex.search(line)
            if not m:
                continue
            level = 80.0 if ADVANCED.search(line) else 50.0 if BASIC.search(line) else (55.0 if optional else 70.0)
            cand = JobSkill(p.skill, not optional, level, 5.0 if optional else 10.0, clean_snippet(text, offset + m.start(), offset + m.end()))
            prev = out.get(p.skill.id)
            # keep the strongest evidence if a skill is mentioned more than once
            if prev is None or (cand.required and not prev.required) or (cand.required == prev.required and cand.required_level > prev.required_level):
                out[p.skill.id] = cand
        offset += len(line)
    return list(out.values())
