import { useEffect, useState } from 'react'
import { api, type PersonDetail, type Scores } from '../api'
import { Avatar, Badge, Button, Card, ConfidenceBadge, EmailStatusBadge, ReasonPill, Skeleton, StageBadge, Spinner, titleCase, toast } from './ui'

const SCORE_LABELS: Record<keyof Scores, string> = {
  skills: 'Skills',
  companies: 'Companies',
  schools: 'Schools',
  interests: 'Interests',
  semantic: 'Semantic fit',
}

function ScoreBars({ scores }: { scores: Scores }) {
  const entries = Object.entries(scores) as [keyof Scores, number][]
  const max = Math.max(1, ...entries.map(([, v]) => v))
  return (
    <div className="space-y-2.5">
      {entries.map(([k, v]) => (
        <div key={k} className="flex items-center gap-3 text-sm">
          <span className="w-24 shrink-0 text-muted">{SCORE_LABELS[k] ?? titleCase(k)}</span>
          <div className="h-2 flex-1 overflow-hidden rounded-full bg-soft">
            <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${Math.min(100, (v / max) * 100)}%` }} />
          </div>
          <span className="w-10 text-right font-semibold tabular-nums">{v.toFixed(1)}</span>
        </div>
      ))}
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-line pt-5">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
      {children}
    </section>
  )
}

export default function Dossier({
  id,
  onClose,
  onDraft,
  drafting,
}: {
  id: number
  onClose: () => void
  onDraft: (id: number) => void
  drafting: boolean
}) {
  const [p, setP] = useState<PersonDetail | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    setP(null)
    setFailed(false)
    api
      .getPerson(id)
      .then((d) => !cancelled && setP(d))
      .catch(() => !cancelled && setFailed(true))
    return () => {
      cancelled = true
    }
  }, [id])

  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast.success('Copied.'))

  return (
    <Card className="flex h-full flex-col overflow-hidden shadow-xl">
      <div className="flex items-center justify-between border-b border-line px-5 py-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-muted">Dossier</span>
        <button onClick={onClose} aria-label="Close dossier" className="rounded-lg p-1.5 text-muted hover:bg-soft">
          <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-5">
        {failed && <p className="text-sm text-muted">Could not load this person. Close the panel and try again.</p>}
        {!p && !failed && (
          <div className="space-y-4">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        )}

        {p && (
          <>
            <div className="flex items-start gap-4">
              <Avatar src={p.avatar} name={p.name} size={64} />
              <div className="min-w-0 flex-1">
                <h2 className="text-xl font-bold leading-tight">{p.name}</h2>
                <p className="text-sm text-muted">
                  {p.title ?? 'Founder'} at {p.company_name}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  {Boolean(p.is_hiring) && <Badge tone="ok">Hiring</Badge>}
                  <StageBadge stage={p.outreach_status} />
                  {p.linkedin && (
                    <a href={p.linkedin} target="_blank" rel="noreferrer" className="text-xs font-semibold text-accent hover:underline">
                      LinkedIn
                    </a>
                  )}
                  {p.twitter && (
                    <a href={p.twitter.startsWith('http') ? p.twitter : `https://twitter.com/${p.twitter.replace('@', '')}`} target="_blank" rel="noreferrer" className="text-xs font-semibold text-accent hover:underline">
                      Twitter
                    </a>
                  )}
                </div>
              </div>
              <div className="text-right">
                <div className="text-2xl font-bold tabular-nums">{p.score.toFixed(1)}</div>
                <div className="text-xs text-muted">match score</div>
              </div>
            </div>

            <Button variant="primary" className="w-full" onClick={() => onDraft(p.id)} disabled={drafting}>
              {drafting && <Spinner />} Draft email
            </Button>

            <Section title="Why this match">
              {p.reasons.length ? (
                <div className="flex flex-wrap gap-2">
                  {p.reasons.map((r, i) => (
                    <ReasonPill key={i}>{r.message}</ReasonPill>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted">No specific connection found yet. Add more to your profile to improve this.</p>
              )}
            </Section>

            <Section title="Score breakdown">
              <ScoreBars scores={p.scores} />
            </Section>

            <Section title="Bio">
              <p className="whitespace-pre-line text-sm leading-relaxed">{p.bio || <span className="text-muted">No bio available.</span>}</p>
            </Section>

            <Section title="Company">
              <div className="space-y-2 text-sm">
                <div className="font-semibold">{p.company_name}</div>
                {p.one_liner && <p className="text-muted">{p.one_liner}</p>}
                {p.description && <p className="whitespace-pre-line leading-relaxed">{p.description}</p>}
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2 pt-1">
                  {[
                    ['Industry', p.industry],
                    ['City', p.city],
                    ['Team size', p.team_size],
                    ['Batch', p.batch],
                  ].map(([k, v]) => (
                    <div key={String(k)}>
                      <dt className="text-xs text-muted">{k}</dt>
                      <dd className="font-medium">{v ?? '-'}</dd>
                    </div>
                  ))}
                </dl>
                {p.website && (
                  <a href={p.website} target="_blank" rel="noreferrer" className="inline-block text-sm font-semibold text-accent hover:underline">
                    {p.website.replace(/^https?:\/\//, '')}
                  </a>
                )}
              </div>
            </Section>

            {p.cofounders.length > 0 && (
              <Section title="Co-founders">
                <ul className="space-y-1 text-sm">
                  {p.cofounders.map((c) => (
                    <li key={c.id}>
                      <span className="font-medium">{c.name}</span> <span className="text-muted">{c.title}</span>
                    </li>
                  ))}
                </ul>
              </Section>
            )}

            <Section title="Email">
              {p.email ? (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={() => copy(p.email!)} title="Copy" className="text-sm font-semibold hover:text-accent">
                      {p.email}
                    </button>
                    <EmailStatusBadge status={p.email_status} />
                    <ConfidenceBadge confidence={p.email_confidence} />
                  </div>
                  {p.email_candidates.length > 1 && (
                    <div>
                      <p className="mb-1.5 text-xs text-muted">Other addresses we considered</p>
                      <ul className="flex flex-wrap gap-1.5">
                        {p.email_candidates.map((c) => (
                          <li key={c}>
                            <button
                              onClick={() => copy(c)}
                              className={`rounded-lg px-2 py-1 text-xs ${c === p.email ? 'bg-accent-soft font-semibold text-accent' : 'bg-soft text-muted hover:text-fg'}`}
                            >
                              {c}
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {p.verification && Object.values(p.verification).some((v) => v !== null) && (
                    <div className="flex flex-wrap gap-2 text-xs text-muted">
                      {Object.entries(p.verification).map(([k, v]) => (
                        <span key={k}>
                          {k.toUpperCase()}: {v === null ? 'unknown' : String(v)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-muted">No email found for this person.</p>
              )}
            </Section>
          </>
        )}
      </div>
    </Card>
  )
}
