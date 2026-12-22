import { useEffect, useRef, useState } from 'react'
import { ApiError, api, type UploadedCv } from '../api'
import { useToast } from './toast'
import { Button, Card, formatDate, useLoad } from './ui'

export const MAX_CV_BYTES = 5 * 1024 * 1024

export function fileSize(bytes: number) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** Opens a PDF fetched with the user's token in a new tab. The tab is opened first, so pop-up blockers allow it. */
export async function openPdf(load: () => Promise<Blob>, onError: (message: string) => void) {
  const tab = window.open('', '_blank')
  try {
    const blob = await load()
    const url = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
    if (tab) tab.location.href = url
    else window.location.assign(url)
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } catch (err) {
    tab?.close()
    onError(err instanceof ApiError ? err.message : 'Could not open the CV.')
  }
}

/** FR-10, UC-08: upload an existing CV (PDF, at most 5 MB). It replaces the earlier one. */
export function CvUpload({ cv, onChange }: { cv: UploadedCv | null; onChange: (cv: UploadedCv | null) => void }) {
  const toast = useToast()
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [dragging, setDragging] = useState(false)

  async function send(file: File | undefined) {
    if (!file) return
    setError(undefined)
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) return setError('Choose a PDF file.')
    if (file.size > MAX_CV_BYTES) return setError(`The file is ${fileSize(file.size)}. The limit is 5 MB.`)
    if (file.size === 0) return setError('The file is empty.')
    setBusy(true)
    try {
      const saved = await api.uploadCv(file)
      onChange(saved)
      toast(cv ? 'CV replaced' : 'CV uploaded')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Upload failed. Try again.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  async function remove() {
    if (!window.confirm('Remove your uploaded CV? Employers will no longer be able to open it.')) return
    try {
      await api.removeCv()
      onChange(null)
      toast('CV removed')
    } catch (err) {
      toast(err instanceof ApiError ? err.message : 'Could not remove the CV.', 'error')
    }
  }

  return (
    <Card>
      <h2 className="font-semibold">Your own CV</h2>
      <p className="mt-1 text-sm text-muted">Already have a CV? Upload it as a PDF. Employers you apply to can open it from their applicant list; it is never shown on your public portfolio.</p>
      <input ref={input} type="file" accept="application/pdf,.pdf" className="sr-only" aria-label="Choose a PDF CV" onChange={(e) => send(e.target.files?.[0])} />

      {cv ? (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border border-line bg-canvas/60 px-3 py-2.5">
          <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-md bg-red-50 text-[11px] font-bold text-red-700 ring-1 ring-red-200">PDF</span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium" title={cv.filename}>{cv.filename}</p>
            <p className="text-xs text-muted">{fileSize(cv.size)} · uploaded {formatDate(cv.uploaded_at)}</p>
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" className="!px-3 !py-1.5 text-sm" onClick={() => openPdf(api.myCvFile, (m) => toast(m, 'error'))}>Open</Button>
            <Button variant="secondary" className="!px-3 !py-1.5 text-sm" disabled={busy} onClick={() => input.current?.click()}>{busy ? 'Uploading…' : 'Replace'}</Button>
            <Button variant="ghost" className="!px-3 !py-1.5 text-sm text-red-700 hover:bg-red-50" onClick={remove}>Remove</Button>
          </div>
        </div>
      ) : (
        <button
          type="button"
          disabled={busy}
          onClick={() => input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); send(e.dataTransfer.files?.[0]) }}
          className={`mt-4 flex w-full flex-col items-center gap-1 rounded-lg border-2 border-dashed px-4 py-6 text-center ${dragging ? 'border-brand-500 bg-brand-50' : 'border-line hover:border-brand-400 hover:bg-canvas'}`}
        >
          <span className="text-sm font-semibold text-brand-700">{busy ? 'Uploading…' : 'Upload a PDF'}</span>
          <span className="text-xs text-muted">or drop it here · up to 5 MB</span>
        </button>
      )}
      {error && <p role="alert" className="mt-2 text-sm font-medium text-red-700">{error}</p>}
    </Card>
  )
}

/** The same card where the profile is not already loaded (CV & portfolio page). */
export function OwnCvCard({ cv, onChange }: { cv?: UploadedCv | null; onChange?: (cv: UploadedCv | null) => void } = {}) {
  const { data, setData } = useLoad(() => (cv === undefined ? api.studentProfile() : Promise.resolve(null)))
  if (cv !== undefined) return <CvUpload cv={cv} onChange={(c) => onChange?.(c)} />
  if (!data) return null
  return <CvUpload cv={data.cv} onChange={(c) => { setData({ ...data, cv: c }); onChange?.(c) }} />
}

/** The student's own PDF shown inside the page (fetched with their token). */
export function PdfFrame({ load, title, version }: { load: () => Promise<Blob>; title: string; version?: string }) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    let made: string | null = null
    load().then(
      (blob) => { made = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' })); setUrl(made) },
      (err) => setError(err instanceof ApiError ? err.message : 'Could not load the PDF.'),
    )
    return () => { if (made) URL.revokeObjectURL(made) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version])
  if (error) return <p className="rounded-lg bg-red-50 p-4 text-sm text-red-800">{error}</p>
  if (!url) return <p className="py-16 text-center text-sm text-muted">Loading your PDF…</p>
  return <iframe src={url} title={title} className="h-[80vh] w-full rounded-xl border border-line bg-white" />
}
