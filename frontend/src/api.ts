// Typed client for the FastAPI backend. No secrets live here; only the base URL.

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

// ---------- Types ----------

export interface Profile {
  id: number
  name: string | null
  email: string | null
  summary: string | null
  resume_path: string | null
  schools: string[]
  companies: string[]
  skills: string[]
  interests: string[]
  created_at?: string
  updated_at?: string | null
}

export interface ProfileInput {
  name: string
  email: string
  summary: string
  schools: string[]
  companies: string[]
  skills: string[]
  interests: string[]
}

export interface Reason {
  type: string
  message: string
  email_fact?: string
}

export interface Scores {
  skills: number
  companies: number
  schools: number
  interests: number
  semantic: number
}

export interface PersonRow {
  rank: number
  founder_id: number
  founder_name: string
  founder_title: string | null
  founder_avatar: string | null
  founder_linkedin: string | null
  company_name: string
  company_one_liner: string | null
  company_website: string | null
  company_city: string | null
  company_industry: string | null
  company_team_size: number | null
  company_batch: string | null
  is_hiring: boolean | number
  email: string | null
  email_status: string | null
  email_confidence: string | null
  score: number
  scores: Scores
  reasons: Reason[]
  outreach_status: string | null
}

export interface PeopleResponse {
  total: number
  items: PersonRow[]
}

export interface PeopleQuery {
  top_k?: number
  industry?: string
  q?: string
  hiring_only?: boolean
}

export interface PersonDetail {
  id: number
  name: string
  title: string | null
  bio: string | null
  linkedin: string | null
  twitter: string | null
  avatar: string | null
  email: string | null
  email_status: string | null
  email_confidence: string | null
  email_candidates: string[]
  verification: Record<string, unknown> | null
  company_name: string
  one_liner: string | null
  description: string | null
  website: string | null
  city: string | null
  industry: string | null
  team_size: number | null
  batch: string | null
  is_hiring: boolean | number
  cofounders: { id: number; name: string; title: string | null }[]
  score: number
  scores: Scores
  reasons: Reason[]
  outreach_status: string | null
}

export interface Draft {
  id: number
  founder_id: number
  subject: string
  body: string
  status: string
  generation_method: string | null
  intended_email: string | null
  sent_at: string | null
  created_at: string
  founder_name: string
  founder_title: string | null
  founder_avatar: string | null
  founder_email: string | null
  email_status: string | null
  email_confidence: string | null
  company_name: string
}

export interface GenerateResponse {
  created: number
  items: Draft[]
}

export interface SendResponse {
  success: boolean
  draft_id: number
  outreach_id: number
  sent_at: string
  delivered_to: string
  intended_recipient: string
  dry_run?: boolean
}

export type Stage = 'contacted' | 'replied' | 'meeting_set' | 'completed' | 'no_response'

export interface OutreachCard {
  id: number
  founder_id: number
  draft_id: number | null
  founder_name: string
  founder_title: string | null
  founder_avatar: string | null
  company_name: string
  subject: string | null
  sent_at: string | null
  stage: Stage
  next_step: string | null
  next_step_at: string | null
  notes: string | null
}

export interface OutreachBoard {
  stages: Stage[]
  board: Record<Stage, OutreachCard[]>
}

export interface OutreachPatch {
  stage?: Stage
  next_step?: string | null
  next_step_at?: string | null
  notes?: string | null
}

export interface DashboardData {
  has_profile: boolean
  companies: number
  founders: number
  drafts_ready: number
  emails_sent: number
  pipeline: Record<Stage, number>
  email_status: Record<string, number>
  activity: { day: string | null; sent: number }[]
  follow_ups: FollowUp[]
}

export interface FollowUp {
  id: number
  next_step: string
  next_step_at: string | null
  stage: Stage
  founder_name: string
  company_name: string
}

// ---------- Errors + toast hook ----------

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export const ERROR_EVENT = 'api-error'

function detailToMessage(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        if (d && typeof d === 'object' && 'msg' in d) {
          const loc = Array.isArray((d as { loc?: unknown[] }).loc)
            ? (d as { loc: unknown[] }).loc.filter((x) => x !== 'body' && x !== 'query').join('.')
            : ''
          return loc ? `${loc}: ${(d as { msg: string }).msg}` : (d as { msg: string }).msg
        }
        return String(d)
      })
      .join('; ')
  }
  return fallback
}

/** Report an error to the global toast. Called automatically for failed requests. */
export function reportError(err: unknown) {
  const message = err instanceof Error ? err.message : String(err)
  window.dispatchEvent(new CustomEvent(ERROR_EVENT, { detail: message }))
}

async function request<T>(path: string, init: RequestInit = {}, query?: Record<string, unknown>): Promise<T> {
  let url = `${API_URL}${path}`
  if (query) {
    const params = new URLSearchParams()
    for (const [k, v] of Object.entries(query)) {
      if (v === undefined || v === null || v === '' || v === false) continue
      params.set(k, String(v))
    }
    const qs = params.toString()
    if (qs) url += `?${qs}`
  }

  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    const err = new ApiError(`Cannot reach the backend at ${API_URL}. Is it running?`, 0)
    reportError(err)
    throw err
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = await res.json()
      message = detailToMessage(body?.detail, message)
    } catch {
      /* non-JSON error body */
    }
    const err = new ApiError(message, res.status)
    reportError(err)
    throw err
  }

  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

// ---------- Endpoints ----------

export const api = {
  // profile
  getProfile: () => request<Profile>('/profile'),
  uploadResume: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request<Profile>('/profile/resume', { method: 'POST', body: fd })
  },
  updateProfile: (body: ProfileInput) => request<Profile>('/profile', json('PUT', body)),

  // dashboard
  getDashboard: () => request<DashboardData>('/dashboard'),

  // people
  getPeople: (q: PeopleQuery = {}) =>
    request<PeopleResponse>('/people', {}, { top_k: 50, ...q } as Record<string, unknown>),
  getPerson: (id: number) => request<PersonDetail>(`/people/${id}`),

  // drafts
  generateDrafts: (body: { founder_ids?: number[]; top_n?: number }) =>
    request<GenerateResponse>('/drafts/generate', json('POST', body)),
  getDrafts: (status: 'draft' | 'sent' | '' = 'draft') => request<Draft[]>('/drafts', {}, { status: status || undefined }),
  updateDraft: (id: number, body: { subject?: string; body?: string }) =>
    request<Draft>(`/drafts/${id}`, json('PUT', body)),
  deleteDraft: (id: number) => request<unknown>(`/drafts/${id}`, { method: 'DELETE' }),
  sendDraft: (id: number) => request<SendResponse>(`/drafts/${id}/send`, { method: 'POST' }),

  // outreach
  getOutreach: () => request<OutreachBoard>('/outreach'),
  patchOutreach: (id: number, body: OutreachPatch) => request<OutreachCard>(`/outreach/${id}`, json('PATCH', body)),
}
