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
  effective_independent?: { own: number; pooled: number }
  raw_observations?: { own: number; pooled: number }
  poolable_channels?: string[]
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
  similarity: {
    score: number; strength: 'strong' | 'moderate' | 'weak'; parts: Record<string, number | null>; method: string
    overall?: number; weights_used?: Record<string, number>; dimensions_not_available?: string[]
    supporting?: string[]; contradicting?: string[]
    sensitivity?: { ranks: Record<string, number>; stable_under_alternative_weights: boolean; alternative_scores: Record<string, number> }
  }
  similarities: string[]; differences: string[]; may_fail: string[]
  observed: Record<string, Window | null>; direction: string; sources: Source[]
}
export interface CoverImage { url: string; page: string; license: string; credit: string; caption: string; kind: 'illustration' }
export interface SituationItem {
  id: string; title: string; url: string; publisher: string; published_at: string; available_at?: string; importance: number; relevance: number
  sentiment: string; financial_direction: string; category: string | null; novelty?: string; evidence_kind: string; classification_confidence: string; tags: string[]
}
export interface Situation {
  ticker: Ticker; as_of: string; top_developments: SituationItem[]
  counts: { stories: number; financial_direction: Record<string, number>; linguistic_sentiment: Record<string, number>; new: number; repeats: number }
  risks: SituationItem[]; opportunities: SituationItem[]; announcements: SituationItem[]; regulatory_political: SituationItem[]; competitors: SituationItem[]; supply_chain: SituationItem[]
  news_volume: { last_7d: number; previous_7d: number; history_days_available: number; reading: string; note: string }
  market: { as_of: string; benchmark: string; volume: { status: string; note: string }; volatility: { reading: string; realised_20d_annualised_pct: number | null; realised_1y_annualised_pct: number | null }
    [k: string]: unknown }
  scheduled_catalysts: { status: string; note: string }
  macro_geopolitical: { id: string; label: string; interpretation: string | null }[]
}
export interface TrackRow { prediction_id: string; company: Ticker; target: string; target_label: string; horizon: string; created_at: string; forecast_expiry: string
  original_probability: number | null; latest_probability: number | null; distribution: Record<string, number> | null; updates: number; status: string
  model_version: string; trigger_id: string; trigger_title: string; confidence: string; needs_review: boolean }
export interface CalBin { bin: string; n: number; mean_predicted: number; observed_frequency: number }
export interface NextNewsFile {
  briefs: Record<Ticker, CompanyBriefData>
  generated_at: string; model_version: string; caveat: string; situations: Record<Ticker, Situation>
  taxonomy: { version: string; categories: Record<string, { id: string; label: string }> }
  sequences: { group: string; tickers: string[]; steps: { event_id: string; date: string; title: string; category: string; gap_days: number | null; evidence_quality: string }[]; data_quality: { status: string; note: string } }[]
  track_record: { counts: Record<string, number>; predictions: TrackRow[]; scored_binary: number; scored_scenario: number; independent_triggers_scored: number; label: string; reading: string
    binary?: { n: number; brier_original: number; brier_latest: number; log_loss_original: number; brier_unconditional_baseline: number | null; observed_frequency: number; calibration: CalBin[]; calibration_error: number | null }
    scenario?: { n: number; brier: number; log_loss: number }
    by_company: Record<string, { n: number; brier: number; label: string }>; by_horizon: Record<string, { n: number; brier: number; label: string }>
    by_model_version: Record<string, { n: number; brier: number; label: string }>; by_category: Record<string, { n: number; brier: number; label: string }> }
  backtest: { status: string; label: string; n_forecasts: number; independent_trigger_clusters?: number; trigger_period?: string[]; windows_days?: number[]
    method?: string; reading?: string; model?: { brier: number; log_loss: number }; baselines?: { unconditional_any_trigger: { brier: number; log_loss: number }; constant_sample_rate: { p: number; brier: number; note: string } }
    model_minus_unconditional_brier?: { mean: number; ci90: number[]; clusters: number } | null; calibration?: CalBin[]; calibration_error?: number | null
    observed_frequency?: number; mean_predicted?: number; by_window?: Record<string, { n_forecasts: number; clusters: number; brier_model: number; brier_unconditional: number; label: string }>
    by_company?: Record<string, { n_forecasts: number; clusters: number; brier_model: number; brier_unconditional: number; label: string }>
    by_target_category?: Record<string, { n_forecasts: number; clusters: number; brier_model: number; brier_unconditional: number; label: string }>
    events_in_catalogue?: number; stability?: Record<string, number | null>
    limitations?: string[]; promotion?: { status: string; requirements: string } }
  generation: { created: number; already_recorded: number; updated: number }; evaluation: Record<string, number>; notes: string[]; ledger_problems: string[]
}
export interface PredictionDetail {
  prediction_id: string; company: Ticker; target: string; target_label: string; target_definition: string; target_type: string
  probability: number | null; distribution?: Record<string, number> | null; interval_90?: number[] | null; horizon: string; forecast_start: string; forecast_expiry: string
  created_at: string; explanation: string; grades: { calibration: string; confidence: string; data_quality: string }
  reference_class: { basis: string; raw_triggers: number; effective_independent: number; trigger_events?: string[]; events_in_window?: number; trigger_category?: string | null }
  trigger: { story_id: string; title: string; url: string; publisher: string; published_at: string; available_at?: string }
  evidence: Record<string, unknown>[]; invalidators?: string[]; model_name: string; model_version: string; model_config_hash: string
  unconditional_probability?: number | null; time_to_event?: { n: number; median_days: number; p25: number; p75: number } | null
  conditional_market_impact?: { status: string; label: string; basis: string; effective_independent: number; p_positive?: number; p_negative?: number; p_neutral?: number
    abnormal_d1_pct?: { median: number; p25: number; p75: number; n_clusters: number }; neutral_band_pp?: number; assumptions?: string[]; separate_from_occurrence: string; expectation_mix?: Record<string, number> } | null
  occurrence_probability: { status: string }; analogue_event_ids?: string[]; hash: string; seq: number
  updates: { seq: number; created_at: string; probability: number | null; reason: string; evidence: Record<string, unknown>[]; model_version: string }[]
  evaluations: { seq: number; created_at: string; type: string; status: string; evidence: { title?: string; url?: string; publisher?: string; published_at?: string; publishers?: number }[]; notes?: string
    outcome_known_at?: string | null; coverage?: { adequate: boolean; share: number; heartbeat_days: number; window_days: number } | null; extra?: { scorable?: boolean; needs_review?: boolean }; reviewer?: string; reason?: string }[]
  status: string; latest: { probability: number | null; distribution: Record<string, number> | null }
}
export interface PredictionsFile { generated_at: string; predictions: Record<string, PredictionDetail>
  ledger: { records: number; problems: string[]; head_hash: string | null; heartbeat_days: number; model_versions: { name: string; version: string; config_hash: string; description: string; created_at: string }[] } }
export interface BigCycleMeasure { id: string; label: string; unit: string; read: string; value: number | null; change_1y: number | null; change_unit?: string; as_of: string | null }
export interface BigCycleFile {
  dimensions: { id: string; label: string; question: string; measured: BigCycleMeasure[]; not_collected: string[]; interpretation: Record<string, string> }[]
  channel_dimensions: Record<string, string[]>; notes: string[]
}
export interface Relevance { ticker: Ticker; score: number; mentioned: boolean; channels: string[]; reasons: string[] }
export interface ImportancePart { name: string; value: number; weight: number; note: string }
export interface NextNewsPrediction {
  id: string; target: string; label: string; horizon: string; probability: number | null; interval_90: number[] | null
  confidence: string; explanation: string; linked: boolean; impact_status?: string | null
}
export interface NextNewsEntry {
  ticker: Ticker; status: 'estimated' | 'no_reliable_estimate'; reason: string | null; trigger_label: string | null
  n_independent_triggers: number | null; pooled: boolean | null; predictions: NextNewsPrediction[]
  scenario_id: string | null
  scenario: { probabilities: Record<string, number>; labels: Record<string, string>; counts: Record<string, number>; n_triggers: number; grade: string; note: string; window_days: number } | null
}
export interface StoryClassification {
  version: string
  linguistic_sentiment: { label: string; positive_hits: number; negative_hits: number; note: string }
  evidence: { kind: string; note: string }
  market_surprise: { status: string; note: string }
  already_known: { status: string; note: string }
  novelty?: { status: string; basis: string }
  situation_tags: string[]
  companies: { ticker: Ticker; relevance: number; mechanism: string | null; story_direction: string; category: string | null; category_label: string | null
    financial_direction: string; financial_magnitude: string; affected_segments: string[]; time_horizon: string
    effects: { effect: string; direction: string; horizon: string }[]; conflicting_effects: boolean; classification_confidence: string
    sentiment_vs_financial: string }[]
}
export interface CoverageStory {
  next_news?: NextNewsEntry[]
  next_news_skipped?: { code: string; text: string }
  classification?: StoryClassification
  available_at?: string
  bigcycle_dimensions?: string[]
  id: string; title: string; url: string; publisher: string; source_id: string; source_kind: string
  published_at: string; event_time: string | null; event_time_note: string
  regions: string[]; categories: string[]
  entities: { companies: Ticker[]; channels: { id: string; label: string; words: string[] }[] }
  relevance: Relevance[]
  importance: { score: number; parts: ImportancePart[]; not_assessed: string[] }
  verification: { status: string; publishers: number; also_reported_by: { publisher: string; url: string; title: string }[]; note: string }
  source_quality: string; provenance: string
  summary: string | null; ai_summary: string | null; why_it_matters: string | null
  image: CoverImage | null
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
export interface Fundamentals {
  disclosed: { fact: string; source: string; url: string; as_of: string }[]
  drivers: { name: string; why: string; watch: string; held_indicators: string[]; not_collected: string[] }[]
}
export interface Company {
  fundamentals?: Fundamentals
  ticker: Ticker; name: string; exchange: string; currency: string; summary: string; image: CoverImage | null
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
  sample_sizes?: { observations: number; events: number; effective_independent: number; by_company: Record<string, { observations: number; events: number; effective_independent: number }> }
  inventory?: Record<string, { research_candidates_unverified: number; verified_events: number; with_usable_price_data: number; reference_class_eligible: number; eligible_clusters: number; excluded: { event_id: string; reason: string }[] }>
  data_quality_overall?: string
  benchmark_sensitivity?: Record<string, { n: number; median_gap_pp: number | null; max_gap_pp: number | null }>
  walk_forward?: {
    n_predictions: number
    overall: { n_predictions: number; n_independent_clusters?: number; models?: Record<string, { mae: number; rmse: number; mae_vol_scaled: number; directional_accuracy?: number }>; interval_coverage_90?: number }
    promotion: Record<string, { status: string; failing: string[] }>
    model_status: { validated: string[]; experimental: string[]; note: string }
  }
}

export interface BriefStory { id: string; title: string; url: string; publisher: string; published_at: string; importance: number; relevance: number; sentiment: string
  financial_direction: string; novelty?: string; classification_confidence: string; mechanism: string | null; segments: string[]; why?: string | null; magnitude: string; category_label: string | null }
export interface CompanyBriefData {
  ticker: Ticker; name: string; version: string; as_of: string; situation_label: string; summary: string; why: string
  tone: { label: string; counts: Record<string, number>; stories: number }
  financial_tilt: { label: string; method: string; stories_counted: number; stories_total: number; weight_by_direction: Record<string, number>; directional_share?: number; reading?: string
    rows: { id: string; title: string; direction: string; weight: number; novelty?: string; confidence: string }[] }
  top3: BriefStory[]; news_flow: Situation['news_volume']; risks: SituationItem[]; opportunities: SituationItem[]
  market: { as_of: string; benchmark: string; '1d'?: { stock_pct: number; benchmark_pct: number; excess_pct: number }; '5d'?: { stock_pct: number; benchmark_pct: number; excess_pct: number }
    '20d'?: { stock_pct: number; benchmark_pct: number; excess_pct: number }; volatility: { reading: string; realised_20d_annualised_pct: number | null; realised_1y_annualised_pct: number | null }; note: string }
  monitor: { prediction_id: string; label: string; horizon: string }[]; stories: number
}
