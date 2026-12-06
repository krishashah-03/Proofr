import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type Profile as ProfileT, type ProfileInput } from '../api'
import { Button, Card, ChipInput, Field, PageHeader, Skeleton, Spinner, inputCls, toast } from '../components/ui'

const EMPTY: ProfileInput = { name: '', email: '', summary: '', schools: [], companies: [], skills: [], interests: [] }

const fromProfile = (p: ProfileT): ProfileInput => ({
  name: p.name ?? '',
  email: p.email ?? '',
  summary: p.summary ?? '',
  schools: p.schools ?? [],
  companies: p.companies ?? [],
  skills: p.skills ?? [],
  interests: p.interests ?? [],
})

export default function Profile() {
  const [form, setForm] = useState<ProfileInput>(EMPTY)
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [resumeName, setResumeName] = useState<string | null>(null)
  const [hasResume, setHasResume] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()

  useEffect(() => {
    api
      .getProfile()
      .then((p) => {
        setForm(fromProfile(p))
        setHasResume(Boolean(p.resume_path))
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const set = <K extends keyof ProfileInput>(k: K, v: ProfileInput[K]) => {
    setForm((f) => ({ ...f, [k]: v }))
    setDirty(true)
  }

  const upload = async (file: File | undefined) => {
    if (!file) return
    if (!/\.(pdf|docx)$/i.test(file.name)) {
      toast.error('Upload a PDF or DOCX file.')
      return
    }
    setUploading(true)
    try {
      const p = await api.uploadResume(file)
      setForm(fromProfile(p))
      setResumeName(file.name)
      setHasResume(true)
      setDirty(false)
      toast.success('CV parsed. Review the details below, then save.')
    } catch {
      /* toast shown by api layer */
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const save = async () => {
    setSaving(true)
    try {
      const p = await api.updateProfile(form)
      setForm(fromProfile(p))
      setDirty(false)
      toast.success('Profile saved.')
    } catch {
      /* toast shown by api layer */
    } finally {
      setSaving(false)
    }
  }

  const noData = !form.name && !form.schools.length && !form.skills.length && !form.companies.length

  return (
    <div>
      <PageHeader
        title="Profile"
        subtitle="Your background drives how people are ranked and how drafts are written."
        actions={
          <>
            <Button variant="soft" onClick={() => navigate('/people')}>
              See your people
            </Button>
            <Button variant="primary" onClick={save} disabled={saving || loading || !dirty}>
              {saving && <Spinner />} Save profile
            </Button>
          </>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <Card className="h-fit p-5">
          <h2 className="text-base font-semibold">Your CV</h2>
          <p className="mt-1 text-sm text-muted">Upload a PDF or DOCX (max 5 MB) and we will pull out the details.</p>
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(false)
              upload(e.dataTransfer.files[0])
            }}
            className={`mt-4 flex flex-col items-center gap-3 rounded-xl border-2 border-dashed px-4 py-8 text-center transition ${
              dragOver ? 'border-accent bg-accent-soft' : 'border-line'
            }`}
          >
            {uploading ? (
              <>
                <Spinner className="size-6 text-accent" />
                <p className="text-sm font-medium">Reading your CV...</p>
              </>
            ) : (
              <>
                <svg viewBox="0 0 24 24" className="size-8 text-accent" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 16V4M7 9l5-5 5 5M4 16v4h16v-4" />
                </svg>
                <p className="text-sm text-muted">Drag a file here, or</p>
                <Button variant="primary" onClick={() => fileRef.current?.click()}>
                  {hasResume ? 'Replace CV' : 'Upload your CV'}
                </Button>
                {(resumeName || hasResume) && (
                  <p className="text-xs text-muted">{resumeName ? `Uploaded: ${resumeName}` : 'A CV is already on file.'}</p>
                )}
              </>
            )}
            <input ref={fileRef} type="file" accept=".pdf,.docx" hidden onChange={(e) => upload(e.target.files?.[0])} />
          </div>
          {!loading && noData && (
            <p className="mt-4 rounded-xl bg-warn-soft p-3 text-sm text-warn">
              Your profile is empty. Upload your CV, or fill the fields by hand, so matches and drafts have something to work with.
            </p>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-base font-semibold">Details</h2>
          {loading ? (
            <div className="space-y-4">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <Field label="Name">
                  <input className={inputCls} value={form.name} onChange={(e) => set('name', e.target.value)} placeholder="Your full name" />
                </Field>
                <Field label="Email">
                  <input
                    className={inputCls}
                    type="email"
                    value={form.email}
                    onChange={(e) => set('email', e.target.value)}
                    placeholder="you@example.com"
                  />
                </Field>
              </div>
              <Field label="Summary">
                <textarea
                  className={`${inputCls} min-h-24 resize-y`}
                  value={form.summary}
                  onChange={(e) => set('summary', e.target.value)}
                  placeholder="A sentence or two about who you are and what you are looking for."
                />
              </Field>
              <ChipInput label="Schools" values={form.schools} onChange={(v) => set('schools', v)} placeholder="Type a school, press Enter" />
              <ChipInput label="Companies" values={form.companies} onChange={(v) => set('companies', v)} placeholder="Type a company, press Enter" />
              <ChipInput label="Skills" values={form.skills} onChange={(v) => set('skills', v)} placeholder="Type a skill, press Enter" />
              <ChipInput label="Interests" values={form.interests} onChange={(v) => set('interests', v)} placeholder="Type an interest, press Enter" />
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
