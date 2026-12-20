export type Level = 'strong' | 'partial' | 'weak'
export type Evidence = 'high' | 'medium' | 'low'
export type Tier = 'A' | 'B' | 'C' | 'D'

export interface Manifest {
  generated_at: string
  finished_at?: string
  engine_commit?: string | null
  steps: Record<string, { ok: boolean; error?: string }>
  counts: Record<string, number>
  disclaimer: string
  stale_after_hours: number
  forecast_update?: { created: string[]; updated: string[]; unchanged: string[]; errors: string[]; resolved: string[] }
}

export interface Story {
  story?: StoryInsight
  id: string
  title: string
  url: string
  publisher: string
  source_id: string
  source_kind: 'official' | 'publisher'
  published_at: string
  summary: string | null
  regions: string[]
  categories: string[]
  information_type: string
  also_reported_by: { publisher: string; url: string; title: string }[]
  themes: string[]
  significance: number
  significance_parts: Record<string, number>
}

export interface Intelligence {
  generated_at: string
  stories: Story[]
  feeds: { id: string; publisher: string; ok: boolean; items?: number; error?: string }[]
  method: Record<string, string>
  categories: Record<string, string>
  regions: Record<string, string>
}

export interface HistDate { year: number; month?: number; day?: number; precision?: string }

export interface CaseCard {
  image?: CaseImage | null
  reading?: Reading[]

  slug: string
  title: string
  period: { start: HistDate; end: HistDate; display: string }
  era: string
  regions: string[]
  summary: string
  evidence: Evidence
  review: { status: string; date?: string; note?: string }
  mechanisms: { id: string; role: string }[]
  start_year: number
  end_year: number
}

export interface MechanismDetail { id: string; family: string; label: string; description: string; role?: string }

export interface Match {
  case: string
  theme: string
  level: Level
  score: number
  shared_mechanisms: { id: string; label: string; theme_role: string; case_role: string; points: number }[]
  same_attributes: { attribute: string; label: string; theme: string; case: string }[]
  different_attributes: { attribute: string; label: string; theme: string; case: string }[]
  critical_differences: { attribute: string; label: string; reason: string; theme: string; case: string }[]
  evidence?: Evidence
  case_card?: CaseCard
}

export interface CaseDetail extends CaseCard {
  image?: CaseImage | null
  reading?: Reading[]

  affected_economies?: string[]
  attributes: Record<string, string>
  evidence_overall: Evidence
  sections: Record<string, { text: string; evidence: Evidence; citations: string[] }>
  key_facts?: { label: string; value: string; citation?: string }[]
  section_labels: Record<string, string>
  references: { id: string; kind: string; citation: string; url?: string }[]
  mechanism_details: MechanismDetail[]
  attribute_labels: Record<string, string>
  related_themes: Match[]
}

export interface SeriesEntry {
  id: string
  label: string
  unit: string
  change_unit: string
  frequency: string
  region: string
  asset_class: string
  source_id: string
  redistribution: string
  available: boolean
  error?: string
  last_date?: string
  age_days?: number
  stale?: boolean
  change_1d?: number | null
  change_1m?: number | null
  change_1y?: number | null
  change_ytd?: number | null
  percentile_1y?: number | null
  value?: number
  history?: [string, number][]
  history_indexed?: [string, number][]
  why?: string
}

export interface SpreadEntry {
  id: string
  label: string
  a: string
  b: string
  why?: string
  available: boolean
  error?: string
  unit?: string
  last_date?: string
  value_bp?: number
  percentile_1y?: number
  percentile_5y?: number
  history?: [string, number][]
}

export interface ChainStep { text: string; type: 'observed' | 'historical' | 'assumption'; ref?: string }

export interface Scenario {
  name: string
  likelihood: string
  chain: ChainStep[]
  shocks: Record<string, number>
  macro: string
  sectors_benefit: string[]
  sectors_exposed: string[]
  signposts: string[]
  horizon: string
}

export interface Summary { n: number; median: number; min: number; max: number; share_negative: number }

export interface EventStudy {
  label: string
  note?: string
  episodes: { date: string; label: string }[]
  assets: {
    asset: string
    label: string
    unit: string
    error: string | null
    episodes: ({ date: string; label: string; base_date?: string; missing?: boolean } & Record<string, unknown>)[]
    summary: Record<string, Summary | null>
  }[]
  method: string
}

export interface Impact { point: number; low: number; high: number; typical_noise: number }

export interface FactorModel {
  available: boolean
  error?: string
  factors: { id: string; label: string; unit: string }[]
  window_days: number
  years: number
  assets: {
    asset: string
    label: string
    unit: string
    available: boolean
    error?: string
    n?: number
    r2?: number
    coefficients?: { factor: string; label: string; unit: string; beta: number; se: number; t: number }[]
    impacts?: Record<'bull' | 'base' | 'bear', Impact>
  }[]
  method: string
}

export interface Comparison {
  asset: string
  label: string
  unit: string
  historical_median: number | null
  historical_n: number
  factor_estimate: number | null
  factor_range: [number, number] | null
  verdict: 'agree' | 'disagree' | 'inconclusive'
  note?: string
}

export interface QualitativeOutlook { question: string; horizon: string; assessment: string; reason: string }

export interface ThemeDetail {
  slug: string
  title: string
  short_title: string
  regions: string[]
  status: string
  review: { status: string; date?: string; note?: string }
  at_a_glance: string
  why_it_matters: string
  investor_view: string
  research_view: string
  mechanisms: { id: string; role: string }[]
  attributes: Record<string, string>
  scenarios: Record<'bull' | 'base' | 'bear', Scenario>
  qualitative_outlook: QualitativeOutlook[]
  links?: { label: string; href: string }[]
  mechanism_details: MechanismDetail[]
  indicators_live: SeriesEntry[]
  spreads_live: SpreadEntry[]
  event_study_result: EventStudy | null
  factor_model_result: FactorModel | null
  model_comparison: Comparison[]
  historical_matches: Match[]
  stories?: Story[]
  forecasts?: Forecast[]
}

export interface ThemeCard {
  slug: string
  title: string
  short_title: string
  regions: string[]
  at_a_glance: string
  top_match: Match | null
  n_stories: number
  n_forecasts: number
  indicators: SeriesEntry[]
  spreads: SpreadEntry[]
  scenarios: Record<'bull' | 'base' | 'bear', { name: string; likelihood: string }>
}

export interface Forecast {
  forecast_id: string
  question: string
  question_key?: string
  resolution_criteria: string
  resolution_deadline: string
  resolution_source: string
  forecast_close?: string
  horizon: string
  tier: Tier
  type: string
  probability: number
  previous_probability: number | null
  baseline?: { name: string; probability: number }
  method: string
  method_confidence?: string
  experimental?: boolean
  backtest?: Record<string, unknown>
  inputs?: Record<string, unknown>
  assumptions?: string[]
  drivers?: string[]
  evidence_for?: string[]
  evidence_against?: string[]
  would_change?: string[]
  analogues?: string[]
  category: string
  region?: string
  theme?: string
  model?: { id: string; version: string; commit?: string | null }
  snapshot: number
  created_at: string
  hash: string
  prev_hash: string | null
  history?: { snapshot: number; created_at: string; probability: number; hash?: string }[]
  first_probability?: number
  first_created_at?: string
  resolution?: { outcome: 0 | 1 | 'annulled'; resolved_value?: unknown; note?: string; recorded_at?: string; source_url?: string } | null
  status?: 'open' | 'closed' | 'resolved' | 'annulled'
}

export interface ForecastIndex {
  forecasts: Forecast[]
  qualitative: (QualitativeOutlook & { theme: string; theme_title: string; tier: 'D' })[]
  tiers: Record<Tier, string>
  update_rule: string
}

export interface ScoreAgg { n: number; brier?: number; log_loss?: number; baseline_brier?: number | null; skill_vs_baseline?: number | null }

export interface Tracker {
  score: {
    overall: ScoreAgg
    by_tier: Record<string, ScoreAgg>
    by_horizon: Record<string, ScoreAgg>
    by_category: Record<string, ScoreAgg>
    calibration: { bin: string; n: number; mean_forecast: number | null; observed_frequency: number | null }[]
    min_sample_for_conclusions: number
    scored: { forecast_id: string; p: number; y: number; brier: number }[]
  }
  n_forecasts: number
  n_open: number
  n_resolved: number
  integrity_errors: string[]
  registry_url: string
  snapshots: Forecast[]
  resolutions: { forecast_id: string; outcome: 0 | 1 | 'annulled'; recorded_at: string; resolver?: string; note?: string; hash: string }[]
}

export interface Markets {
  groups: Record<string, string>
  series: SeriesEntry[]
  impact: {
    theme: string
    title: string
    event_label: string
    scenario_names: Record<'bull' | 'base' | 'bear', string>
    shocks: Record<'bull' | 'base' | 'bear', Record<string, number>>
    rows: { asset: string; label: string; unit: string; scenarios: Record<'bull' | 'base' | 'bear', Impact | null>; historical_20d: Summary | null; r2: number | null }[]
    comparison: Comparison[]
  }[]
  notes: Record<string, string>
}

export interface Sources {
  register: { id: string; provider: string; data_type: string; url: string; access: string; licence: string; terms_status: string; refresh: string; attribution: string; limitations: string; redistribution: string }[]
  feeds: Intelligence['feeds']
  fetch_log: { host: string; requests: number; failures: number; stale_fallbacks: number; last_success: string | null; last_error: string | null }[]
  bibliography: { id: string; kind: string; citation: string; url?: string }[]
  series: { id: string; label: string; provider: string; source_id: string; frequency: string; redistribution: string }[]
}

export interface HistoryIndex {
  cases: CaseCard[]
  mechanisms: MechanismDetail[]
  families: Record<string, string>
  matching_method: string
}

export interface CaseImage { url: string; page: string; license: string; credit: string; caption: string }
export interface Reading { title: string; url: string }
export interface StoryInsight {
  economic: boolean
  summary: string
  why_it_matters: string
  themes: { slug: string; title: string }[]
  other_themes: string[]
  named: { ticker: string; name: string; sector: string }[]
  exposure: { sector: string; direction: 'positive' | 'negative' | 'unclear'; reason: string; basis: 'ai' | 'keyword'; companies: { ticker: string; name: string }[] }[]
  history: { slug: string; title: string; period: string; summary: string; differs: string; shared: string[]; via_theme?: string; image?: CaseImage | null; reading: Reading[] }[]
}
