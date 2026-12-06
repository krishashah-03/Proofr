"""
All database work behind the API, kept out of main.py so it can be
tested without running a server (see tests/test_workflow.py).

Single-user app: "the profile" is the most recent row in `profile`.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.db import get_connection
from app.services.drafter import generate_email
from app.services.matcher import calculate_match, match_founders

STAGES = ["contacted", "replied", "meeting_set", "completed", "no_response"]
LIST_FIELDS = ("schools", "companies", "skills", "interests")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _loads(value, default):
    try:
        return json.loads(value) if value else default
    except (TypeError, json.JSONDecodeError):
        return default


# =====================================================
# PROFILE
# =====================================================

def _profile_row_to_dict(row) -> Dict[str, Any]:
    p = dict(row)
    for f in LIST_FIELDS:
        p[f] = _loads(p.get(f), [])
    p.pop("extracted_text", None)
    return p


def get_profile() -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM profile ORDER BY id DESC LIMIT 1").fetchone()
        return _profile_row_to_dict(row) if row else None
    finally:
        conn.close()


def require_profile() -> Dict[str, Any]:
    p = get_profile()
    if not p:
        raise LookupError("No profile yet. Upload a CV first (POST /profile/resume).")
    return p


def save_profile(parsed: Dict[str, Any], resume_path: Optional[str] = None) -> Dict[str, Any]:
    """Create or replace the single profile."""
    existing = get_profile()
    values = (parsed.get("name"), parsed.get("email"), resume_path,
              parsed.get("extracted_text"), parsed.get("summary"),
              *(json.dumps(parsed.get(f) or []) for f in LIST_FIELDS), now_iso())
    conn = get_connection()
    try:
        if existing:
            conn.execute("""UPDATE profile SET name=?, email=?, resume_path=?, extracted_text=?,
                            summary=?, schools=?, companies=?, skills=?, interests=?, updated_at=?
                            WHERE id=?""", (*values, existing["id"]))
        else:
            conn.execute("""INSERT INTO profile (name, email, resume_path, extracted_text, summary,
                            schools, companies, skills, interests, updated_at)
                            VALUES (?,?,?,?,?,?,?,?,?,?)""", values)
        conn.execute("DELETE FROM matches")  # ranking depends on the profile
        conn.commit()
    finally:
        conn.close()
    return get_profile()


def update_profile(changes: Dict[str, Any]) -> Dict[str, Any]:
    """Let the user correct what the parser extracted."""
    p = require_profile()
    for key in ("name", "email", "summary", *LIST_FIELDS):
        if key in changes and changes[key] is not None:
            p[key] = changes[key]
    return save_profile(p, p.get("resume_path"))


# =====================================================
# PEOPLE
# =====================================================

def _status_by_founder(profile_id: int) -> Dict[int, str]:
    conn = get_connection()
    try:
        status = {r["founder_id"]: "drafted" for r in conn.execute(
            "SELECT founder_id FROM drafts WHERE profile_id=? AND status='draft'", (profile_id,))}
        for r in conn.execute("SELECT founder_id, stage FROM outreach WHERE profile_id=?", (profile_id,)):
            status[r["founder_id"]] = r["stage"]
        return status
    finally:
        conn.close()


def _store_matches(profile_id: int, ranked: List[Dict[str, Any]]) -> None:
    conn = get_connection()
    try:
        conn.executemany("""
            INSERT INTO matches (profile_id, founder_id, score, reasons) VALUES (?,?,?,?)
            ON CONFLICT(profile_id, founder_id) DO UPDATE SET score=excluded.score,
                reasons=excluded.reasons, created_at=CURRENT_TIMESTAMP
        """, [(profile_id, r["founder_id"], r["score"], json.dumps(r["reasons"])) for r in ranked])
        conn.commit()
    finally:
        conn.close()


def list_people(top_k: Optional[int] = 50, industry: Optional[str] = None,
                q: Optional[str] = None, hiring_only: bool = False) -> Dict[str, Any]:
    profile = require_profile()
    ranked = match_founders(profile, top_k=None, industry=industry, q=q, hiring_only=hiring_only)
    if not (industry or q or hiring_only):
        _store_matches(profile["id"], ranked)
    status = _status_by_founder(profile["id"])
    for r in ranked:
        r["outreach_status"] = status.get(r["founder_id"], "new")
        r.pop("founder_bio", None)
        r.pop("company_description", None)
    return {"total": len(ranked), "items": ranked if top_k is None else ranked[:top_k]}


def _founder_with_company(founder_id: int) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT f.*, c.id AS company_id, c.name AS company_name, c.one_liner, c.description,
                   c.website, c.domain, c.city, c.industry, c.subindustry, c.tags, c.team_size,
                   c.year_founded, c.batch, c.is_hiring, c.linkedin AS company_linkedin
            FROM founders f JOIN companies c ON c.id = f.company_id WHERE f.id = ?
        """, (founder_id,)).fetchone()
        if not row:
            raise LookupError(f"Founder {founder_id} not found.")
        d = dict(row)
        d["email_candidates"] = _loads(d.get("email_candidates"), [])
        d["verification"] = _loads(d.get("verification"), {})
        d["cofounders"] = [dict(r) for r in conn.execute(
            "SELECT id, name, title FROM founders WHERE company_id=? AND id<>?",
            (d["company_id"], founder_id))]
        return d
    finally:
        conn.close()


def _match_view(profile: Dict[str, Any], d: Dict[str, Any]) -> Dict[str, Any]:
    """Shape used by the drafter (same keys as match_founders output)."""
    company = {"name": d["company_name"], "one_liner": d["one_liner"],
               "description": d["description"], "industry": d["industry"],
               "subindustry": d["subindustry"], "tags": d["tags"], "is_hiring": d["is_hiring"]}
    m = calculate_match(profile, {"bio": d["bio"]}, company)
    return {"founder_id": d["id"], "founder_name": d["name"], "founder_title": d["title"],
            "company_name": d["company_name"], "company_one_liner": d["one_liner"],
            "company_description": d["description"], "company_industry": d["industry"],
            "is_hiring": bool(d["is_hiring"]), **m}


def get_person(founder_id: int) -> Dict[str, Any]:
    profile = require_profile()
    d = _founder_with_company(founder_id)
    m = _match_view(profile, d)
    d.update(score=m["score"], scores=m["scores"], reasons=m["reasons"])
    d["outreach_status"] = _status_by_founder(profile["id"]).get(founder_id, "new")
    return d


# =====================================================
# DRAFTS
# =====================================================

def generate_drafts(founder_ids: Optional[List[int]] = None, top_n: int = 10,
                    use_llm: bool = True) -> List[Dict[str, Any]]:
    """Draft for the chosen founders, or for today's top N not yet contacted."""
    profile = require_profile()
    status = _status_by_founder(profile["id"])
    if not founder_ids:
        ranked = match_founders(profile, top_k=None)
        founder_ids = [r["founder_id"] for r in ranked if r["founder_id"] not in status][:top_n]

    created = []
    for fid in founder_ids:
        if status.get(fid) not in (None, "new"):
            continue  # already drafted or contacted - never double-email
        d = _founder_with_company(fid)
        email = generate_email(profile, _match_view(profile, d), use_llm=use_llm)
        conn = get_connection()
        try:
            cur = conn.execute("""INSERT INTO drafts (profile_id, founder_id, subject, body, status,
                                  generation_method, intended_email) VALUES (?,?,?,?, 'draft', ?, ?)""",
                               (profile["id"], fid, email["subject"], email["body"],
                                email["generation_method"], d["email"]))
            conn.commit()
            created.append(get_draft(cur.lastrowid))
        finally:
            conn.close()
    return created


_DRAFT_SELECT = """
    SELECT d.*, f.name AS founder_name, f.title AS founder_title, f.avatar AS founder_avatar,
           f.email AS founder_email, f.email_status, f.email_confidence,
           c.name AS company_name, c.id AS company_id
    FROM drafts d JOIN founders f ON f.id = d.founder_id JOIN companies c ON c.id = f.company_id
"""


def get_draft(draft_id: int) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(_DRAFT_SELECT + " WHERE d.id = ?", (draft_id,)).fetchone()
        if not row:
            raise LookupError(f"Draft {draft_id} not found.")
        return dict(row)
    finally:
        conn.close()


def list_drafts(status: Optional[str] = "draft") -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        if status:
            rows = conn.execute(_DRAFT_SELECT + " WHERE d.status = ? ORDER BY d.id DESC", (status,))
        else:
            rows = conn.execute(_DRAFT_SELECT + " ORDER BY d.id DESC")
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update_draft(draft_id: int, subject: Optional[str], body: Optional[str]) -> Dict[str, Any]:
    d = get_draft(draft_id)
    if d["status"] == "sent":
        raise ValueError("Sent drafts can't be edited.")
    conn = get_connection()
    try:
        conn.execute("UPDATE drafts SET subject=?, body=?, updated_at=? WHERE id=?",
                     (subject if subject is not None else d["subject"],
                      body if body is not None else d["body"], now_iso(), draft_id))
        conn.commit()
    finally:
        conn.close()
    return get_draft(draft_id)


def delete_draft(draft_id: int) -> None:
    d = get_draft(draft_id)
    if d["status"] == "sent":
        raise ValueError("Sent drafts can't be deleted.")
    conn = get_connection()
    try:
        conn.execute("DELETE FROM drafts WHERE id=?", (draft_id,))
        conn.commit()
    finally:
        conn.close()


# =====================================================
# PIPELINE (outreach tracking)
# =====================================================

def list_outreach() -> Dict[str, List[Dict[str, Any]]]:
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT o.*, f.name AS founder_name, f.title AS founder_title, f.avatar AS founder_avatar,
                   c.name AS company_name, d.subject
            FROM outreach o JOIN founders f ON f.id = o.founder_id
            JOIN companies c ON c.id = f.company_id LEFT JOIN drafts d ON d.id = o.draft_id
            ORDER BY COALESCE(o.updated_at, o.sent_at) DESC
        """).fetchall()
    finally:
        conn.close()
    board = {s: [] for s in STAGES}
    for r in rows:
        board.setdefault(r["stage"], []).append(dict(r))
    return board


def update_outreach(outreach_id: int, changes: Dict[str, Any]) -> Dict[str, Any]:
    if "stage" in changes and changes["stage"] not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}")
    allowed = {k: v for k, v in changes.items()
               if k in ("stage", "next_step", "next_step_at", "notes") and v is not None}
    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM outreach WHERE id=?", (outreach_id,)).fetchone():
            raise LookupError(f"Outreach {outreach_id} not found.")
        if allowed:
            sets = ", ".join(f"{k}=?" for k in allowed)
            conn.execute(f"UPDATE outreach SET {sets}, updated_at=? WHERE id=?",
                         (*allowed.values(), now_iso(), outreach_id))
            conn.commit()
        return dict(conn.execute("SELECT * FROM outreach WHERE id=?", (outreach_id,)).fetchone())
    finally:
        conn.close()


# =====================================================
# DASHBOARD
# =====================================================

def dashboard() -> Dict[str, Any]:
    conn = get_connection()
    try:
        one = lambda sql, *a: conn.execute(sql, a).fetchone()[0]
        stages = {s: 0 for s in STAGES}
        for r in conn.execute("SELECT stage, COUNT(*) n FROM outreach GROUP BY stage"):
            stages[r["stage"]] = r["n"]
        emails = {r["email_status"] or "unknown": r["n"] for r in conn.execute(
            "SELECT email_status, COUNT(*) n FROM founders GROUP BY email_status")}
        activity = [dict(r) for r in conn.execute("""
            SELECT substr(sent_at, 1, 10) AS day, COUNT(*) AS sent
            FROM drafts WHERE status='sent' GROUP BY day ORDER BY day""")]
        follow_ups = [dict(r) for r in conn.execute("""
            SELECT o.id, o.next_step, o.next_step_at, o.stage, f.name AS founder_name,
                   c.name AS company_name
            FROM outreach o JOIN founders f ON f.id=o.founder_id JOIN companies c ON c.id=f.company_id
            WHERE o.stage IN ('contacted','replied','meeting_set') AND o.next_step IS NOT NULL
            ORDER BY o.next_step_at IS NULL, o.next_step_at LIMIT 10""")]
        return {
            "has_profile": one("SELECT COUNT(*) FROM profile") > 0,
            "companies": one("SELECT COUNT(*) FROM companies"),
            "founders": one("SELECT COUNT(*) FROM founders"),
            "drafts_ready": one("SELECT COUNT(*) FROM drafts WHERE status='draft'"),
            "emails_sent": one("SELECT COUNT(*) FROM drafts WHERE status='sent'"),
            "pipeline": stages,
            "email_status": emails,
            "activity": activity,
            "follow_ups": follow_ups,
        }
    finally:
        conn.close()
