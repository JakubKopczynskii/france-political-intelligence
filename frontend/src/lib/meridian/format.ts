const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** 13 Dec 2026 — always UTC so the static build and the browser agree. */
export function fmtDate(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

export function fmtDateTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const hh = String(d.getUTCHours()).padStart(2, '0')
  const mm = String(d.getUTCMinutes()).padStart(2, '0')
  return `${fmtDate(iso)}, ${hh}:${mm} UTC`
}

/** Probabilities are shown as whole percentages: more precision would be false precision. */
export function fmtProb(p?: number | null): string {
  if (p === null || p === undefined) return '—'
  return `${Math.round(p * 100)}%`
}

export function fmtChange(v?: number | null, unit = '%', digits?: number): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const d = digits ?? (unit === 'bp' ? 0 : unit === 'pp' ? 1 : 1)
  const n = Math.abs(v).toFixed(d)
  const zero = Number(n) === 0
  const sign = zero ? '' : v > 0 ? '+' : '−'
  return `${sign}${n}${unit === '%' ? '%' : ` ${unit}`}`
}

export function fmtValue(v?: number | null, unit = ''): string {
  if (v === null || v === undefined) return '—'
  const digits = Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 100 ? 1 : 2
  const s = v.toLocaleString('en-GB', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  if (unit === '%') return `${s}%`
  if (unit.startsWith('$') || unit.startsWith('USD')) return `$${s}`
  return unit ? `${s} ${unit}` : s
}

export function formatYear(y: number): string {
  if (y < 0) return `${-y} BCE`
  if (y < 1000) return `${y} CE`
  return String(y)
}

export function ageHours(iso: string, now = Date.now()): number {
  return (now - new Date(iso).getTime()) / 3_600_000
}

export function relTime(iso: string, now = Date.now()): string {
  const h = ageHours(iso, now)
  if (h < 1) return 'less than an hour ago'
  if (h < 24) return `${Math.round(h)} h ago`
  const d = Math.round(h / 24)
  return d === 1 ? '1 day ago' : `${d} days ago`
}

export const SCENARIO_ORDER = ['bull', 'base', 'bear'] as const
export const SCENARIO_LABEL: Record<string, string> = { bull: 'Upside', base: 'Central', bear: 'Downside' }

export const LEVEL_TEXT: Record<string, string> = {
  strong: 'Strong mechanism overlap',
  partial: 'Partial overlap',
  weak: 'Weak overlap',
}

export const TIER_TEXT: Record<string, string> = {
  A: 'Model',
  B: 'Reference class',
  C: 'Market comparator',
  D: 'Qualitative',
}
