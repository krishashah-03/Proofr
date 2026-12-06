import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List

from app.services.extractor import COMPANIES, SCHOOLS, extract_entities

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

# Strongest personal link first.
FACT_PRIORITY = ["education", "companies", "skills", "interests", "hiring"]


def first_name(full: str) -> str:
    return (full or "there").split()[0]


def pick_facts(match: Dict[str, Any], limit: int = 3) -> List[str]:
    by_type = {r.get("type"): r.get("email_fact") for r in match.get("reasons", [])}
    return [by_type[t] for t in FACT_PRIORITY if by_type.get(t)][:limit]


def sender_line(user: Dict[str, Any]) -> str:
    """One true sentence about the sender, from their own CV."""
    companies = user.get("companies") or []
    schools = user.get("schools") or []
    if companies and schools:
        return f"I'm a software engineer at {companies[0]}, and I studied at {schools[0]}."
    if companies:
        return f"I'm a software engineer at {companies[0]}."
    if schools:
        return f"I'm a software engineer who studied at {schools[0]}."
    return "I'm a software engineer."


# =====================================================
# TEMPLATE (always available)
# =====================================================

def generate_template_email(user: Dict[str, Any], match: Dict[str, Any]) -> Dict[str, str]:
    company = match.get("company_name") or "your company"
    one_liner = (match.get("company_one_liner") or "").strip().rstrip(".")
    facts = pick_facts(match)

    if one_liner and not one_liner[:2].isupper():
        one_liner = one_liner[0].lower() + one_liner[1:]
    opener = (f"I came across {company} and what you're building ({one_liner})"
              f" caught my attention." if one_liner else
              f"I came across {company} and wanted to reach out.")

    body_lines = [
        f"Hi {first_name(match.get('founder_name'))},",
        "",
        opener,
        "",
        sender_line(user) + (" " + " ".join(facts) if facts else ""),
        "",
        f"Would you be open to a 15-minute chat about {company} and whether "
        "there's a way I could contribute?",
        "",
        "Thanks,",
        user.get("name") or "",
    ]
    subject = f"Engineer interested in {company}"
    if any(r.get("type") == "education" for r in match.get("reasons", [])):
        school = (user.get("schools") or [""])[0]
        subject = f"Fellow {school} alum, interested in {company}"
    return {"subject": subject, "body": "\n".join(body_lines).strip()}


# =====================================================
# OLLAMA (optional, local, free)
# =====================================================

def allowed_entities(user: Dict[str, Any], match: Dict[str, Any]) -> set:
    names = set(user.get("companies") or []) | set(user.get("schools") or [])
    names.add(match.get("company_name") or "")
    for fact in pick_facts(match, limit=10):
        names |= set(extract_entities(fact, COMPANIES)) | set(extract_entities(fact, SCHOOLS))
    names |= set(extract_entities(" ".join(names), COMPANIES))
    names |= set(extract_entities(" ".join(names), SCHOOLS))
    return {n.casefold() for n in names if n}


def validate_llm_email(email: Dict[str, str], user: Dict[str, Any], match: Dict[str, Any]) -> None:
    body = email.get("body", "")
    if first_name(match.get("founder_name")).casefold() not in body[:80].casefold():
        raise ValueError("LLM email does not greet the founder by name.")
    mentioned = set(extract_entities(body, COMPANIES)) | set(extract_entities(body, SCHOOLS))
    unsupported = {m for m in mentioned if m.casefold() not in allowed_entities(user, match)}
    if unsupported:
        raise ValueError(f"LLM email mentions unsupported names: {sorted(unsupported)}")
    if not 40 <= len(body.split()) <= 220:
        raise ValueError("LLM email length out of range.")


def generate_with_ollama(user: Dict[str, Any], match: Dict[str, Any]) -> Dict[str, str]:
    context = {
        "sender_name": user.get("name"),
        "sender_about": sender_line(user),
        "sender_skills": (user.get("skills") or [])[:8],
        "founder_first_name": first_name(match.get("founder_name")),
        "company_name": match.get("company_name"),
        "company_one_liner": match.get("company_one_liner"),
        "true_shared_facts": pick_facts(match),
    }
    prompt = f"""Write a short cold email (90-140 words) from a software engineer to a startup founder.

Rules:
- Greet the founder by first name.
- Use ONLY the facts in the context. Do not invent experience, metrics, mutual
  connections, or product usage. Do not mention any company or school that is
  not in the context.
- Use 1-2 items from true_shared_facts as the personal hook.
- End by asking for a 15-minute chat. Sign with sender_name.
- Plain text, no placeholders like [Name].

Return JSON with exactly two keys: "subject" and "body".

Context:
{json.dumps(context, ensure_ascii=False)}
"""
    payload = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False,
               "format": "json", "options": {"temperature": 0.4}}
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        result = json.loads(resp.read().decode())

    generated = json.loads(result["response"])
    email = {"subject": str(generated.get("subject", "")).strip(),
             "body": str(generated.get("body", "")).strip()}
    if not email["subject"] or not email["body"]:
        raise ValueError("Ollama returned an incomplete email.")
    validate_llm_email(email, user, match)
    return email


# =====================================================
# PUBLIC
# =====================================================

def generate_email(user_profile: Dict[str, Any], match: Dict[str, Any],
                   use_llm: bool = True) -> Dict[str, str]:
    if use_llm:
        try:
            email = generate_with_ollama(user_profile, match)
            email["generation_method"] = "ollama"
            return email
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError,
                json.JSONDecodeError, ConnectionError) as exc:
            print(f"Ollama draft rejected/unavailable, using template: {exc}")

    email = generate_template_email(user_profile, match)
    email["generation_method"] = "template"
    return email
