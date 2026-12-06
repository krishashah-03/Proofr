
import json
import sqlite3
from pathlib import Path

from app.db import DB_PATH, init_db, get_connection


# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]
JSON_PATH = BASE_DIR / "data" / "startups.json"


def ensure_extra_columns(conn):
    """
    Add columns required to preserve founder email metadata.
    Safe to run multiple times.
    """

    existing_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(founders)").fetchall()
    }

    required_columns = {
        "email_candidates": "TEXT DEFAULT '[]'",
        "verification": "TEXT DEFAULT '{}'",
    }

    for column, definition in required_columns.items():
        if column not in existing_columns:
            conn.execute(
                f"ALTER TABLE founders ADD COLUMN {column} {definition}"
            )


def normalize_tags(tags):
    """Convert tags into a consistent JSON string."""

    if isinstance(tags, list):
        return json.dumps(tags)

    if isinstance(tags, str):
        return tags

    return "[]"


def load_startups():
    if not JSON_PATH.exists():
        raise FileNotFoundError(
            f"Startup JSON file not found: {JSON_PATH}"
        )

    with open(JSON_PATH, "r", encoding="utf-8") as file:
        startups = json.load(file)

    if not isinstance(startups, list):
        raise ValueError("Expected startups.json to contain a JSON array.")

    init_db()

    conn = get_connection()

    stats = {
        "companies_inserted": 0,
        "companies_updated": 0,
        "founders_inserted": 0,
        "founders_updated": 0,
        "companies_skipped": 0,
    }

    try:
        ensure_extra_columns(conn)

        for startup in startups:

            external_id = startup.get("id")
            name = startup.get("name")

            if not external_id or not name:
                stats["companies_skipped"] += 1
                continue

            # Check whether company already exists
            existing = conn.execute(
                "SELECT id FROM companies WHERE external_id = ?",
                (external_id,)
            ).fetchone()

            company_data = (
                name,
                startup.get("one_liner"),
                startup.get("description"),
                startup.get("website"),
                startup.get("domain"),
                startup.get("city"),
                startup.get("industry"),
                startup.get("subindustry"),
                normalize_tags(startup.get("tags")),
                startup.get("team_size"),
                startup.get("year_founded"),
                startup.get("batch"),
                startup.get("is_hiring"),
                startup.get("linkedin"),
                startup.get("source"),
            )

            if existing:
                company_id = existing["id"]

                conn.execute("""
                    UPDATE companies SET
                        name = ?,
                        one_liner = ?,
                        description = ?,
                        website = ?,
                        domain = ?,
                        city = ?,
                        industry = ?,
                        subindustry = ?,
                        tags = ?,
                        team_size = ?,
                        year_founded = ?,
                        batch = ?,
                        is_hiring = ?,
                        linkedin = ?,
                        source = ?
                    WHERE id = ?
                """, (*company_data, company_id))

                stats["companies_updated"] += 1

            else:
                cursor = conn.execute("""
                    INSERT INTO companies (
                        external_id, name, one_liner, description,
                        website, domain, city, industry, subindustry,
                        tags, team_size, year_founded, batch,
                        is_hiring, linkedin, source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (external_id, *company_data))

                company_id = cursor.lastrowid
                stats["companies_inserted"] += 1

            # Import founders belonging to this company
            for founder in startup.get("founders", []):

                founder_name = founder.get("name")

                if not founder_name:
                    continue

                linkedin = founder.get("linkedin")

                # Use LinkedIn as the primary identifier.
                # Fall back to name and title if LinkedIn is unavailable.
                if linkedin:
                    existing_founder = conn.execute("""
                        SELECT id FROM founders
                        WHERE company_id = ? AND linkedin = ?
                    """, (company_id, linkedin)).fetchone()
                else:
                    existing_founder = conn.execute("""
                        SELECT id FROM founders
                        WHERE company_id = ?
                        AND name = ?
                        AND COALESCE(title, '') = ?
                        AND linkedin IS NULL
                    """, (
                        company_id,
                        founder_name,
                        founder.get("title") or ""
                    )).fetchone()

                founder_data = (
                    founder_name,
                    founder.get("title"),
                    founder.get("bio"),
                    linkedin,
                    founder.get("twitter"),
                    founder.get("avatar"),
                    founder.get("email"),
                    founder.get("email_status"),
                    founder.get("email_confidence"),
                    founder.get("email_source"),
                    json.dumps(
                        founder.get("email_candidates") or []
                    ),
                    json.dumps(
                        founder.get("verification") or {}
                    ),
                )

                if existing_founder:
                    conn.execute("""
                        UPDATE founders SET
                            name = ?,
                            title = ?,
                            bio = ?,
                            linkedin = ?,
                            twitter = ?,
                            avatar = ?,
                            email = ?,
                            email_status = ?,
                            email_confidence = ?,
                            email_source = ?,
                            email_candidates = ?,
                            verification = ?
                        WHERE id = ?
                    """, (*founder_data, existing_founder["id"]))

                    stats["founders_updated"] += 1

                else:
                    conn.execute("""
                        INSERT INTO founders (
                            company_id, name, title, bio, linkedin,
                            twitter, avatar, email, email_status,
                            email_confidence, email_source,
                            email_candidates, verification
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (company_id, *founder_data))

                    stats["founders_inserted"] += 1

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    print("\n========== DATABASE IMPORT SUMMARY ==========")
    for key, value in stats.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    print(f"\nDatabase location: {DB_PATH}")
    print("Import completed successfully!")


if __name__ == "__main__":
    load_startups()
