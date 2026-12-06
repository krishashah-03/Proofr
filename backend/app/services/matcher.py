"""
Rank founders for a user.

score = weighted mix of
  skills     user skills that the founder bio / company text mention
  companies  shared past employer (user CV vs founder bio)       -> 0 or 100
  schools    shared school (user CV vs founder bio)               -> 0 or 100
  interests  user interests that match the company's domain/tags
  semantic   embedding similarity, CV summary vs company description
+ small bonus if the company is hiring.

Every reason carries two strings:
  message     shown in the UI ("You both studied at IIT Delhi")
  email_fact  first-person sentence the drafter may use - built ONLY
              from facts present in both records, so emails stay true.
"""

import json
from functools import lru_cache
from typing import Any, Dict, List, Optional

from app.db import get_connection
from app.services.extractor import extract_profile

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

WEIGHTS = {
    "skills": 0.25,
    "companies": 0.15,
    "schools": 0.15,
    "interests": 0.20,
    "semantic": 0.25,
}
HIRING_BONUS = 5.0
# Mentioned last in reasons/emails: true, but not a strong hook.
GENERIC_SKILLS = {"css", "html", "sql", "git", "c", "java", "javascript", "linux", "algorithms",
                  "data structures", "rest apis"}

_model = None
_model_failed = False


# =====================================================
# EMBEDDINGS (optional - ranking still works without them)
# =====================================================

def get_embedding_model():
    global _model, _model_failed
    if _model is None and not _model_failed:
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(MODEL_NAME)
        except Exception as exc:  # not installed / offline
            print(f"Embedding model unavailable, semantic score disabled: {exc}")
            _model_failed = True
    return _model


@lru_cache(maxsize=2000)
def get_embedding(text: str):
    model = get_embedding_model()
    if model is None or not text.strip():
        return None
    return model.encode(text, normalize_embeddings=True)


def semantic_similarity(user_text: str, startup_text: str) -> Optional[float]:
    """0-100, or None when the model is unavailable."""
    a, b = get_embedding(user_text), get_embedding(startup_text)
    if a is None or b is None:
        return None
    return round(max(0.0, min(100.0, float(a @ b) * 100)), 2)


# =====================================================
# HELPERS
# =====================================================

def norm_set(items: Any) -> Dict[str, str]:
    """casefolded -> original spelling."""
    if not items:
        return {}
    if isinstance(items, str):
        items = [items]
    return {str(i).strip().casefold(): str(i).strip() for i in items if i and str(i).strip()}


def common(user_items: Any, target_items: Any) -> List[str]:
    u, t = norm_set(user_items), norm_set(target_items)
    return sorted((u[k] for k in u.keys() & t.keys()), key=str.lower)


def overlap_pct(user_items: Any, target_items: Any, full_marks: int = 3) -> float:
    """Count-based overlap: `full_marks` shared items = 100.

    A percentage of the user's list punishes a rich CV (40 skills vs a
    company that mentions 3 -> max 7%); a percentage of the company's list
    gives 100% for a single shared word. Counting shared items, capped,
    rewards real depth of overlap and is easy to explain.
    """
    n = len(common(user_items, target_items))
    return round(min(100.0, 100.0 * n / full_marks), 2)


def join_human(items: List[str], limit: int = 3) -> str:
    items = items[:limit]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def build_user_text(profile: Dict[str, Any]) -> str:
    parts = [profile.get("summary") or ""]
    for field in ("skills", "interests", "companies", "schools"):
        parts += [str(x) for x in profile.get(field) or []]
    return " ".join(p for p in parts if p)


def build_company_text(c: Dict[str, Any]) -> str:
    return " ".join(str(c.get(k) or "") for k in
                    ("name", "one_liner", "description", "industry", "subindustry", "tags"))


@lru_cache(maxsize=1000)
def _extract_cached(text: str) -> Dict[str, List[str]]:
    return extract_profile(text)


# =====================================================
# ONE FOUNDER
# =====================================================

def calculate_match(user: Dict[str, Any], founder: Dict[str, Any],
                    company: Dict[str, Any]) -> Dict[str, Any]:
    cname = company.get("name") or "the company"
    company_text = build_company_text(company)
    f = _extract_cached(founder.get("bio") or "")
    c = _extract_cached(company_text)

    target_skills = list(dict.fromkeys(f["skills"] + c["skills"]))
    target_interests = list(dict.fromkeys(f["interests"] + c["interests"]))

    shared_schools = common(user.get("schools"), f["schools"])
    shared_companies = common(user.get("companies"), f["companies"])
    shared_skills = sorted(common(user.get("skills"), target_skills),
                           key=lambda x: (x.casefold() in GENERIC_SKILLS, x.lower()))
    shared_interests = common(user.get("interests"), target_interests)
    semantic = semantic_similarity(build_user_text(user), company_text)

    scores = {
        "skills": overlap_pct(user.get("skills"), target_skills),
        "companies": 100.0 if shared_companies else 0.0,
        "schools": 100.0 if shared_schools else 0.0,
        "interests": overlap_pct(user.get("interests"), target_interests),
        "semantic": semantic if semantic is not None else 0.0,
    }

    # If embeddings are unavailable, re-spread their weight over the rest.
    weights = dict(WEIGHTS)
    if semantic is None:
        weights.pop("semantic")
        total = sum(weights.values())
        weights = {k: v / total for k, v in weights.items()}

    final = sum(scores[k] * w for k, w in weights.items())
    if company.get("is_hiring"):
        final += HIRING_BONUS

    reasons: List[Dict[str, str]] = []
    if shared_schools:
        s = join_human(shared_schools)
        reasons.append({"type": "education", "message": f"You both studied at {s}",
                        "email_fact": f"We both studied at {s}."})
    if shared_companies:
        s = join_human(shared_companies)
        reasons.append({"type": "companies", "message": f"You both worked at {s}",
                        "email_fact": f"We've both worked at {s}."})
    if shared_skills:
        s = join_human(shared_skills)
        reasons.append({"type": "skills",
                        "message": f"{cname} works with skills you have: {join_human(shared_skills, 5)}",
                        "email_fact": f"I've built production systems with {s}, which is close to how {cname} works."})
    if shared_interests:
        s = join_human(shared_interests, 2)
        reasons.append({"type": "interests",
                        "message": f"{cname} is in a space you care about: {s}",
                        "email_fact": f"{s} {'are' if len(shared_interests) > 1 else 'is'} exactly the space I want to work in."})
    if company.get("is_hiring"):
        reasons.append({"type": "hiring", "message": f"{cname} is hiring (YC listing)",
                        "email_fact": f"I saw that {cname} is hiring."})
    if semantic is not None and semantic >= 30:
        reasons.append({"type": "semantic",
                        "message": f"{cname}'s description is close to your background",
                        "email_fact": ""})

    return {"score": round(min(final, 100.0), 2), "scores": scores, "reasons": reasons}


# =====================================================
# RANKING
# =====================================================

def diversify_results(results: List[Dict[str, Any]], top_k: Optional[int]) -> List[Dict[str, Any]]:
    """Best founder of each company first, then the remaining co-founders."""
    first, rest, seen = [], [], set()
    for r in results:
        (rest if r["company_id"] in seen else first).append(r)
        seen.add(r["company_id"])
    ordered = first + rest
    return ordered if top_k is None else ordered[:top_k]


def match_founders(user_profile: Dict[str, Any], top_k: Optional[int] = 20,
                   industry: Optional[str] = None, q: Optional[str] = None,
                   hiring_only: bool = False) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT f.id AS founder_id, f.name AS founder_name, f.title AS founder_title,
                   f.bio AS founder_bio, f.linkedin AS founder_linkedin,
                   f.avatar AS founder_avatar, f.email AS founder_email,
                   f.email_status, f.email_confidence,
                   c.id AS company_id, c.name AS company_name, c.one_liner, c.description,
                   c.website, c.domain, c.city, c.industry, c.subindustry, c.tags,
                   c.team_size, c.batch, c.is_hiring
            FROM founders f JOIN companies c ON f.company_id = c.id
        """).fetchall()
    finally:
        conn.close()

    results = []
    for row in rows:
        r = dict(row)
        if industry and (r["industry"] or "").casefold() != industry.casefold():
            continue
        if hiring_only and not r["is_hiring"]:
            continue
        if q:
            hay = " ".join(str(r.get(k) or "") for k in
                           ("founder_name", "company_name", "one_liner", "tags", "city", "industry"))
            if q.casefold() not in hay.casefold():
                continue

        company = {k: r[k] for k in ("one_liner", "description", "industry",
                                     "subindustry", "tags", "is_hiring")}
        company["name"] = r["company_name"]
        m = calculate_match(user_profile, {"bio": r["founder_bio"]}, company)

        results.append({
            "founder_id": r["founder_id"],
            "founder_name": r["founder_name"],
            "founder_title": r["founder_title"],
            "founder_bio": r["founder_bio"],
            "founder_linkedin": r["founder_linkedin"],
            "founder_avatar": r["founder_avatar"],
            "company_id": r["company_id"],
            "company_name": r["company_name"],
            "company_one_liner": r["one_liner"],
            "company_description": r["description"],
            "company_website": r["website"],
            "company_city": r["city"],
            "company_industry": r["industry"],
            "company_team_size": r["team_size"],
            "company_batch": r["batch"],
            "is_hiring": bool(r["is_hiring"]),
            "email": r["founder_email"],
            "email_status": r["email_status"],
            "email_confidence": r["email_confidence"],
            "score": m["score"],
            "scores": m["scores"],
            "reasons": m["reasons"],
        })

    results.sort(key=lambda x: (x["score"], x["is_hiring"]), reverse=True)
    ranked = diversify_results(results, top_k)
    for i, r in enumerate(ranked, start=1):
        r["rank"] = i
    return ranked
