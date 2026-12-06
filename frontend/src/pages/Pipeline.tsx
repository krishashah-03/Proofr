import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type OutreachBoard, type OutreachCard, type Stage } from '../api'
import { Avatar, Button, Card, EmptyState, Field, Modal, PageHeader, Skeleton, Spinner, cx, inputCls, relTime, titleCase, toast } from '../components/ui'

const STAGE_META: Record<Stage, { label: string; sub: string }> = {
  contacted: { label: 'Contacted', sub: 'Waiting for a response' },
  replied: { label: 'Replied', sub: 'Ready for your next move' },
  meeting_set: { label: 'Meeting set', sub: 'Upcoming conversations' },
  completed: { label: 'Completed', sub: 'Coffee chats you have had' },
  no_response: { label: 'No response', sub: 'Gone quiet' },
}

const fmtDue = (iso: string | null) => {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

// <input type="datetime-local"> wants "YYYY-MM-DDTHH:mm"
const toInputDate = (iso: string | null) => (iso ? iso.slice(0, 16) : '')

function EditModal({ card, onClose, onSave }: { card: OutreachCard; onClose: () => void; onSave: (patch: { next_step: string; next_step_at: string; notes: string }) => Promise<void> }) {
  const [next, setNext] = useState(card.next_step ?? '')
  const [at, setAt] = useState(toInputDate(card.next_step_at))
  const [notes, setNotes] = useState(card.notes ?? '')
  const [saving, setSaving] = useState(false)

  return (
    <Modal title={`${card.founder_name} - next steps`} onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault()
          setSaving(true)
          try {
            await onSave({ next_step: next, next_step_at: at, notes })
          } finally {
            setSaving(false)
          }
        }}
      >
        <Field label="Next step">
          <input className={inputCls} value={next} onChange={(e) => setNext(e.target.value)} placeholder="e.g. Send a few times for next week" />
        </Field>
        <Field label="Due">
          <input className={inputCls} type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)} />
        </Field>
        <Field label="Notes">
          <textarea className={cx(inputCls, 'min-h-24 resize-y')} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Anything to remember for the call" />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={saving}>
            {saving && <Spinner />} Save
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function Pipeline() {
  const navigate = useNavigate()
  const [data, setData] = useState<OutreachBoard | null>(null)
  const [loading, setLoading] = useState(true)
  const [dragId, setDragId] = useState<number | null>(null)
  const [overStage, setOverStage] = useState<Stage | null>(null)
  const [editing, setEditing] = useState<OutreachCard | null>(null)

  const load = useCallback(() => {
    api
      .getOutreach()
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  useEffect(load, [load])

  const stages: Stage[] = data?.stages ?? ['contacted', 'replied', 'meeting_set', 'completed', 'no_response']
  const total = data ? stages.reduce((n, s) => n + (data.board[s]?.length ?? 0), 0) : 0

  const replaceCard = (board: OutreachBoard['board'], id: number, fn: (c: OutreachCard) => OutreachCard, moveTo?: Stage) => {
    const next = { ...board }
    let found: OutreachCard | undefined
    for (const s of stages) {
      const list = next[s] ?? []
      const hit = list.find((c) => c.id === id)
      if (hit) {
        found = fn(hit)
        next[s] = list.filter((c) => c.id !== id)
        break
      }
    }
    if (!found) return board
    const dest = moveTo ?? found.stage
    next[dest] = [{ ...found, stage: dest }, ...(next[dest] ?? [])]
    // keep a stable newest-first order when only updating in place
    if (!moveTo) next[dest] = next[dest].sort((a, b) => (b.sent_at ?? '').localeCompare(a.sent_at ?? ''))
    return next
  }

  const moveCard = async (card: OutreachCard, stage: Stage) => {
    if (!data || card.stage === stage) return
    const before = data
    setData({ ...data, board: replaceCard(data.board, card.id, (c) => c, stage) })
    try {
      await api.patchOutreach(card.id, { stage })
      toast.success(`${card.founder_name} moved to ${STAGE_META[stage].label}.`)
    } catch {
      setData(before) // roll back
    }
  }

  const saveEdit = async (card: OutreachCard, patch: { next_step: string; next_step_at: string; notes: string }) => {
    try {
      const updated = await api.patchOutreach(card.id, {
        next_step: patch.next_step,
        next_step_at: patch.next_step_at,
        notes: patch.notes,
      })
      setData((d) =>
        d
          ? {
              ...d,
              board: replaceCard(d.board, card.id, (c) => ({
                ...c,
                next_step: updated.next_step ?? patch.next_step,
                next_step_at: updated.next_step_at ?? (patch.next_step_at || null),
                notes: updated.notes ?? patch.notes,
              })),
            }
          : d,
      )
      setEditing(null)
      toast.success('Saved.')
    } catch {
      /* toast shown by api layer; keep modal open */
    }
  }

  return (
    <div>
      <PageHeader title="Pipeline" subtitle="Drag a card to a new stage, or use the dropdown on the card." />

      {loading ? (
        <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-64" />
          ))}
        </div>
      ) : data && total === 0 ? (
        <Card>
          <EmptyState
            title="No outreach yet"
            body="Everyone you email gets a card here. Send your first draft to start tracking."
            action={
              <Button variant="primary" onClick={() => navigate('/messages')}>
                Go to Messages
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="flex gap-4 overflow-x-auto pb-2">
          {stages.map((s) => {
            const cards = data?.board[s] ?? []
            return (
              <div
                key={s}
                onDragOver={(e) => {
                  e.preventDefault()
                  setOverStage(s)
                }}
                onDragLeave={(e) => {
                  if (!e.currentTarget.contains(e.relatedTarget as Node)) setOverStage(null)
                }}
                onDrop={(e) => {
                  e.preventDefault()
                  setOverStage(null)
                  const card = stages.flatMap((st) => data?.board[st] ?? []).find((c) => c.id === dragId)
                  if (card) moveCard(card, s)
                  setDragId(null)
                }}
                className={cx(
                  'flex min-h-72 min-w-[210px] flex-1 basis-0 flex-col rounded-2xl border bg-card transition',
                  overStage === s && dragId !== null ? 'border-accent ring-2 ring-accent/30' : 'border-line',
                )}
              >
                <div className="flex items-start justify-between border-b border-line p-4">
                  <div>
                    <div className="font-semibold">{STAGE_META[s]?.label ?? titleCase(s)}</div>
                    <div className="text-xs text-muted">{STAGE_META[s]?.sub}</div>
                  </div>
                  <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs font-bold text-accent">{cards.length}</span>
                </div>
                <div className="flex-1 space-y-2.5 overflow-y-auto p-3">
                  {cards.length === 0 && <p className="px-2 py-6 text-center text-xs text-muted">Nothing here yet</p>}
                  {cards.map((c) => (
                    <div
                      key={c.id}
                      draggable
                      onDragStart={(e) => {
                        setDragId(c.id)
                        e.dataTransfer.effectAllowed = 'move'
                        e.dataTransfer.setData('text/plain', String(c.id))
                      }}
                      onDragEnd={() => {
                        setDragId(null)
                        setOverStage(null)
                      }}
                      className={cx(
                        'cursor-grab rounded-xl border border-line bg-bg p-3 transition active:cursor-grabbing',
                        dragId === c.id && 'opacity-40',
                      )}
                    >
                      <div className="flex items-center gap-2.5">
                        <Avatar src={c.founder_avatar} name={c.founder_name} size={32} />
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold">{c.founder_name}</div>
                          <div className="truncate text-xs text-muted">
                            {c.founder_title ?? 'Founder'} at {c.company_name}
                          </div>
                        </div>
                      </div>
                      {c.subject && <div className="mt-2 truncate text-xs text-muted">{c.subject}</div>}
                      <div className="mt-2 flex items-center justify-between gap-2 text-xs">
                        <span className="text-muted">{relTime(c.sent_at)}</span>
                        {c.next_step_at && <span className="font-medium text-accent">Due {fmtDue(c.next_step_at)}</span>}
                      </div>
                      {c.next_step && <div className="mt-1 text-xs font-semibold text-accent">{c.next_step}</div>}
                      <div className="mt-3 flex items-center gap-2">
                        <select
                          aria-label={`Stage for ${c.founder_name}`}
                          value={c.stage}
                          onChange={(e) => moveCard(c, e.target.value as Stage)}
                          className="h-8 min-w-0 flex-1 rounded-lg border border-line bg-card px-2 text-xs"
                        >
                          {stages.map((st) => (
                            <option key={st} value={st}>
                              {STAGE_META[st]?.label ?? titleCase(st)}
                            </option>
                          ))}
                        </select>
                        <Button size="sm" onClick={() => setEditing(c)}>
                          Edit
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {editing && <EditModal card={editing} onClose={() => setEditing(null)} onSave={(p) => saveEdit(editing, p)} />}
    </div>
  )
}
