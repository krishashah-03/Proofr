import shutil
import uuid
from pathlib import Path
from typing import List, Optional
import os

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.db import DATA_DIR, init_db
from app.services import mailer, workflow
from app.services.resume_parser import SUPPORTED, parse_resume

UPLOAD_DIR = DATA_DIR / "uploads"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

app = FastAPI(title="Founder Outreach API", version="1.0")
origins = os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https://proofr[a-z0-9-]*\.vercel\.app",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    from app.db import get_connection
    conn = get_connection()
    empty = conn.execute("SELECT COUNT(*) FROM founders").fetchone()[0] == 0
    conn.close()
    if empty:
        from scripts.load_db import load_startups
        load_startups()


def run(fn, *args, **kwargs):
    """Map service errors to HTTP codes in one place."""
    try:
        return fn(*args, **kwargs)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---------- schemas ----------

class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    summary: Optional[str] = None
    schools: Optional[List[str]] = None
    companies: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    interests: Optional[List[str]] = None


class DraftRequest(BaseModel):
    founder_ids: Optional[List[int]] = None
    top_n: int = 10
    use_llm: bool = True


class DraftUpdate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None


class OutreachUpdate(BaseModel):
    stage: Optional[str] = None
    next_step: Optional[str] = None
    next_step_at: Optional[str] = None
    notes: Optional[str] = None


# ---------- health ----------

@app.get("/health")
def health():
    return {"ok": True}


# ---------- 1. Add your background ----------

@app.post("/profile/resume")
async def upload_resume(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(400, "Upload a PDF or DOCX file.")
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    if dest.stat().st_size > MAX_UPLOAD_BYTES:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, "File is larger than 5 MB.")
    parsed = run(parse_resume, str(dest))
    return workflow.save_profile(parsed, str(dest))


@app.get("/profile")
def get_profile():
    return run(workflow.require_profile)


@app.put("/profile")
def update_profile(body: ProfileUpdate):
    return run(workflow.update_profile, body.model_dump(exclude_none=True))


# ---------- 2. Find the right people ----------

@app.get("/people")
def people(top_k: int = Query(50, ge=1, le=500), industry: Optional[str] = None,
           q: Optional[str] = None, hiring_only: bool = False):
    return run(workflow.list_people, top_k=top_k, industry=industry, q=q, hiring_only=hiring_only)


# ---------- 3. Profile view ----------

@app.get("/people/{founder_id}")
def person(founder_id: int):
    return run(workflow.get_person, founder_id)


# ---------- 4. Review and send ----------

@app.post("/drafts/generate")
def generate(body: DraftRequest):
    drafts = run(workflow.generate_drafts, founder_ids=body.founder_ids,
                 top_n=body.top_n, use_llm=body.use_llm)
    return {"created": len(drafts), "items": drafts}


@app.get("/drafts")
def drafts(status: Optional[str] = Query("draft", description="draft | sent | (empty for all)")):
    return run(workflow.list_drafts, status or None)


@app.get("/drafts/{draft_id}")
def draft(draft_id: int):
    return run(workflow.get_draft, draft_id)


@app.put("/drafts/{draft_id}")
def edit_draft(draft_id: int, body: DraftUpdate):
    return run(workflow.update_draft, draft_id, body.subject, body.body)


@app.delete("/drafts/{draft_id}")
def remove_draft(draft_id: int):
    run(workflow.delete_draft, draft_id)
    return {"deleted": draft_id}


@app.post("/drafts/{draft_id}/send")
def send(draft_id: int):
    """TEST MODE: always delivered to TEST_RECIPIENT_EMAIL, never the founder."""
    return run(mailer.send_draft, draft_id)


# ---------- 5. Track outreach ----------

@app.get("/outreach")
def outreach():
    return {"stages": workflow.STAGES, "board": workflow.list_outreach()}


@app.patch("/outreach/{outreach_id}")
def move(outreach_id: int, body: OutreachUpdate):
    return run(workflow.update_outreach, outreach_id, body.model_dump(exclude_none=True))


# ---------- Dashboard ----------

@app.get("/dashboard")
def dashboard():
    return workflow.dashboard()
