"""Dictionary baseline skill extraction with evidence snippets. Resume text is treated strictly as data."""
import re
from dataclasses import dataclass

from app.ai.semantic_matcher import fuzzy_match
from app.ai.skill_normalizer import build_patterns
from app.models.models import Skill

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#]{4,}")


@dataclass
class Found:
    skill: Skill
    evidence: str | None
    confidence: float
    start: int = 0


def clean_snippet(text: str, start: int, end: int, width: int = 90) -> str:
    """Short evidence snippet around a match; contact details are redacted."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end == -1 else line_end
    s, e = max(line_start, start - width), min(line_end, end + width)
    snippet = " ".join(text[s:e].split())
    snippet = _PHONE.sub("[phone]", _EMAIL.sub("[email]", snippet))
    return snippet[:200]


def extract_skills(text: str, skills: list[Skill], allow_fuzzy: bool = True) -> list[Found]:
    found: dict[str, Found] = {}
    patterns = build_patterns(skills)
    for p in patterns:
        m = p.regex.search(text)
        if m and p.skill.id not in found:
            found[p.skill.id] = Found(p.skill, clean_snippet(text, m.start(), m.end()), 0.95, m.start())

    if allow_fuzzy:
        alias_index = {p.alias: p.skill.id for p in patterns if len(p.alias) >= 5}
        by_id = {s.id: s for s in skills}
        for tok in {t.lower() for t in _TOKEN.findall(text)}:
            if tok in alias_index:
                continue
            hit = fuzzy_match(tok, alias_index)
            if hit and alias_index[hit] not in found:
                i = text.lower().find(tok)
                found[alias_index[hit]] = Found(by_id[alias_index[hit]], clean_snippet(text, i, i + len(tok)), 0.6, i)
    return sorted(found.values(), key=lambda f: f.start)
