"""
End-to-end backend check without a server or SMTP.

Run from backend/:   python -m tests.test_workflow
Uses a COPY of data/app.db, sets DRY_RUN=1, so nothing is emailed and
your real database is untouched.
"""

import os
import shutil
import tempfile
from pathlib import Path

os.environ["DRY_RUN"] = "1"
os.environ.setdefault("TEST_RECIPIENT_EMAIL", "me@example.com")

import app.db as db  # noqa: E402

tmp = Path(tempfile.mkdtemp())
shutil.copy(db.DB_PATH, tmp / "app.db")
db.DB_PATH = tmp / "app.db"

from app.services import mailer, workflow  # noqa: E402
from app.services.resume_parser import parse_resume, parse_resume_text  # noqa: E402

db.init_db()

resume = Path("data/sample_resume.pdf")
try:
    parsed = parse_resume(str(resume))
except ImportError:  # pdfplumber missing: fall back to a text CV
    parsed = parse_resume_text(Path("data/sample_resume.txt").read_text())

profile = workflow.save_profile(parsed, str(resume))
print("1. profile:", profile["name"], "| companies:", profile["companies"],
      "| schools:", profile["schools"], "|", len(profile["skills"]), "skills")
assert "LinkedIn" not in profile["companies"], "URL in header must not become an employer"

people = workflow.list_people(top_k=5)
print(f"2. people: {people['total']} ranked; top:",
      [(p["rank"], p["founder_name"], p["company_name"], p["score"]) for p in people["items"]])

top = people["items"][0]
person = workflow.get_person(top["founder_id"])
print("3. dossier:", person["name"], "-", person["company_name"], "| reasons:",
      [r["message"] for r in person["reasons"]])

drafts = workflow.generate_drafts(top_n=3, use_llm=False)
print(f"4. drafts created: {len(drafts)}")
print("-" * 60, "\n", drafts[0]["subject"], "\n\n", drafts[0]["body"], "\n", "-" * 60)

again = workflow.generate_drafts(founder_ids=[drafts[0]["founder_id"]], use_llm=False)
assert again == [], "must not create a second draft for the same founder"

edited = workflow.update_draft(drafts[0]["id"], subject=drafts[0]["subject"] + " (edited)", body=None)
result = mailer.send_draft(edited["id"])
print("5. sent (dry run):", result["delivered_to"], "| intended:", result["intended_recipient"])

try:
    mailer.send_test_email("founder@startup.com", "x", "y", profile["id"], top["founder_id"])
    raise AssertionError("guard failed")
except ValueError:
    print("6. guard OK: refused to email a non-test address")

workflow.update_outreach(result["outreach_id"], {"stage": "replied", "next_step": "Send times"})
board = workflow.list_outreach()
print("7. pipeline:", {k: len(v) for k, v in board.items()})

d = workflow.dashboard()
print("8. dashboard:", {k: d[k] for k in ("drafts_ready", "emails_sent", "pipeline")})
print("\nALL CHECKS PASSED")
