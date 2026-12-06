"""
Send emails in TEST MODE only.

Whatever the caller asks, mail goes to TEST_RECIPIENT_EMAIL. The founder's
address is shown inside the email as "intended recipient", so a reviewer
can see who it *would* have gone to. No code path can email a founder.
"""

import os
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Optional

from dotenv import load_dotenv

from app.db import get_connection

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
TEST_RECIPIENT_EMAIL = os.getenv("TEST_RECIPIENT_EMAIL")
# DRY_RUN=1 records the send without opening an SMTP connection (handy for demos/tests).
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"


def validate_config():
    required = {"TEST_RECIPIENT_EMAIL": TEST_RECIPIENT_EMAIL}
    if not DRY_RUN:
        required.update({"SMTP_USERNAME": SMTP_USERNAME, "SMTP_PASSWORD": SMTP_PASSWORD})
    missing = [k for k, v in required.items() if not v]
    if missing:
        raise ValueError(f"Missing email configuration: {', '.join(missing)}")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _smtp_send(subject: str, body: str) -> None:
    if DRY_RUN:
        return
    msg = EmailMessage()
    msg["From"] = SMTP_USERNAME
    msg["To"] = TEST_RECIPIENT_EMAIL
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        server.send_message(msg)


def _record_outreach(conn, profile_id: int, founder_id: int, draft_id: int, sent_at: str) -> int:
    """One outreach row per founder: create it, or refresh it on re-send."""
    row = conn.execute("SELECT id FROM outreach WHERE profile_id = ? AND founder_id = ?",
                       (profile_id, founder_id)).fetchone()
    if row:
        conn.execute("UPDATE outreach SET draft_id = ?, sent_at = ?, updated_at = ? WHERE id = ?",
                     (draft_id, sent_at, sent_at, row["id"]))
        return row["id"]
    cur = conn.execute("""
        INSERT INTO outreach (profile_id, founder_id, draft_id, sent_at, stage,
                              next_step, notes, updated_at)
        VALUES (?, ?, ?, ?, 'contacted', 'Follow up if no reply', ?, ?)
    """, (profile_id, founder_id, draft_id, sent_at,
          "Test send - delivered to TEST_RECIPIENT_EMAIL, not the founder.", sent_at))
    return cur.lastrowid


def send_draft(draft_id: int) -> dict:
    """Send an existing draft (test mode) and move it to the pipeline."""
    validate_config()
    conn = get_connection()
    try:
        d = conn.execute("""
            SELECT d.*, f.name AS founder_name, f.email AS founder_email,
                   f.email_status AS founder_email_status
            FROM drafts d JOIN founders f ON f.id = d.founder_id
            WHERE d.id = ?
        """, (draft_id,)).fetchone()
        if not d:
            raise LookupError(f"Draft {draft_id} not found.")
        if d["status"] == "sent":
            raise ValueError("This draft was already sent.")
        if not (d["subject"] or "").strip() or not (d["body"] or "").strip():
            raise ValueError("Email subject and body cannot be empty.")

        intended = f"{d['founder_name']} <{d['founder_email'] or 'no email found'}>"
        banner = (f"[TEST SEND - would have gone to: {intended}, "
                  f"email status: {d['founder_email_status'] or 'unknown'}]\n\n")
        _smtp_send(f"[TEST] {d['subject']}", banner + d["body"])

        sent_at = now_iso()
        conn.execute("""UPDATE drafts SET status = 'sent', sent_at = ?, updated_at = ?,
                        intended_email = ? WHERE id = ?""",
                     (sent_at, sent_at, d["founder_email"], draft_id))
        outreach_id = _record_outreach(conn, d["profile_id"], d["founder_id"], draft_id, sent_at)
        conn.commit()
        return {"success": True, "draft_id": draft_id, "outreach_id": outreach_id,
                "sent_at": sent_at, "delivered_to": TEST_RECIPIENT_EMAIL,
                "intended_recipient": intended, "dry_run": DRY_RUN}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def send_test_email(recipient_email: str, subject: str, body: str,
                    profile_id: int, founder_id: int) -> dict:
    """Original helper kept for tests/test_mailer.py: creates a draft, then sends it."""
    validate_config()
    if recipient_email.strip().casefold() != TEST_RECIPIENT_EMAIL.strip().casefold():
        raise ValueError("Test mode is enabled. Emails can only be sent to TEST_RECIPIENT_EMAIL.")
    conn = get_connection()
    try:
        cur = conn.execute("""INSERT INTO drafts (profile_id, founder_id, subject, body, status,
                              generation_method) VALUES (?, ?, ?, ?, 'draft', 'manual')""",
                           (profile_id, founder_id, subject, body))
        draft_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return send_draft(draft_id)
