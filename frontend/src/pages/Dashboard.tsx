import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type DashboardData, type Stage } from '../api'
import { Button, Card, EmptyState, PageHeader, Skeleton, titleCase } from '../components/ui'

const STAGES: Stage[] = ['contacted', 'replied', 'meeting_set', 'completed', 'no_response']

function Stat({ label, value, hint, to }: { label: string; value: number | string; hint?: string; to?: string }) {
  const inner = (
    <Card className={`h-full p-5 ${to ? 'transition hover:border-accent' : ''}`}>
      <div className="text-sm font-medium text-muted">{label}</div>
      <div className="mt-1 text-3xl font-bold tabular-nums">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </Card>
  )
  return to ? <Link to={to}>{inner}</Link> : inner
}

function Activity({ data }: { data: DashboardData['activity'] }) {
  const days = data.filter((d) => d.day)
  if (!days.length) return <p className="py-6 text-center text-sm text-muted">No dated sends to chart yet.</p>
  const max = Math.max(1, ...days.map((d) => d.sent))
  return (
    <div className="flex h-28 items-end gap-2">
      {days.slice(-14).map((d) => (
        <div key={d.day} className="flex flex-1 flex-col items-center gap-1" title={`${d.day}: ${d.sent} sent`}>
          <span className="text-xs tabular-nums text-muted">{d.sent}</span>
          <div className="w-full max-w-10 rounded-t-md bg-accent" style={{ height: `${(d.sent / max) * 72 + 4}px` }} />
          <span className="text-[10px] text-muted">{d.day!.slice(5)}</span>
        </div>
      ))}
    </div>
  )
}

export default function Dashboard() {
  const [d, setD] = useState<DashboardData | null>(null)

  useEffect(() => {
    api
      .getDashboard()
      .then(setD)
      .catch(() => {})
  }, [])

  if (!d) {
    return (
      <div>
        <PageHeader title="Dashboard" />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <div className="mt-4 grid gap-4 xl:grid-cols-2">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </div>
      </div>
    )
  }

  const inPipeline = STAGES.reduce((n, s) => n + (d.pipeline[s] ?? 0), 0)

  return (
    <div className="space-y-4">
      <PageHeader title="Dashboard" subtitle={`${d.founders.toLocaleString()} founders across ${d.companies.toLocaleString()} companies`} />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Card className="flex flex-col justify-between border-accent/40 bg-accent-soft/50 p-5">
          <div>
            <div className="text-sm font-medium text-muted">Ready to send</div>
            <div className="mt-1 text-3xl font-bold tabular-nums">{d.drafts_ready}</div>
          </div>
          <Link to="/messages" className="mt-3 text-sm font-semibold text-accent hover:underline">
            {d.drafts_ready ? `Review ${d.drafts_ready} draft${d.drafts_ready === 1 ? '' : 's'}` : 'No drafts yet - pick people to email'}
          </Link>
        </Card>
        <Stat label="Emails sent" value={d.emails_sent} hint="Test mode: delivered to your test inbox" to="/messages" />
        <Stat label="In your pipeline" value={inPipeline} hint="People you have emailed" to="/pipeline" />
        <Stat label="Replied" value={d.pipeline.replied ?? 0} hint={`${d.pipeline.meeting_set ?? 0} meeting${d.pipeline.meeting_set === 1 ? '' : 's'} set`} to="/pipeline" />
      </div>

      <div>
        <Card className="p-5">
          <h2 className="mb-4 text-base font-semibold">Pipeline</h2>
          <div className="grid grid-cols-5 gap-2">
            {STAGES.map((s) => (
              <Link key={s} to="/pipeline" className="rounded-xl bg-soft p-3 text-center transition hover:bg-line">
                <div className="text-2xl font-bold tabular-nums">{d.pipeline[s] ?? 0}</div>
                <div className="mt-0.5 text-xs text-muted">{titleCase(s)}</div>
              </Link>
            ))}
          </div>
          <h2 className="mb-3 mt-6 text-base font-semibold">Activity</h2>
          <Activity data={d.activity} />
        </Card>

      </div>

      <Card className="p-5">
        <h2 className="mb-3 text-base font-semibold">Follow-ups</h2>
        {d.follow_ups.length === 0 ? (
          <EmptyState
            title="No follow-ups scheduled"
            body="Set a next step on a card in your pipeline and it will show up here."
            action={
              <Link to="/pipeline">
                <Button variant="primary">Open pipeline</Button>
              </Link>
            }
          />
        ) : (
          <ul className="divide-y divide-line">
            {d.follow_ups.map((f) => (
              <li key={f.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                <div className="min-w-0">
                  <span className="font-semibold">{f.founder_name}</span> <span className="text-muted">at {f.company_name}</span>
                  <div className="truncate font-medium text-accent">{f.next_step}</div>
                </div>
                <span className="shrink-0 text-xs text-muted">
                  {f.next_step_at ? new Date(f.next_step_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : 'No date'}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
