from pydantic import BaseModel, Field


class SuggestedTopic(BaseModel):
    topic: str = Field(max_length=200)
    skill: str = Field(max_length=100)


def validate_topics(raw: list[dict]) -> list[SuggestedTopic]:
    """Validate AI-suggested topics; drop anything malformed rather than trusting it."""
    out = []
    for item in raw:
        try:
            out.append(SuggestedTopic(**item))
        except Exception:
            continue
    return out
