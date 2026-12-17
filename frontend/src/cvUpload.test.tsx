import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'
import { CvUpload, MAX_CV_BYTES } from './components/CvUpload'
import { ToastProvider } from './components/toast'

afterEach(() => vi.restoreAllMocks())

function show(onChange = vi.fn(), cv = null as null | { filename: string; size: number; uploaded_at: string }) {
  render(<ToastProvider><CvUpload cv={cv} onChange={onChange} /></ToastProvider>)
  return { onChange, input: screen.getByLabelText('Choose a PDF CV') as HTMLInputElement }
}
const pick = (input: HTMLInputElement, file: File) => fireEvent.change(input, { target: { files: [file] } })

describe('CV upload', () => {
  it('refuses a file that is not a PDF or is over 5 MB, before sending it', () => {
    const upload = vi.spyOn(api, 'uploadCv')
    const { input } = show()
    pick(input, new File(['hello'], 'cv.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a PDF file.')
    const big = new File(['x'], 'cv.pdf', { type: 'application/pdf' })
    Object.defineProperty(big, 'size', { value: MAX_CV_BYTES + 1 })
    pick(input, big)
    expect(screen.getByRole('alert')).toHaveTextContent('The limit is 5 MB')
    expect(upload).not.toHaveBeenCalled()
  })

  it('uploads a PDF and shows it with Open, Replace and Remove', async () => {
    const saved = { filename: 'my cv.pdf', size: 2048, uploaded_at: '2026-12-03T10:00:00Z' }
    vi.spyOn(api, 'uploadCv').mockResolvedValue(saved)
    const { input, onChange } = show()
    expect(screen.getByRole('button', { name: /Upload a PDF/ })).toBeInTheDocument()
    pick(input, new File(['%PDF-1.4'], 'my cv.pdf', { type: 'application/pdf' }))
    await waitFor(() => expect(onChange).toHaveBeenCalledWith(saved))
  })

  it('shows the uploaded file', () => {
    show(vi.fn(), { filename: 'my cv.pdf', size: 2048, uploaded_at: '2026-12-03T10:00:00Z' })
    expect(screen.getByText('my cv.pdf')).toBeInTheDocument()
    expect(screen.getByText(/2 KB/)).toBeInTheDocument()
    for (const name of ['Open', 'Replace', 'Remove']) expect(screen.getByRole('button', { name })).toBeInTheDocument()
  })
})
