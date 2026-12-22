"""Tiny retrieval over curated content (skill topics, practical tasks, prerequisites). No external services."""
import re
from dataclasses import dataclass

from app.models.models import Skill

STOP = set("a an the and or of to in on for with is are do does how what why can i my me you your it this that about use using "
           "learn learning explain tell show give need want should would could please help get make".split())
_TOKEN = re.compile(r"[a-z0-9+#]+")


def tokens(text: str) -> set[str]:
    out = set()
    for t in _TOKEN.findall(text.lower()):
        if t in STOP or len(t) < 2:
            continue
        out.add(t[:-1] if len(t) > 4 and t.endswith("s") else t)
    return out


@dataclass
class Hit:
    skill: Skill
    text: str
    score: int


def search_topics(query: str, skills: list[Skill], limit: int = 3) -> list[Hit]:
    q = tokens(query)
    hits = []
    for s in skills:
        for text in list(s.topics or []) + ([s.practical_task] if s.practical_task else []):
            overlap = len(q & tokens(text))
            if overlap:
                hits.append(Hit(s, text, overlap))
    return sorted(hits, key=lambda h: -h.score)[:limit]
