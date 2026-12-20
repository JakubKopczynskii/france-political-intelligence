import type {
  Article,
  Cac40Matrix,
  Company,
  ElectionExposure,
  ElectionHistory,
  Episode,
  CalendarEvent,
  MarketRisk,
  Presidential,
  ECBScenario,
  Event,
  HealthResponse,
  MethodologyInfo,
  Portfolio,
  Scenario,
  SentimentSignals,
  ShockInputs,
  StressTestResult,
} from './types'

const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// Public read-only site (GitHub Pages): GET requests are served from JSON snapshots written by
// `python -m meridian.publish`; anything that writes data is only available when running locally.
export const STATIC_MODE = process.env.NEXT_PUBLIC_DATA_MODE === 'static'
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH || ''
export const READ_ONLY_MESSAGE =
  'Not available in the public read-only version. Run the project locally to use this feature.'

function staticPath(path: string): string {
  const clean = path.split('?')[0].replace(/^\/api\//, '').replace(/\/$/, '')
  return `${BASE_PATH}/data/api/${clean}.json`
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  if (STATIC_MODE) {
    if (init?.method && init.method !== 'GET') throw new Error(READ_ONLY_MESSAGE)
    const res = await fetch(staticPath(path))
    if (!res.ok) throw new Error(`Snapshot not found for ${path.split('?')[0]}`)
    return res.json() as Promise<T>
  }
  const res = await fetch(`${BASE}${path}`, init)
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    throw new Error(`API ${res.status}: ${text}`)
  }
  return res.json() as Promise<T>
}

function matches(value: unknown, needle?: string): boolean {
  if (!needle) return true
  return JSON.stringify(value ?? '').toLowerCase().includes(needle.toLowerCase())
}

function qs(params: Record<string, string | number | boolean | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  }
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  health: () => req<HealthResponse>('/api/health'),

  getNews: (params?: { topic?: string; search?: string; limit?: number; offset?: number }) =>
    req<{ articles: Article[] }>(`/api/news${qs(params ?? {})}`).then(r =>
      STATIC_MODE
        ? r.articles
            .filter(a => matches(a.topic_tags, params?.topic) && matches([a.title, a.source_name], params?.search))
            .slice(params?.offset ?? 0, (params?.offset ?? 0) + (params?.limit ?? 200))
        : r.articles),

  getArticle: (id: number) =>
    STATIC_MODE
      ? req<{ articles: Article[] }>('/api/news').then(r => r.articles.find(a => a.id === id) ?? null)
      : req<Article>(`/api/news/${id}`),

  getEvents: (params?: { limit?: number }) =>
    req<{ events: Event[] }>(`/api/events${qs(params ?? {})}`).then(r => r.events),

  refreshFeeds: () =>
    req<{ message: string; articles_added: number }>('/api/feeds/refresh', { method: 'POST' }),

  getScenarios: () =>
    req<{ scenarios: Scenario[] }>('/api/scenarios').then(r => r.scenarios),

  getScenario: (id: number) => req<Scenario>(`/api/scenarios/${id}`),

  updateScenarioProbability: (id: number, probability: number) =>
    req<Scenario>(`/api/scenarios/${id}/probability`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ probability }),
    }),

  getCompanies: (params?: { sector?: string; search?: string }) =>
    req<{ companies: Company[] }>(`/api/companies${qs(params ?? {})}`).then(r =>
      STATIC_MODE
        ? r.companies.filter(c => (!params?.sector || c.sector === params.sector) &&
            matches([c.name, c.ticker], params?.search))
        : r.companies),

  getCompany: (ticker: string) => req<Company>(`/api/companies/${ticker}`),

  getDemoPortfolio: () => req<Portfolio>('/api/portfolio/demo'),

  getPortfolio: (id: number) => req<Portfolio>(`/api/portfolio/${id}`),

  importPortfolio: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return req<Portfolio>('/api/portfolio/import', { method: 'POST', body: form })
  },

  deletePortfolioData: (id: number) =>
    req<{ message: string }>(`/api/portfolio/${id}`, { method: 'DELETE' }),

  runStressTest: (body: { portfolio_id: number; shocks: ShockInputs; methodology?: string }) =>
    req<StressTestResult>('/api/stress-tests/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),

  getECBScenarios: () =>
    req<{ scenarios: ECBScenario[] }>('/api/ecb').then(r => r.scenarios),

  getMethodology: () => req<MethodologyInfo>('/api/methodology'),

  getCac40Matrix: () => req<Cac40Matrix>('/api/analysis/cac40-matrix'),

  getSentimentSignals: () => req<SentimentSignals>('/api/analysis/sentiment'),

  getEpisodes: () =>
    req<{ available: boolean; computed_at?: string; companies?: Record<string, { name: string; sector: string; weight: number }>; episodes: Episode[]; message?: string }>('/api/analysis/episodes'),

  getPresidential: () => req<Presidential>('/api/election/presidential'),

  refreshPresidential: () => req<Presidential>('/api/election/presidential/refresh', { method: 'POST' }),

  getCalendar: () => req<{ events: CalendarEvent[]; source: string; note: string }>('/api/election/calendar'),

  getMarketRisk: () => req<MarketRisk>('/api/election/market-risk'),

  getElectionHistory: () => req<ElectionHistory>('/api/election/history'),

  getElectionExposure: (portfolioId: number) =>
    req<ElectionExposure>(`/api/portfolio/${portfolioId}/election-exposure`),
}
