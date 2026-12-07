# Proofr: Cold-Emailing Tool for Indian Startups

Upload a CV, get founders of Indian startups ranked by what you actually share with them, review a truthful personalised email, send it to yourself in test mode, and track outreach on a pipeline board.

- **Live app:** https://proofr-olive.vercel.app
- **API docs:** https://proofr-bc3m.onrender.com/docs (free tier, first request can take ~1 min to wake)
- **Methodology doc:** <add Google Doc link>

## Features

| Screen | What it does |
|---|---|
| Profile | Upload a CV (PDF/DOCX); schools, employers, skills and interests are extracted and editable |
| People | 279 founders from 129 Indian startups, ranked with the reason for each match |
| Dossier | Founder bio, company, score breakdown, email and its confidence |
| Messages | Drafts built only from shared facts; edit, then test-send to your own inbox |
| Pipeline | Contacted → Replied → Meeting set → Completed |
| Dashboard | Drafts ready, emails sent, pipeline counts, email-verification status |

## Architecture

```mermaid
flowchart TD
    FE["Frontend · Vercel<br/>React + Vite + Tailwind"] -->|REST / JSON| API

    subgraph BE["Backend · FastAPI on Render"]
        API["API layer<br/>main.py → workflow.py"] --> DB[("SQLite<br/>seeded from startups.json")]
        API --> P["Resume parser<br/>+ extractor"]
        API --> M["Matcher<br/>5 signals + reasons"]
        API --> D["Drafter<br/>facts only, validated"]
        API --> ML["Mailer<br/>test inbox only"]
        F["Email finder<br/>patterns → MX → SMTP"] --> DB
    end

    M -.-> EMB["MiniLM embeddings<br/>(local, optional)"]
    D -.-> LLM["Ollama · Qwen2.5<br/>(local, optional)"]
    ML --> SMTP["Gmail SMTP<br/>→ your inbox"]
    F --> MX["Founder mail servers<br/>MX + RCPT only"]
```

Dotted = runs locally only; the hosted demo falls back to keyword matching and template drafts.

## Run locally

**Backend**
```bash
cd backend
python -m venv venv && venv\Scripts\activate      # macOS/Linux: source venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # optional, for embeddings
pip install -r requirements-local.txt              # or requirements.txt for the lean set
cp .env.example .env                               # fill in, never commit
python -m scripts.load_db                          # load startups.json into SQLite
uvicorn app.main:app --reload                      # http://localhost:8000/docs
```
Optional LLM drafts: install [Ollama](https://ollama.com) and run `ollama pull qwen2.5:3b`.

**Frontend**
```bash
cd frontend
npm install
echo VITE_API_URL=http://localhost:8000 > .env
npm run dev                                        # http://localhost:5173
```

**Checks**
```bash
cd backend
python -m tests.test_workflow                      # full flow on a DB copy, nothing emailed
python -m scripts.verify_emails --limit 20         # MX/SMTP checks (needs port 25 open)
```

## Environment variables (backend)

| Variable | Purpose |
|---|---|
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | Gmail SMTP (use an app password) |
| `TEST_RECIPIENT_EMAIL` | Every send goes here, never to founders |
| `FRONTEND_ORIGINS` | Comma-separated origins allowed by CORS |
| `DRY_RUN` | `1` records sends without contacting SMTP |
| `OLLAMA_URL`, `OLLAMA_MODEL` | Local LLM (optional) |

## Data and safety
- **Emails:** pattern candidates verified by MX, SMTP and catch-all checks; each founder carries a confidence label.
- **Test mode:** the mailer refuses any recipient other than `TEST_RECIPIENT_EMAIL`. No real founder is emailed.
- **Secrets:** only in `.env` / hosting environment variables; `.env` and `app.db` are gitignored.
