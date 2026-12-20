// Shapes of the JSON written to public/data/coverage/ by `python -m meridian.publish`.

export type Ticker = 'NVDA' | 'AAPL' | 'MBG.DE'
export type Direction = 'adverse' | 'favourable'

export interface Dist { mean: number | null; median: number | null; p5: number | null; p25: number | null; p75: number | null; p95: number | null; prob_positive: number; expected_shortfall_5: number | null }
export interface Summary { n: number; mean: number; median: number; min: number; max: number; share_negative: number; sd: number | null }
export interface Bayes { prior_mean: number; prior_sd: number; likelihood_sd: number; n: number; posterior_mean: number; posterior_sd: number }

export interface HorizonImpact {
  label: string
  tier: 'B' | 'C' | 'D'
  method: string
  baseline: { stock: Dist; benchmark: Dist; abnormal: Dist }
  own?: Summary | null
  pooled?: Summary | null
  bayes?: { base_case: Bayes; sensitivity: (Bayes & { prior_sd_multiplier: number })[]; assumptions: string }
  expected?: { abnormal_pct: number; benchmark_pct: number; total_pct: number; note: string }
}
export interface DirectionImpact {
  tier: 'B' | 'D'
  basis: 'own' | 'pooled' | 'none'
  events_own: number
  events_pooled: number
  kind: string | null
  events: string[]
  horizons: Record<string, HorizonImpact>
}
export type Impact = Record<Direction, DirectionImpact>

export interface Window {
  stock: number | null
  benchmarks: Record<string, number | null>
  excess: Record<string, number | null>
  abnormal: Record<string, number | null>
}
export interface Observation {
  event_id: string
  ticker: Ticker
  event_date: string
  event_day: string
  base_date: string
  timing: string
  shifted: boolean
  kind: string
  direction: string
  channels: string[]
  benchmarks: string[]
  market_models: Record<string, { beta: number; beta_se: number; r2: number; n: number; start: string; end: string }>
  windows: Record<string, Window | null>
  volatility: { pre_60d_annualised: number | null; post_60d_annualised: number | null }
  drawdown: { max_drawdown?: number; max_runup?: number; trough_date?: string | null; recovery_days?: number | null; recovered?: boolean }
  regime: { us_10y_pct: number | null; vix: number | null; spx_1y_pct?: number | null; as_of: string }
  path: ({ k: number; date: string; stock: number } & Record<string, number | string>)[]
  data_flags: string[]
}
export interface Source { title: string; publisher: string; url: string }
export interface CoverageEvent {
  id: string; date: string; title: string; kind: string; summary: string
  context: { surprise: string; anticipated: string; note: string }
  confounders: string[]; limits: string[]; sources: Source[]; observations: Observation[]
}

export interface Analogue {
  event_id: string; title: string; date: string; company: Ticker; for_company: Ticker; summary: string
  similarity: { score: number; strength: 'strong' | 'moderate' | 'weak'; parts: Record<string, number>; method: string }
  similarities: string[]; differences: string[]; may_fail: string[]
  observed: Record<string, Window | null>; direction: string; sources: Source[]
}
export interface Relevance { ticker: Ticker; score: number; mentioned: boolean; channels: string[]; reasons: string[] }
export interface ImportancePart { name: string; value: number; weight: number; note: string }
export interface CoverageStory {
  id: string; title: string; url: string; publisher: string; source_id: string; source_kind: string
  published_at: string; event_time: string | null; event_time_note: string
  regions: string[]; categories: string[]
  entities: { companies: Ticker[]; channels: { id: string; label: string; words: string[] }[] }
  relevance: Relevance[]
  importance: { score: number; parts: ImportancePart[]; not_assessed: string[] }
  verification: { status: string; publishers: number; also_reported_by: { publisher: string; url: string; title: string }[]; note: string }
  source_quality: string; provenance: string
  summary: string | null; ai_summary: string | null; why_it_matters: string | null
  analogues: Analogue[]; analogue_note: string | null
  impact_keys: Record<string, string>
  reaction_so_far: Record<string, { since: string; until: string; stock_pct: number; benchmark_pct: number; benchmark: string; excess_pct: number; note: string } | null>
  scenario_channels: string[]
}
export interface Scenario {
  name: string; kind: string; description: string; trigger: string; confirm: string[]; invalidate: string[]; timeframe: string; implication: string
}
export interface ScenarioTemplate {
  chain: { first_order: string[]; second_order: string[]; third_order: string[] }
  scenarios: Scenario[]
  watch: { type: string; item: string; source: string | null }[]
}
export interface StoriesFile {
  generated_at: string
  regime_now: { us_10y_pct: number | null; vix: number | null; spx_1y_pct?: number | null; as_of: string }
  stories: CoverageStory[]
  impacts: Record<string, Impact>
  channels: Record<string, { label: string; kind: string }>
  scenarios: Record<string, ScenarioTemplate>
  disclaimer: string
}
export interface EventsFile { events: CoverageEvent[]; windows: { trading: number[]; calendar: number[] }; conventions: string }

export interface Evidence { fact: string; url: string; as_of: string; status: 'verified_primary' | 'verified_secondary' | 'to_verify' }
export interface Exposure {
  channel: string; channel_label: string; mechanism: string; direction_hint: string; confidence: string
  evidence: Evidence[]; evidence_against: string[]; missing: string[]
}
export interface Baseline {
  ticker: Ticker; tier: 'C'; beta: number; sample_days: number; sample_start: string; sample_end: string
  sample_abnormal_drift_annual_pct: number | null; benchmark: string; simulations: number; method: string
  horizons: Record<string, { label: string; trading_days: number; stock: Dist; benchmark: Dist; abnormal: Dist; abnormal_no_drift: Dist }>
}
export interface FactorReport {
  ticker: Ticker; available: boolean; error?: string; rationale?: string; n?: number; r2?: number; residual_sd_pct?: number
  sample_start?: string; sample_end?: string; r2_first_half?: number; r2_second_half?: number; limitations?: string[]
  coefficients?: { factor: string; label: string; unit: string; beta: number; ci90: [number, number]; t: number | null; first_half: number; second_half: number; stable_sign: boolean; significant: boolean }[]
}
export interface Company {
  ticker: Ticker; name: string; exchange: string; currency: string; summary: string
  benchmarks: { primary: string; sector: string; other: string[] }
  exposures: Exposure[]; unknown: string[]; events: string[]
  baseline: Baseline; factors: FactorReport
  forecast_history: { entries: number; note: string }
}
export interface CompaniesFile { companies: Record<string, Company>; generated_at: string }

export interface BaselineBacktest {
  ticker: Ticker; since: string; origin_step_days: number; reading: string
  horizons: Record<string, { label: string; origins: number; effective_independent: number; coverage_90: number; coverage_50: number; pinball_model: number; pinball_zero_return: number; mae_median_pct: number; mae_zero_pct: number; mae_hist_mean_pct: number }>
}
export interface ValidationFile {
  baseline_backtests: Record<string, BaselineBacktest>
  reference_class_backtest: {
    verdict: string; reading: string; total_predictions: number
    horizons: Record<string, { label: string; n_predictions: number; mae_model_pct: number | null; mae_zero_pct: number | null; directional_accuracy: number | null; beats_zero_baseline: boolean | null }>
  }
  observations: Record<string, number>; distinct_events: number
  data: { last_price_dates: Record<string, string>; flags: { event_id: string; ticker: string; flags: string[] }[]; notes: string[] }
  tiers: Record<string, string>; generated_at: string
}
