# Proofr frontend

React + Vite + TypeScript + Tailwind CSS + React Router. Talks to the FastAPI backend with plain `fetch`; there is no state library and no secret in this code.

## Run it

Start the backend first (it listens on http://localhost:8000 and allows CORS from http://localhost:5173), then:

```bash
cd frontend
npm i
npm run dev      # http://localhost:5173
```

Other scripts: `npm run build` (typecheck + production build), `npm run lint`.

### Configuration

The API base URL comes from `VITE_API_URL` and defaults to `http://localhost:8000`. To change it, copy `.env.example` to `.env` and edit it. It is a public value that ships in the bundle, so never put a secret in a `VITE_` variable.

## Pages

| Route | What it does | Endpoints |
| --- | --- | --- |
| `/profile` | Upload a CV, edit extracted name, email, schools, companies, skills and interests as chips | `POST /profile/resume`, `GET/PUT /profile` |
| `/` | Ready-to-send drafts, emails sent, pipeline counts, email-quality chart, follow-ups | `GET /dashboard` |
| `/people` | Ranked table with search, industry filter, hiring toggle, selection and draft generation | `GET /people`, `POST /drafts/generate` |
| `/people/:id` | Dossier side panel: why-match pills, score breakdown, bio, company, email and candidates | `GET /people/{id}` |
| `/messages` | Drafts and Outbox. Edit, save, delete and send, with a test-mode banner | `GET/PUT/DELETE /drafts`, `POST /drafts/{id}/send` |
| `/pipeline` | Kanban with drag-and-drop or a stage dropdown, plus an edit modal for next step, due date and notes | `GET /outreach`, `PATCH /outreach/{id}` |

If `GET /dashboard` reports `has_profile=false`, every page redirects to `/profile` first.

## Notes

- All endpoints are typed in `src/api.ts`. Backend `detail` messages show up in a toast.
- Sending is in **test mode**: emails go to the backend's configured test inbox, not the founder. The UI says so before and after sending and shows `delivered_to` and `intended_recipient`.
- Light/dark theme is a toggle in the sidebar and is remembered in `localStorage`.
