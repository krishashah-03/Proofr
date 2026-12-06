
import sqlite3
from pathlib import Path
from contextlib import contextmanager

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "app.db"


def get_connection():
    """Create and return a SQLite database connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db():
    """Create all database tables if they don't exist."""

    with get_connection() as conn:

        # 1. Companies
        conn.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                name TEXT NOT NULL,
                one_liner TEXT,
                description TEXT,
                website TEXT,
                domain TEXT,
                city TEXT,
                industry TEXT,
                subindustry TEXT,
                tags TEXT,
                team_size INTEGER,
                year_founded INTEGER,
                batch TEXT,
                is_hiring BOOLEAN,
                linkedin TEXT,
                source TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Founders
        conn.execute("""
            CREATE TABLE IF NOT EXISTS founders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                title TEXT,
                bio TEXT,
                linkedin TEXT,
                twitter TEXT,
                avatar TEXT,
                email TEXT,
                email_status TEXT,
                email_confidence TEXT,
                email_source TEXT,
                bio_schools TEXT DEFAULT '[]',
                bio_companies TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (company_id)
                    REFERENCES companies(id)
                    ON DELETE CASCADE,

                UNIQUE(company_id, linkedin)
            )
        """)

        # 3. User profile (parsed resume)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT,
                resume_path TEXT,
                extracted_text TEXT,
                schools TEXT DEFAULT '[]',
                companies TEXT DEFAULT '[]',
                skills TEXT DEFAULT '[]',
                interests TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 4. Matching results
        conn.execute("""
            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER NOT NULL,
                founder_id INTEGER NOT NULL,
                score REAL NOT NULL,
                reasons TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (profile_id)
                    REFERENCES profile(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (founder_id)
                    REFERENCES founders(id)
                    ON DELETE CASCADE,

                UNIQUE(profile_id, founder_id)
            )
        """)

        # 5. Email drafts
        conn.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER NOT NULL,
                founder_id INTEGER NOT NULL,
                subject TEXT,
                body TEXT,
                status TEXT DEFAULT 'draft',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (profile_id)
                    REFERENCES profile(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (founder_id)
                    REFERENCES founders(id)
                    ON DELETE CASCADE
            )
        """)

        # 6. Outreach tracking
        conn.execute("""
            CREATE TABLE IF NOT EXISTS outreach (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id INTEGER NOT NULL,
                founder_id INTEGER NOT NULL,
                draft_id INTEGER,
                sent_at TIMESTAMP,
                stage TEXT DEFAULT 'contacted',
                next_step TEXT,
                next_step_at TIMESTAMP,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (profile_id)
                    REFERENCES profile(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (founder_id)
                    REFERENCES founders(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (draft_id)
                    REFERENCES drafts(id)
                    ON DELETE SET NULL
            )
        """)

        # Indexes for frequently queried columns
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_founders_company
            ON founders(company_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_matches_profile
            ON matches(profile_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_outreach_stage
            ON outreach(stage)
        """)

        migrate(conn)
        conn.commit()


# Columns added after the first version of the schema.
# Safe to run on every start: only missing columns are added.
EXTRA_COLUMNS = {
    "founders": {"email_candidates": "TEXT DEFAULT '[]'", "verification": "TEXT DEFAULT '{}'"},
    "profile": {"summary": "TEXT", "updated_at": "TIMESTAMP"},
    "drafts": {"generation_method": "TEXT", "intended_email": "TEXT", "sent_at": "TIMESTAMP"},
    "outreach": {"updated_at": "TIMESTAMP"},
}


def migrate(conn):
    for table, columns in EXTRA_COLUMNS.items():
        existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for col, definition in columns.items():
            if col not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {definition}")


@contextmanager
def get_db():
    """Provide a database connection with automatic cleanup."""
    conn = get_connection()

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized successfully: {DB_PATH}")
