import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, type PersonRow } from '../api'
import Dossier from '../components/Dossier'
import {
  Avatar,
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Skeleton,
  Spinner,
  StageBadge,
  cx,
  inputCls,
  toast,
} from '../components/ui'

function useDebounced<T>(value: T, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export default function People() {
  const { id } = useParams()
  const openId = id ? Number(id) : null
  const navigate = useNavigate()

  const [q, setQ] = useState('')
  const [industry, setIndustry] = useState('')
  const [hiringOnly, setHiringOnly] = useState(false)
  const [topK, setTopK] = useState(50)
  const [industries, setIndustries] = useState<string[]>([])
  const [rows, setRows] = useState<PersonRow[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [busy, setBusy] = useState<'selected' | 'top10' | number | null>(null)

  const dq = useDebounced(q)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .getPeople({ top_k: topK, industry, q: dq, hiring_only: hiringOnly })
      .then((r) => {
        if (cancelled) return
        setRows(r.items)
        setTotal(r.total)
        // Remember every industry we have seen so the filter never shrinks to one option.
        setIndustries((prev) => {
          const next = new Set(prev)
          r.items.forEach((i) => i.company_industry && next.add(i.company_industry))
          return [...next].sort()
        })
      })
      .catch(() => !cancelled && setRows([]))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [dq, industry, hiringOnly, topK])

  // Any filter change resets pagination.
  useEffect(() => setTopK(50), [dq, industry, hiringOnly])

  const allSelected = rows.length > 0 && rows.every((r) => selected.has(r.founder_id))

  const toggle = (fid: number) =>
    setSelected((s) => {
      const n = new Set(s)
      if (n.has(fid)) n.delete(fid)
      else n.add(fid)
      return n
    })

  const generate = useCallback(
    async (body: { founder_ids?: number[]; top_n?: number }, key: typeof busy) => {
      setBusy(key)
      try {
        const r = await api.generateDrafts(body)
        if (r.created === 0) toast.success('No new drafts: those people already have one.')
        else toast.success(`${r.created} draft${r.created === 1 ? '' : 's'} ready to review.`)
        setSelected(new Set())
        navigate('/messages')
      } catch {
        /* toast shown by api layer */
      } finally {
        setBusy(null)
      }
    },
    [navigate],
  )

  const filtersActive = Boolean(dq || industry || hiringOnly)
  const skeletonRows = useMemo(() => Array.from({ length: 8 }), [])

  return (
    <div className="relative">
      <PageHeader
        title="People"
        subtitle={loading && !rows.length ? 'Loading...' : `${total.toLocaleString()} ranked for you${filtersActive ? ' (filtered)' : ''}`}
        actions={
          <>
            <Button variant="soft" onClick={() => generate({ founder_ids: [...selected] }, 'selected')} disabled={!selected.size || busy !== null}>
              {busy === 'selected' && <Spinner />} Draft emails for selected{selected.size ? ` (${selected.size})` : ''}
            </Button>
            <Button variant="primary" onClick={() => generate({ top_n: 10 }, 'top10')} disabled={busy !== null}>
              {busy === 'top10' && <Spinner />} Start: draft today's top 10
            </Button>
          </>
        }
      />

      <Card className="mb-4 flex flex-wrap items-center gap-3 p-3">
        <div className="relative min-w-56 flex-1">
          <svg viewBox="0 0 24 24" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-3.5-3.5" />
          </svg>
          <input className={cx(inputCls, 'pl-9')} placeholder="Search founders, companies, keywords" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className={cx(inputCls, '!w-48')} value={industry} onChange={(e) => setIndustry(e.target.value)} aria-label="Industry">
          <option value="">All industries</option>
          {industries.map((i) => (
            <option key={i}>{i}</option>
          ))}
        </select>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium">
          <input type="checkbox" className="size-4 accent-[var(--accent)]" checked={hiringOnly} onChange={(e) => setHiringOnly(e.target.checked)} />
          Hiring only
        </label>
        {filtersActive && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setQ('')
              setIndustry('')
              setHiringOnly(false)
            }}
          >
            Clear
          </Button>
        )}
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1100px] text-left text-sm">
            <thead className="bg-soft text-xs font-semibold uppercase tracking-wide text-muted">
              <tr>
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    aria-label="Select all"
                    className="size-4 accent-[var(--accent)]"
                    checked={allSelected}
                    onChange={() => setSelected(allSelected ? new Set() : new Set(rows.map((r) => r.founder_id)))}
                  />
                </th>
                <th className="w-14 px-2 py-3">Rank</th>
                <th className="px-3 py-3">Person</th>
                <th className="px-3 py-3">Company</th>
                <th className="px-3 py-3">Industry</th>
                <th className="px-3 py-3">City</th>
                <th className="px-3 py-3">Hiring</th>
                <th className="px-3 py-3">Connection</th>
                <th className="px-3 py-3 text-right">Score</th>
                <th className="px-3 py-3">Email</th>
                <th className="px-3 py-3">Outreach</th>
              </tr>
            </thead>
            <tbody>
              {loading &&
                !rows.length &&
                skeletonRows.map((_, i) => (
                  <tr key={i} className="border-t border-line">
                    <td colSpan={11} className="px-4 py-3">
                      <Skeleton className="h-8 w-full" />
                    </td>
                  </tr>
                ))}
              {rows.map((r) => (
                <tr
                  key={r.founder_id}
                  onClick={() => navigate(`/people/${r.founder_id}`)}
                  className={cx(
                    'cursor-pointer border-t border-line transition hover:bg-soft',
                    openId === r.founder_id && 'bg-accent-soft/60',
                    loading && 'opacity-60',
                  )}
                >
                  <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      aria-label={`Select ${r.founder_name}`}
                      className="size-4 accent-[var(--accent)]"
                      checked={selected.has(r.founder_id)}
                      onChange={() => toggle(r.founder_id)}
                    />
                  </td>
                  <td className="px-2 py-3 text-muted tabular-nums">{r.rank}</td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-3">
                      <Avatar src={r.founder_avatar} name={r.founder_name} />
                      <div className="min-w-0">
                        <div className="truncate font-semibold text-accent">{r.founder_name}</div>
                        <div className="truncate text-xs text-muted">{r.founder_title}</div>
                      </div>
                    </div>
                  </td>
                  <td className="max-w-48 px-3 py-3">
                    <div className="truncate font-medium">{r.company_name}</div>
                  </td>
                  <td className="px-3 py-3 text-muted">{r.company_industry ?? '-'}</td>
                  <td className="px-3 py-3 text-muted">{r.company_city ?? '-'}</td>
                  <td className="px-3 py-3">{r.is_hiring ? <Badge tone="ok">Hiring</Badge> : <span className="text-muted">-</span>}</td>
                  <td className="max-w-64 px-3 py-3 text-muted">
                    <div className="line-clamp-2">{r.reasons[0]?.message ?? '-'}</div>
                  </td>
                  <td className="px-3 py-3 text-right font-semibold tabular-nums">{r.score.toFixed(1)}</td>
                  <td className="px-3 py-3">
                    {r.email ? <span className="block max-w-56 truncate text-muted" title={r.email}>{r.email}</span> : <span className="text-muted">-</span>}
                  </td>
                  <td className="px-3 py-3">
                    <StageBadge stage={r.outreach_status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!loading && rows.length === 0 && (
          <EmptyState
            title={filtersActive ? 'No one matches those filters' : 'No people yet'}
            body={filtersActive ? 'Try a broader search or clear the filters.' : 'Load the founder dataset in the backend, then refresh.'}
            action={
              filtersActive && (
                <Button
                  variant="primary"
                  onClick={() => {
                    setQ('')
                    setIndustry('')
                    setHiringOnly(false)
                  }}
                >
                  Clear filters
                </Button>
              )
            }
          />
        )}

        {rows.length > 0 && (
          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-muted">
            <span>
              Showing {rows.length} of {total.toLocaleString()}
            </span>
            {rows.length < total && topK < 500 && (
              <Button size="sm" onClick={() => setTopK((k) => Math.min(500, k + 50))} disabled={loading}>
                {loading && <Spinner />} Show 50 more
              </Button>
            )}
          </div>
        )}
      </Card>

      {openId !== null && (
        <>
          <div className="fixed inset-0 z-30 bg-black/20" onClick={() => navigate('/people')} />
          <div className="fixed inset-y-4 right-4 z-40 w-[560px] max-w-[calc(100vw-2rem)]">
            <Dossier id={openId} onClose={() => navigate('/people')} onDraft={(fid) => generate({ founder_ids: [fid] }, fid)} drafting={busy === openId} />
          </div>
        </>
      )}
    </div>
  )
}
