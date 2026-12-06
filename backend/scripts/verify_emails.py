"""
Verify founder emails in the DB and record the result.

Run from backend/:  python -m scripts.verify_emails --limit 20
Keeps your manually found emails; upgrades/downgrades email_status.
"""

import argparse
import json
from collections import Counter

from app.db import get_connection, init_db
from app.services.email_finder import verify

KEEP_MANUAL = {"found_manually", "generic_company_inbox"}


def main(limit: int):
    init_db()
    conn = get_connection()
    rows = conn.execute("""
        SELECT f.id, f.name, f.email, f.email_status, c.domain, c.name AS company
        FROM founders f JOIN companies c ON c.id = f.company_id
        ORDER BY (f.email_status IN ('found_manually','generic_company_inbox')) DESC, c.name
        LIMIT ?""", (limit,)).fetchall()
    stats = Counter()
    for r in rows:
        known = r["email"] if r["email_status"] in KEEP_MANUAL else None
        v = verify(r["name"], r["domain"], known)
        status = v["status"]
        if known and status in ("likely_catch_all", "mx_only_smtp_blocked"):
            status = r["email_status"]  # don't downgrade a hand-checked address
        conn.execute("UPDATE founders SET email=?, email_status=?, verification=? WHERE id=?",
                     (v["email"] or r["email"], status, json.dumps(v), r["id"]))
        conn.commit()
        stats[v["status"]] += 1
        print(f"{r['company']:<24} {r['name']:<24} {v['status']:<22} {v['email']}")
    conn.close()
    print("\nSummary:", dict(stats))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    main(ap.parse_args().limit)
