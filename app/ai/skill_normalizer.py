"""Alias normalisation: maps surface forms ("springboot", "ReactJS") to canonical skills."""
import re
from dataclasses import dataclass

from app.models.models import Skill

_BOUNDARY_BEFORE = r"(?<![\w+#.])"
_BOUNDARY_AFTER = r"(?![\w+#])"


@dataclass
class AliasPattern:
    skill: Skill
    alias: str
    regex: re.Pattern


def build_patterns(skills: list[Skill]) -> list[AliasPattern]:
    out = []
    for s in skills:
        for alias in {s.canonical_name.lower(), *[a.lower() for a in (s.aliases or [])]}:
            body = r"\s+".join(re.escape(part) for part in alias.split())
            out.append(AliasPattern(s, alias, re.compile(_BOUNDARY_BEFORE + body + _BOUNDARY_AFTER, re.IGNORECASE)))
    return out
