"""Grounded learning assistant.

Every fact comes from the student's own analysis/roadmap or from curated skill content and resource links in the database.
Links are only ever taken from the resources table. If Gemini is configured it may rephrase the facts, but its output is
discarded when it contains a URL we did not supply.
"""
import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai import gemini_client
from app.ai.rag_engine import search_topics
from app.ai.skill_normalizer import build_patterns
from app.models.models import ChatMessage, Skill, User
from app.services import progress_service, roadmap_service, skill_gap_service

DEFAULT_SUGGESTIONS = ["What should I learn next?", "What are my weak skills?", "How is my readiness?", "Show resources for my top gap"]
URL = re.compile(r"https?://[^\s)>\]]+")

RESOURCES_RE = re.compile(r"resource|course|link|tutorial|where (can|do) i learn|\bbook|video|docs|documentation")
PREREQ_RE = re.compile(r"prerequisite|pre-?req|\bbefore\b|learn first|know first|what.* first")
NEXT_RE = re.compile(r"\bnext\b|what should i (learn|do|study|focus)|focus on|today|priorit|where (do|should) i start")
GAPS_RE = re.compile(r"\bgaps?\b|weak|readiness|score|how (am i|is my)|progress|strength|strong|missing|unverified|coverage|how.*doing")
ASSESS_RE = re.compile(r"assess|\btest\b|quiz|exam|reassess|verify|prove")
ROADMAP_RE = re.compile(r"roadmap|\bplan\b|schedule|\bweeks?\b")
PROJECT_RE = re.compile(r"project|practice|practical|hands.?on|\btask")
GREET_RE = re.compile(r"^\s*(hi+|hello|hey|good (morning|afternoon|evening)|help|start)\b")


def _skills_mentioned(msg: str, skills: list[Skill]) -> list[Skill]:
    seen, out = set(), []
    for p in build_patterns(skills):
        if p.skill.id not in seen and p.regex.search(msg):
            seen.add(p.skill.id)
            out.append(p.skill)
    return out


def _src(r: dict, skill: str) -> dict:
    return {"title": r["title"], "url": r["url"], "skill": skill}


def _line(i: dict) -> str:
    if i["assessed"] is not None:
        return f"{i['name']}: assessed {i['assessed']:.0f} against a target of {i['required_level']:.0f}"
    if i["status"] == "missing":
        return f"{i['name']}: you marked it as not learned (target {i['required_level']:.0f})"
    return f"{i['name']}: not assessed yet (target {i['required_level']:.0f})"


class Reply(dict):
    def __init__(self, text: str, sources: list[dict] | None = None, suggestions: list[str] | None = None):
        super().__init__(text=text, sources=sources or [], suggestions=suggestions or DEFAULT_SUGGESTIONS)


def _resources(db: Session, skill: Skill, n: int = 2) -> list[dict]:
    return [_src(r, skill.canonical_name) for r in roadmap_service.list_resources(db, skill.id)[:n]]


def _top_gaps(db: Session, user: User) -> tuple[dict | None, list[dict]]:
    an = skill_gap_service.latest(db, user)
    if not an:
        return None, []
    out = skill_gap_service.analysis_out(db, an)
    return out, [i for i in out["items"] if i["status"] != "strong"]


# ---- intent handlers -------------------------------------------------------------------------------------------
def _gaps(db, user) -> Reply:
    out, gaps = _top_gaps(db, user)
    if not out:
        return Reply("You haven't run a skill analysis yet. Choose a target role in the Skills tab and I can summarise your gaps.",
                     suggestions=["How do I get started?", "What does readiness mean?"])
    if out["readiness"] is None:
        head = (f"Your target is {out['target_title']}. Readiness isn't available yet because none of the required skills "
                f"has been assessed (coverage {out['coverage']:.0f}%). Unassessed skills are unverified, not zero.")
    else:
        head = (f"For {out['target_title']}, your readiness is {out['readiness']:.0f}% across the skills you've assessed, which cover "
                f"{out['coverage']:.0f}% of the role. The remaining skills are unverified, not scored as zero.")
    if not gaps:
        return Reply(head + " Every required skill meets its target. Nice work. Reassess occasionally to keep it current.")
    body = "\n".join(f"{n}. {_line(i)}" for n, i in enumerate(gaps[:3], 1))
    return Reply(f"{head}\n\nTop priorities:\n{body}", suggestions=["What should I learn next?", f"Show resources for {gaps[0]['name']}", "How do I assess a skill?"])


def _next(db, user) -> Reply:
    d = progress_service.dashboard(db, user)
    if d["next_task"]:
        t = d["next_task"]
        skill = db.scalar(select(Skill).where(Skill.canonical_name == t["skill"]))
        return Reply(f"Your next roadmap task is \"{t['topic']}\" in {t['skill']}. You've completed {d['topics_done']} of {d['topics_total']} topics so far.",
                     _resources(db, skill) if skill else [], ["Show my roadmap", f"What should I practise in {t['skill']}?", "What are my weak skills?"])
    _, gaps = _top_gaps(db, user)
    if gaps:
        g = gaps[0]
        return Reply(f"You don't have a roadmap yet. Your highest-priority gap is {_line(g)}. Open the Roadmap tab and tap Generate to turn your gaps into a weekly plan.",
                     suggestions=[f"Show resources for {g['name']}", "How do I assess a skill?"])
    return Reply("Start by choosing a target role in the Skills tab. After a skill analysis I can tell you what to learn next.", suggestions=["How do I get started?"])


def _resources_answer(db, user, skills: list[Skill], mentioned: bool) -> Reply:
    if not skills:
        _, gaps = _top_gaps(db, user)
        names = [g["name"] for g in gaps[:2]]
        skills = list(db.scalars(select(Skill).where(Skill.canonical_name.in_(names)))) if names else []
    if not skills:
        return Reply("Tell me which skill you want resources for, for example \"resources for Docker\", or run a skill analysis so I can pick from your gaps.")
    sources, lines = [], []
    for s in skills[:3]:
        res = _resources(db, s, 3)
        sources += res
        lines.append(f"{s.canonical_name}: " + (", ".join(r["title"] for r in res) if res else "no curated resource has been added yet"))
    if not sources:
        return Reply("There are no curated resources for that yet. " + "\n".join(lines))
    return Reply("Here are curated resources" + ("" if mentioned else " for your top gaps") + ":\n" + "\n".join(lines) + "\nTap a link below to open it.", sources)


def _skill_overview(db, s: Skill) -> Reply:
    parts = []
    if s.prerequisites:
        parts.append("Prerequisites: " + ", ".join(s.prerequisites) + ".")
    if s.topics:
        parts.append("A good order to study " + s.canonical_name + ":\n" + "\n".join(f"{n}. {t}" for n, t in enumerate(s.topics, 1)))
    else:
        parts.append(f"I don't have a curated learning path for {s.canonical_name} yet.")
    if s.practical_task:
        parts.append("Practice: " + s.practical_task + ".")
    parts.append("Take the assessment afterwards to turn it into verified evidence.")
    return Reply("\n".join(parts), _resources(db, s), [f"Show resources for {s.canonical_name}", f"Prerequisites for {s.canonical_name}", "What should I learn next?"])


def _prereq(db, s: Skill | None) -> Reply:
    if not s:
        return Reply("Which skill? For example: \"What should I know before Spring Boot?\"")
    if not s.prerequisites:
        return Reply(f"{s.canonical_name} has no listed prerequisites in the curated catalogue, so you can start directly.", _resources(db, s))
    return Reply(f"Before {s.canonical_name}, learn: {', '.join(s.prerequisites)}. Your roadmap schedules these first when they are also gaps.",
                 suggestions=[f"How do I learn {s.canonical_name}?", "What should I learn next?"])


def _roadmap(db, user) -> Reply:
    rm = roadmap_service.latest(db, user)
    if not rm:
        return Reply("You don't have a roadmap yet. Open the Roadmap tab and tap Generate; it ranks your gaps, puts prerequisites first and fits your weekly hours.")
    out = roadmap_service.roadmap_out(db, rm)
    lines = [f"Weeks {w['week_start']}–{w['week_end']}: {w['skill']}" if w["week_start"] != w["week_end"] else f"Week {w['week_start']}: {w['skill']}" for w in out["weeks"][:5]]
    more = f"\nNot scheduled yet: {', '.join(out['deferred'])}." if out["deferred"] else ""
    return Reply(f"Your {out['duration_days']}-day plan ({out['hours_per_week']} h/week):\n" + "\n".join(lines) + more, suggestions=["What should I learn next?", "What should I practise?"])


def _project(db, user, skills: list[Skill]) -> Reply:
    if not skills:
        rm = roadmap_service.latest(db, user)
        if rm:
            tasks = [(w["skill"], w["practical_task"]) for w in roadmap_service.roadmap_out(db, rm)["weeks"] if w["practical_task"]]
            if tasks:
                return Reply("Practical tasks from your roadmap:\n" + "\n".join(f"- {s}: {t}" for s, t in tasks[:4]))
        return Reply("Tell me a skill, for example \"project ideas for Docker\", or generate a roadmap to get practical tasks.")
    s = skills[0]
    return Reply(f"Practice for {s.canonical_name}: {s.practical_task}." if s.practical_task else f"I don't have a curated practical task for {s.canonical_name} yet.")


def _assess() -> Reply:
    return Reply("Assessments turn a listed skill into verified evidence. Open the Skills tab, pick a skill and tap Assess. After studying, reassess the same skill and your readiness updates. Completing roadmap topics alone doesn't change your score.",
                 suggestions=["What are my weak skills?", "What should I learn next?"])


def _help() -> Reply:
    return Reply("I'm your learning assistant. I can summarise your skill gaps and readiness, suggest what to learn next, explain a skill's study order and prerequisites, "
                 "and share curated resources and practice tasks. I use your analysis and the app's curated content, so I won't guess beyond them.")


# ---- orchestration ---------------------------------------------------------------------------------------------
def build_reply(db: Session, user: User, msg: str) -> Reply:
    low = msg.lower().strip()
    skills = list(db.scalars(select(Skill)))
    mentioned = _skills_mentioned(msg, skills)
    if GREET_RE.match(low) and len(low) < 40:
        return _help()
    if RESOURCES_RE.search(low):
        return _resources_answer(db, user, mentioned, bool(mentioned))
    if PREREQ_RE.search(low):
        return _prereq(db, mentioned[0] if mentioned else None)
    if NEXT_RE.search(low) and not mentioned:
        return _next(db, user)
    if GAPS_RE.search(low) and not mentioned:
        return _gaps(db, user)
    if ASSESS_RE.search(low):
        return _assess()
    if ROADMAP_RE.search(low) and not mentioned:
        return _roadmap(db, user)
    if PROJECT_RE.search(low):
        return _project(db, user, mentioned)
    if mentioned:
        return _skill_overview(db, mentioned[0])
    hits = search_topics(msg, skills)
    if hits:
        lines = [f"{h.skill.canonical_name}: {h.text}" for h in hits]
        return Reply("These curated topics look related to your question:\n" + "\n".join(lines),
                     [x for h in hits[:2] for x in _resources(db, h.skill, 1)], [f"How do I learn {hits[0].skill.canonical_name}?"])
    return Reply("I can't answer that from the app's curated content. I can help with your skill gaps, what to learn next, a skill's study order, prerequisites, "
                 "resources and practice tasks. Try one of these.")


def _polish(reply: Reply, question: str) -> str:
    """Optionally let Gemini rephrase the grounded text. Falls back to the deterministic text on any problem."""
    if not gemini_client.is_configured():
        return reply["text"]
    facts = reply["text"] + ("\nLinks available: " + "; ".join(f"{s['title']} {s['url']}" for s in reply["sources"]) if reply["sources"] else "")
    out = gemini_client.generate(facts, question)
    if not out:
        return reply["text"]
    allowed = {s["url"] for s in reply["sources"]}
    if any(u.rstrip(".,") not in allowed for u in URL.findall(out)):  # invented link -> discard
        return reply["text"]
    return out


def answer(db: Session, user: User, message: str) -> dict:
    message = message.strip()
    db.add(ChatMessage(user_id=user.id, role="user", message=message))
    reply = build_reply(db, user, message)
    text = _polish(reply, message)
    bot = ChatMessage(user_id=user.id, role="assistant", message=text, sources=reply["sources"])
    db.add(bot)
    db.commit()
    return {**_out(bot), "suggestions": reply["suggestions"]}


def _out(m: ChatMessage) -> dict:
    return {"id": m.id, "role": m.role, "message": m.message, "sources": m.sources or [], "created_at": m.created_at}


def history(db: Session, user: User, limit: int = 60) -> list[dict]:
    rows = db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id).order_by(ChatMessage.created_at.desc()).limit(limit)).all()
    return [_out(m) for m in reversed(rows)]


def clear(db: Session, user: User) -> None:
    db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    db.commit()
