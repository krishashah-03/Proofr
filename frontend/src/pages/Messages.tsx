import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type Draft, type PersonDetail, type SendResponse } from '../api'
import {
  Avatar,
  Badge,
  Button,
  Card,
  EmailStatusBadge,
  EmptyState,
  Modal,
  PageHeader,
  ReasonPill,
  Skeleton,
  Spinner,
  cx,
  inputCls,
  relTime,
  toast,
} from '../components/ui'

type Tab = 'draft' | 'sent'

function FounderCard({ draft }: { draft: Draft }) {
  const [p, setP] = useState<PersonDetail | null>(null)
  useEffect(() => {
    let cancelled = false
    setP(null)
    api
      .getPerson(draft.founder_id)
      .then((d) => !cancelled && setP(d))
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [draft.founder_id])

  return (
    <Card className="h-fit space-y-4 p-4">
      <div className="flex items-center gap-3">
        <Avatar src={draft.founder_avatar} name={draft.founder_name} size={48} />
        <div className="min-w-0">
          <div className="truncate font-semibold">{draft.founder_name}</div>
          <div className="truncate text-sm text-muted">
            {draft.founder_title ?? 'Founder'} at {draft.company_name}
          </div>
        </div>
      </div>
      <div className="space-y-1.5 text-sm">
        <div className="text-xs font-semibold uppercase tracking-wide text-muted">To</div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="break-all font-medium">{draft.founder_email ?? 'No email'}</span>
          <EmailStatusBadge status={draft.email_status} confidence={draft.email_confidence} />
        </div>
      </div>
      <div>
        <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">Why this match</div>
        {!p ? (
          <Skeleton className="h-6 w-full" />
        ) : p.reasons.length ? (
          <div className="flex flex-wrap gap-2">
            {p.reasons.map((r, i) => (
              <ReasonPill key={i}>{r.message}</ReasonPill>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted">No specific connection found.</p>
        )}
      </div>
      {p?.one_liner && (
        <div>
          <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">{p.company_name}</div>
          <p className="text-sm text-muted">{p.one_liner}</p>
        </div>
      )}
    </Card>
  )
}

export default function Messages() {
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('draft')
  const [items, setItems] = useState<Draft[]>([])
  const [loading, setLoading] = useState(true)
  const [selId, setSelId] = useState<number | null>(null)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [saving, setSaving] = useState(false)
  const [sending, setSending] = useState(false)
  const [confirmSend, setConfirmSend] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [lastSent, setLastSent] = useState<(SendResponse & { name: string }) | null>(null)

  const load = useCallback(async (t: Tab) => {
    setLoading(true)
    try {
      const list = await api.getDrafts(t)
      setItems(list)
      setSelId((cur) => (cur && list.some((d) => d.id === cur) ? cur : (list[0]?.id ?? null)))
    } catch {
      setItems([])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load(tab)
  }, [tab, load])

  const sel = items.find((d) => d.id === selId) ?? null

  // Load editor fields whenever a different draft is selected.
  useEffect(() => {
    setSubject(sel?.subject ?? '')
    setBody(sel?.body ?? '')
  }, [selId, sel?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const dirty = Boolean(sel && (subject !== sel.subject || body !== sel.body))
  const editable = tab === 'draft'

  const save = async (): Promise<boolean> => {
    if (!sel) return false
    setSaving(true)
    try {
      const updated = await api.updateDraft(sel.id, { subject, body })
      setItems((list) => list.map((d) => (d.id === updated.id ? { ...d, ...updated } : d)))
      toast.success('Draft saved.')
      return true
    } catch {
      return false
    } finally {
      setSaving(false)
    }
  }

  const removeFromList = (id: number) => {
    setItems((list) => {
      const idx = list.findIndex((d) => d.id === id)
      const next = list.filter((d) => d.id !== id)
      setSelId(next[Math.min(idx, next.length - 1)]?.id ?? null)
      return next
    })
  }

  const remove = async () => {
    if (!sel) return
    setConfirmDelete(false)
    try {
      await api.deleteDraft(sel.id)
      removeFromList(sel.id)
      toast.success('Draft deleted.')
    } catch {
      /* toast shown by api layer */
    }
  }

  const send = async () => {
    if (!sel) return
    setConfirmSend(false)
    setSending(true)
    try {
      // Make sure the latest edits are what goes out.
      if (dirty) {
        await api.updateDraft(sel.id, { subject, body })
      }
      const r = await api.sendDraft(sel.id)
      setLastSent({ ...r, name: sel.founder_name })
      removeFromList(sel.id)
      toast.success(`Sent. Delivered to ${r.delivered_to}.`)
    } catch {
      /* toast shown by api layer */
    } finally {
      setSending(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Messages"
        subtitle={tab === 'draft' ? `${items.length} draft${items.length === 1 ? '' : 's'} to review` : `${items.length} sent`}
        actions={
          <div className="flex rounded-xl bg-soft p-1">
            {(['draft', 'sent'] as Tab[]).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={cx(
                  'rounded-lg px-4 py-1.5 text-sm font-semibold transition',
                  tab === t ? 'bg-card text-fg shadow-sm' : 'text-muted hover:text-fg',
                )}
              >
                {t === 'draft' ? 'Drafts' : 'Outbox'}
              </button>
            ))}
          </div>
        }
      />

      <div role="note" className="mb-4 flex items-start gap-3 rounded-xl border border-warn/30 bg-warn-soft px-4 py-3 text-sm text-warn">
        <svg viewBox="0 0 24 24" className="mt-0.5 size-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 9v4M12 17h.01M10.3 3.9L2.4 18a2 2 0 001.7 3h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" />
        </svg>
        <span>
          <strong>Test mode</strong> - this goes to your own test inbox, not the founder.
        </span>
      </div>

      {lastSent && (
        <div className="mb-4 flex items-start justify-between gap-3 rounded-xl border border-ok/30 bg-ok-soft px-4 py-3 text-sm text-ok">
          <div className="space-y-0.5">
            <div className="font-semibold">Sent: email to {lastSent.name}</div>
            <div>
              Delivered to <strong>{lastSent.delivered_to}</strong> &middot; Intended recipient: <strong>{lastSent.intended_recipient}</strong>
              {lastSent.dry_run && ' (dry run, nothing was actually sent)'}
            </div>
            <button className="font-semibold underline" onClick={() => navigate('/pipeline')}>
              View in pipeline
            </button>
          </div>
          <button aria-label="Dismiss" onClick={() => setLastSent(null)} className="opacity-60 hover:opacity-100">
            ✕
          </button>
        </div>
      )}

      {!loading && items.length === 0 ? (
        <Card>
          {tab === 'draft' ? (
            <EmptyState
              title="No drafts yet"
              body="Pick people to email and we will write a first draft for each of them."
              action={
                <Button variant="primary" onClick={() => navigate('/people')}>
                  Pick people to email
                </Button>
              }
            />
          ) : (
            <EmptyState title="Nothing sent yet" body="Emails you send from Drafts show up here." />
          )}
        </Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
          <Card className="max-h-[calc(100vh-300px)] min-h-64 overflow-y-auto">
            {loading && !items.length
              ? Array.from({ length: 5 }).map((_, i) => (
                  <div key={i} className="border-b border-line p-4">
                    <Skeleton className="h-10 w-full" />
                  </div>
                ))
              : items.map((d) => (
                  <button
                    key={d.id}
                    onClick={() => setSelId(d.id)}
                    className={cx(
                      'flex w-full items-start gap-3 border-b border-line p-4 text-left transition last:border-0 hover:bg-soft',
                      d.id === selId && 'bg-accent-soft/60',
                    )}
                  >
                    <Avatar src={d.founder_avatar} name={d.founder_name} />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-semibold">{d.founder_name}</span>
                        <span className="shrink-0 text-xs text-muted">{relTime(d.sent_at ?? d.created_at)}</span>
                      </div>
                      <div className="truncate text-xs text-muted">{d.company_name}</div>
                      <div className="mt-1 truncate text-sm">{d.subject}</div>
                    </div>
                  </button>
                ))}
          </Card>

          {sel && (
            <div className="grid min-w-0 gap-4 xl:grid-cols-[1fr_300px]">
              <Card className="flex min-w-0 flex-col p-5">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-muted">{editable ? 'Edit draft' : 'Sent email'}</span>
                  <div className="flex items-center gap-2">
                    {sel.generation_method && (
                      <Badge tone={sel.generation_method === 'ollama' ? 'accent' : 'neutral'} title="How this draft was written">
                        {sel.generation_method}
                      </Badge>
                    )}
                    {!editable && <Badge tone="ok">Sent {relTime(sel.sent_at ?? sel.created_at)}</Badge>}
                  </div>
                </div>
                <input
                  aria-label="Subject"
                  className={cx(inputCls, 'mb-3 font-semibold')}
                  value={subject}
                  readOnly={!editable}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Subject"
                />
                <textarea
                  aria-label="Body"
                  className={cx(inputCls, 'min-h-80 flex-1 resize-y leading-relaxed')}
                  value={body}
                  readOnly={!editable}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Write your message"
                />
                {editable && (
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                    <Button variant="danger" onClick={() => setConfirmDelete(true)} disabled={sending}>
                      Delete
                    </Button>
                    <div className="flex items-center gap-2">
                      <Button onClick={save} disabled={!dirty || saving || sending}>
                        {saving && <Spinner />} Save
                      </Button>
                      <Button variant="primary" onClick={() => setConfirmSend(true)} disabled={sending || saving || !sel.founder_email}>
                        {sending && <Spinner />} Send
                      </Button>
                    </div>
                  </div>
                )}
              </Card>
              <FounderCard draft={sel} />
            </div>
          )}
        </div>
      )}

      {confirmSend && sel && (
        <Modal title="Send this email?" onClose={() => setConfirmSend(false)}>
          <p className="text-sm text-muted">
            <strong className="text-warn">Test mode:</strong> this goes to your own test inbox, not {sel.founder_name}. The intended recipient (
            {sel.founder_email}) is recorded for reference only.
          </p>
          {dirty && <p className="mt-2 text-sm text-muted">Your unsaved edits will be saved and sent.</p>}
          <div className="mt-5 flex justify-end gap-2">
            <Button onClick={() => setConfirmSend(false)}>Cancel</Button>
            <Button variant="primary" onClick={send}>
              Send
            </Button>
          </div>
        </Modal>
      )}

      {confirmDelete && sel && (
        <Modal title="Delete this draft?" onClose={() => setConfirmDelete(false)}>
          <p className="text-sm text-muted">The draft to {sel.founder_name} will be removed. You can generate a new one from People.</p>
          <div className="mt-5 flex justify-end gap-2">
            <Button onClick={() => setConfirmDelete(false)}>Cancel</Button>
            <Button variant="danger" onClick={remove}>
              Delete
            </Button>
          </div>
        </Modal>
      )}
    </div>
  )
}
