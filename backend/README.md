# Backend: founder outreach for Indian startups

## Run
```
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp .env.example .env          # fill in, never commit
python -m scripts.load_db     # startups.json -> data/app.db (also migrates columns)
uvicorn app.main:app --reload # http://localhost:8000/docs
```
Optional: `ollama pull qwen2.5:3b` for LLM drafts (falls back to a template if it's not running).

## Flow -> endpoints
| Screen | Endpoint |
|---|---|
| Add background | `POST /profile/resume`, `GET/PUT /profile` |
| People (ranked) | `GET /people?top_k=&industry=&q=&hiring_only=` |
| Profile view | `GET /people/{founder_id}` |
| Drafts | `POST /drafts/generate`, `GET /drafts`, `PUT/DELETE /drafts/{id}` |
| Send (test mode) | `POST /drafts/{id}/send` (always to `TEST_RECIPIENT_EMAIL`) |
| Pipeline | `GET /outreach`, `PATCH /outreach/{id}` |
| Dashboard | `GET /dashboard` |

## Checks
- `python -m tests.test_workflow`: full flow on a copy of the DB, no email sent
- `python -m scripts.verify_emails --limit 20`: MX/SMTP verification on a sample
