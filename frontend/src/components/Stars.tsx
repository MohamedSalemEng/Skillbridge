/** Star rating display and input for workplace reviews (FR-30). */

export function Stars({ value, size = 'sm' }: { value: number; size?: 'sm' | 'lg' }) {
  const full = Math.round(value)
  return (
    <span role="img" aria-label={`${value} out of 5 stars`} className={`inline-flex ${size === 'lg' ? 'text-2xl' : 'text-base'} leading-none`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} aria-hidden className={n <= full ? 'text-amber-500' : 'text-slate-300'}>★</span>
      ))}
    </span>
  )
}

const WORDS = ['', 'Poor', 'Fair', 'Good', 'Very good', 'Excellent']

export function StarInput({ value, onChange, error, label = 'Overall rating', compact = false }: {
  value: number; onChange: (n: number) => void; error?: string; label?: string; compact?: boolean
}) {
  return (
    <fieldset>
      <legend className="text-sm font-medium">{label}</legend>
      <div role="radiogroup" aria-label={label} className="mt-1 flex items-center gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={value === n}
            aria-label={`${n} star${n > 1 ? 's' : ''}, ${WORDS[n]}`}
            onClick={() => onChange(n)}
            className={`${compact ? 'text-2xl' : 'text-3xl'} leading-none transition-transform hover:scale-110 focus-visible:outline-2 focus-visible:outline-brand-600 ${n <= value ? 'text-amber-500' : 'text-slate-300'}`}
          >
            ★
          </button>
        ))}
        <span className="ml-2 text-sm text-muted">{value ? WORDS[value] : 'Choose 1 to 5 stars'}</span>
      </div>
      {error && <p className="mt-1 text-sm text-red-700">{error}</p>}
    </fieldset>
  )
}
