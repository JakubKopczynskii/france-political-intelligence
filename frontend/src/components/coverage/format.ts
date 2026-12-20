export const TICKER_SLUG: Record<string, string> = { NVDA: 'nvda', AAPL: 'aapl', 'MBG.DE': 'mbg' }
export const COMPANY_NAME: Record<string, string> = { NVDA: 'NVIDIA', AAPL: 'Apple', 'MBG.DE': 'Mercedes-Benz' }
export const TICKERS = ['NVDA', 'AAPL', 'MBG.DE'] as const

/** +4.3% / −2.1% with a real minus sign. */
export function fp(v?: number | null, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const n = Math.abs(v).toFixed(digits)
  const zero = Number(n) === 0
  return `${zero ? '' : v > 0 ? '+' : '−'}${n}%`
}

export function tone(v?: number | null): string {
  if (v === null || v === undefined || Math.abs(v) < 0.05) return 'text-sys-text'
  return v > 0 ? 'text-[#5fd66f]' : 'text-[#f08788]'
}

export const HORIZON_ORDER = ['d1', 'd2', 'd3', 'd5', 'c7', 'c14', 'c30', 'c60', 'c90', 'c180', 'c270', 'c365']
export const WINDOW_LABEL: Record<string, string> = {
  d0: 'Event day', t1: '+1 day', t2: '+2 days', t3: '+3 days', t5: '+5 days',
  c7: '7 d', c14: '14 d', c30: '30 d', c60: '60 d', c90: '90 d', c180: '180 d', c365: '365 d',
}
export const WINDOW_KEYS = ['d0', 't1', 't2', 't3', 't5', 'c7', 'c14', 'c30', 'c60', 'c90', 'c180', 'c365']
export const BENCH_LABEL: Record<string, string> = {
  spx: 'S&P 500', ndx: 'NASDAQ-100', sox: 'Semiconductor index', dax: 'DAX', stoxx600: 'STOXX Europe 600', exv5: 'European autos ETF',
}
export const CHART_HORIZONS: { label: string; k: number }[] = [
  { label: '1 day', k: 1 }, { label: '5 days', k: 5 }, { label: '30 days', k: 21 },
  { label: '90 days', k: 62 }, { label: '180 days', k: 124 }, { label: '365 days', k: 252 },
]
