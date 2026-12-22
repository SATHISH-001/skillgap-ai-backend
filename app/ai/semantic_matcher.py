"""Low-confidence candidate matching for misspellings/variants.

Default: difflib fuzzy matching (no heavy dependencies).
Optional: Sentence-BERT cosine similarity when USE_SEMANTIC_MATCHING=true and sentence-transformers is installed.
Everything returned here is flagged low-confidence so the student reviews it.
"""
import difflib
import logging

from app.core.config import settings

log = logging.getLogger("skillgap.ai")
_model = None


def _sbert():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _model


def fuzzy_match(token: str, alias_index: dict[str, str], cutoff: float = 0.88) -> str | None:
    """Return the alias closest to `token` (or None)."""
    if settings.USE_SEMANTIC_MATCHING:
        try:
            from sentence_transformers import util
            m = _sbert()
            keys = list(alias_index)
            sims = util.cos_sim(m.encode([token]), m.encode(keys))[0]
            best = int(sims.argmax())
            return keys[best] if float(sims[best]) >= 0.85 else None
        except Exception:  # fall back silently to string similarity
            log.warning("Semantic matching unavailable; using fuzzy string matching")
    hit = difflib.get_close_matches(token, list(alias_index), n=1, cutoff=cutoff)
    return hit[0] if hit else None
