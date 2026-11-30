import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, api } from '../../api'
import { useToast } from '../../components/toast'
import { Button, Card, ErrorBox, Field, Input, PageHeader, Spinner, Textarea, useLoad } from '../../components/ui'

export default function CompanyProfile() {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api.employerProfile())
  const [form, setForm] = useState({ company_name: '', industry: '', size: '', website: '', location: '', description: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (data) setForm({ company_name: data.company_name, industry: data.industry ?? '', size: data.size ?? '', website: data.website ?? '', location: data.location ?? '', description: data.description ?? '' })
  }, [data])

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox error={error} onRetry={reload} />
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })

  async function save(e: FormEvent) {
    e.preventDefault()
    const found: Record<string, string> = {}
    if (!form.company_name.trim()) found.company_name = 'Company name is required'
    if (form.website && !/^https?:\/\//.test(form.website)) found.website = 'Website must start with http:// or https://'
    setErrors(found)
    if (Object.keys(found).length) return
    setSaving(true)
    try {
      await api.saveEmployerProfile(form)
      toast('Company profile saved.')
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fieldErrors).length) setErrors(err.fieldErrors)
      else toast(err instanceof ApiError ? err.message : 'Could not save the profile.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <PageHeader title="Company profile" subtitle="Your company name is shown on every listing you post." />
      <Card className="max-w-2xl">
        <form onSubmit={save} noValidate className="space-y-4">
          <Field label="Company name" error={errors.company_name}>
            <Input value={form.company_name} onChange={set('company_name')} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Industry" error={errors.industry}>
              <Input value={form.industry} onChange={set('industry')} />
            </Field>
            <Field label="Company size" error={errors.size}>
              <Input value={form.size} onChange={set('size')} placeholder="11-50" />
            </Field>
            <Field label="Website" error={errors.website}>
              <Input value={form.website} onChange={set('website')} placeholder="https://" />
            </Field>
            <Field label="Location" error={errors.location}>
              <Input value={form.location} onChange={set('location')} />
            </Field>
          </div>
          <Field label="Description" error={errors.description}>
            <Textarea rows={4} value={form.description} onChange={set('description')} />
          </Field>
          <Button type="submit" disabled={saving}>
            {saving ? 'Saving…' : 'Save changes'}
          </Button>
        </form>
      </Card>
    </>
  )
}
