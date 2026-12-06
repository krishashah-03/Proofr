import { useEffect, useRef, useState, type ReactNode } from 'react'
import { ERROR_EVENT } from '../api'

// ---------- helpers ----------

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('')
}

export function relTime(iso: string | null | undefined) {
  if (!iso) return ''
  const t = new Date(iso.includes('T') || iso.endsWith('Z') ? iso : iso.replace(' ', 'T') + 'Z').getTime()
  if (Number.isNaN(t)) return ''
  const s = Math.max(0, (Date.now() - t) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}

export const titleCase = (s: string) => s.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())

// ---------- primitives ----------

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cx('rounded-2xl border border-line bg-card', className)}>{children}</div>
}

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'soft' | 'ghost' | 'danger'
  size?: 'sm' | 'md'
}

export function Button({ variant = 'soft', size = 'md', className, ...rest }: BtnProps) {
  const v = {
    primary: 'bg-accent text-white hover:bg-accent-hover',
    soft: 'bg-soft text-fg hover:bg-line',
    ghost: 'text-muted hover:bg-soft hover:text-fg',
    danger: 'bg-bad-soft text-bad hover:opacity-80',
  }[variant]
  const s = size === 'sm' ? 'h-8 px-3 text-xs' : 'h-10 px-4 text-sm'
  return (
    <button
      {...rest}
      className={cx(
        'inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition disabled:opacity-50',
        v,
        s,
        className,
      )}
    />
  )
}

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      className={cx('inline-block size-4 animate-spin rounded-full border-2 border-current border-t-transparent', className)}
      aria-hidden
    />
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('skeleton', className)} />
}

type Tone = 'neutral' | 'accent' | 'ok' | 'warn' | 'bad'
const tones: Record<Tone, string> = {
  neutral: 'bg-soft text-muted',
  accent: 'bg-accent-soft text-accent',
  ok: 'bg-ok-soft text-ok',
  warn: 'bg-warn-soft text-warn',
  bad: 'bg-bad-soft text-bad',
}

export function Badge({ tone = 'neutral', children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return (
    <span
      title={title}
      className={cx('inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold', tones[tone])}
    >
      {children}
    </span>
  )
}

const EMAIL_STATUS: Record<string, { label: string; tone: Tone; hint: string }> = {
  verified: { label: 'Verified', tone: 'ok', hint: 'Mailbox confirmed to exist' },
  found_manually: { label: 'Found manually', tone: 'ok', hint: 'Address found from a real source' },
  pattern_guess_unverified: { label: 'Guessed', tone: 'warn', hint: 'Pattern guess, not verified' },
  personal_address: { label: 'Personal', tone: 'neutral', hint: 'Personal address (e.g. Gmail)' },
  generic_company_inbox: { label: 'Generic inbox', tone: 'neutral', hint: 'Shared inbox such as info@' },
  domain_mismatch: { label: 'Domain mismatch', tone: 'bad', hint: 'Email domain differs from company site' },
}

export function emailStatusMeta(status: string | null | undefined) {
  if (!status) return { label: 'No email', tone: 'neutral' as Tone, hint: 'No email on file' }
  return EMAIL_STATUS[status] ?? { label: titleCase(status), tone: 'neutral' as Tone, hint: status }
}

export function EmailStatusBadge({ status, confidence }: { status: string | null; confidence?: string | null }) {
  const m = emailStatusMeta(status)
  return (
    <Badge tone={m.tone} title={confidence ? `${m.hint} (confidence: ${confidence})` : m.hint}>
      {m.label}
    </Badge>
  )
}

export function ConfidenceBadge({ confidence }: { confidence: string | null }) {
  if (!confidence) return null
  const tone: Tone = confidence === 'high' ? 'ok' : confidence === 'medium' ? 'warn' : 'bad'
  return <Badge tone={tone}>{titleCase(confidence)} confidence</Badge>
}

export function StageBadge({ stage }: { stage: string | null }) {
  if (!stage) return <span className="text-muted">-</span>
  const tone: Tone =
    stage === 'completed' ? 'ok' : stage === 'replied' || stage === 'meeting_set' ? 'accent' : stage === 'no_response' ? 'neutral' : 'warn'
  return <Badge tone={tone}>{titleCase(stage)}</Badge>
}

export function Avatar({ src, name, size = 36 }: { src?: string | null; name: string; size?: number }) {
  const [failed, setFailed] = useState(false)
  const style = { width: size, height: size, fontSize: size * 0.38 }
  if (src && !failed) {
    return (
      <img
        src={src}
        alt=""
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
        style={style}
        className="shrink-0 rounded-full bg-soft object-cover"
      />
    )
  }
  return (
    <span
      style={style}
      className="inline-flex shrink-0 items-center justify-center rounded-full bg-accent-soft font-semibold text-accent"
    >
      {initials(name) || '?'}
    </span>
  )
}

export function ReasonPill({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
      <span className="size-1.5 rounded-full bg-accent" />
      {children}
    </span>
  )
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string
  body?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center">
      <div className="mb-1 flex size-12 items-center justify-center rounded-full bg-accent-soft text-accent">
        <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path d="M4 6h16v12H4z M4 7l8 6 8-6" strokeLinejoin="round" />
        </svg>
      </div>
      <h3 className="text-base font-semibold">{title}</h3>
      {body && <p className="max-w-sm text-sm text-muted">{body}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function Modal({
  title,
  onClose,
  children,
}: {
  title: string
  onClose: () => void
  children: ReactNode
}) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [onClose])
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div role="dialog" aria-modal aria-label={title} className="w-full max-w-md rounded-2xl border border-line bg-card p-5 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded-lg p-1 text-muted hover:bg-soft">
            <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

export const inputCls =
  'w-full rounded-xl border border-line bg-card px-3 py-2 text-sm text-fg placeholder:text-muted/70 focus:border-accent focus:outline-none'

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted">{label}</span>
      {children}
    </label>
  )
}

/** Editable chip list: Enter or comma adds, x removes. */
export function ChipInput({
  label,
  values,
  onChange,
  placeholder,
}: {
  label: string
  values: string[]
  onChange: (v: string[]) => void
  placeholder?: string
}) {
  const [draft, setDraft] = useState('')
  const ref = useRef<HTMLInputElement>(null)

  const add = (raw: string) => {
    const items = raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .filter((s) => !values.some((v) => v.toLowerCase() === s.toLowerCase()))
    if (items.length) onChange([...values, ...items])
    setDraft('')
  }

  return (
    <div>
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-muted">{label}</span>
      <div
        className="flex min-h-11 flex-wrap items-center gap-1.5 rounded-xl border border-line bg-card p-2 focus-within:border-accent"
        onClick={() => ref.current?.focus()}
      >
        {values.map((v) => (
          <span key={v} className="inline-flex items-center gap-1 rounded-full bg-accent-soft py-1 pl-3 pr-1.5 text-xs font-semibold text-accent">
            {v}
            <button
              type="button"
              aria-label={`Remove ${v}`}
              onClick={(e) => {
                e.stopPropagation()
                onChange(values.filter((x) => x !== v))
              }}
              className="rounded-full p-0.5 hover:bg-accent/20"
            >
              <svg viewBox="0 0 24 24" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </span>
        ))}
        <input
          ref={ref}
          value={draft}
          placeholder={values.length ? '' : placeholder}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ',') {
              e.preventDefault()
              add(draft)
            } else if (e.key === 'Backspace' && !draft && values.length) {
              onChange(values.slice(0, -1))
            }
          }}
          onBlur={() => draft.trim() && add(draft)}
          className="min-w-32 flex-1 bg-transparent px-1 text-sm outline-none"
        />
      </div>
    </div>
  )
}

// ---------- toasts ----------

interface ToastItem {
  id: number
  kind: 'error' | 'success'
  text: string
}

let pushToast: (kind: ToastItem['kind'], text: string) => void = () => {}
export const toast = {
  error: (text: string) => pushToast('error', text),
  success: (text: string) => pushToast('success', text),
}

export function Toaster() {
  const [items, setItems] = useState<ToastItem[]>([])

  useEffect(() => {
    let n = 0
    const add = (kind: ToastItem['kind'], text: string) => {
      const id = ++n
      setItems((prev) => [...prev.slice(-3), { id, kind, text }])
      setTimeout(() => setItems((prev) => prev.filter((t) => t.id !== id)), kind === 'error' ? 7000 : 4000)
    }
    pushToast = add
    const onErr = (e: Event) => add('error', (e as CustomEvent<string>).detail)
    window.addEventListener(ERROR_EVENT, onErr)
    return () => {
      window.removeEventListener(ERROR_EVENT, onErr)
      pushToast = () => {}
    }
  }, [])

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2">
      {items.map((t) => (
        <div
          key={t.id}
          role={t.kind === 'error' ? 'alert' : 'status'}
          className={cx(
            'toast-in pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-lg',
            t.kind === 'error' ? 'border-bad/30 bg-bad-soft text-bad' : 'border-ok/30 bg-ok-soft text-ok',
          )}
        >
          <span className="flex-1 font-medium">{t.text}</span>
          <button
            aria-label="Dismiss"
            onClick={() => setItems((p) => p.filter((x) => x.id !== t.id))}
            className="opacity-60 hover:opacity-100"
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  )
}
