'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { BASE_PATH } from '@/lib/api'
import type { NextNewsEntry, NextNewsPrediction, PredictionDetail, PredictionsFile, StoryClassification, Ticker } from '@/lib/coverage/types'
import { Pill } from '@/components/meridian/ui'
import { COMPANY_NAME, TICKER_SLUG } from '@/components/coverage/format'

const pct = (p: number | null | undefined) => (p == null ? 'n/a' : `${Math.round(p * 100)}%`)
const HORIZON_TEXT: Record<string, string> = { '7d': 'Within 7 days', '30d': 'Within 30 days', '90d': 'Within 90 days', '180d': 'Within 180 days' }
const HORIZON_ORDER = ['7d', '30d', '90d', '180d']

export function usePredictions() {
  const [f, setF] = useState<PredictionsFile | null>(null)
  useEffect(() => { fetch(`${BASE_PATH}/data/coverage/predictions.json`).then(r => r.json()).then(setF).catch(() => setF(null)) }, [])
  return f
}

const STATUS_TONE = (s?: string) => (s === 'occurred' || s === 'partially_occurred' ? 'good' : s === 'not_observed_by_expiry' || s === 'inconclusive' ? 'warning' : 'info') as 'good' | 'warning' | 'info'
const STATUS_TEXT = (s?: string) => (s === 'occurred' ? 'Subsequently occurred' : s === 'partially_occurred' ? 'Partly occurred' : s === 'not_observed_by_expiry' ? 'Not observed by expiry' : s === 'inconclusive' ? 'Inconclusive' : s === 'cancelled_or_invalidated' ? 'Cancelled' : 'Predicted · pending')

/** One bar per forecast. Probability is the filled part; the lighter band is the 90% interval. Bars are independent: they do not sum to 100%. */
function Bar({ p, detail }: { p: NextNewsPrediction; detail?: PredictionDetail }) {
  const lo = p.interval_90?.[0], hi = p.interval_90?.[1]
  const status = detail?.status
  return (
    <li className="py-2">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <Link href={`/news-evolution/prediction?id=${p.id}`} className="text-[13px] text-[#e6e1d3] hover:underline">{p.label}</Link>
        <span className="font-mono text-[13px] text-sys-text">{pct(p.probability)}<span className="ml-1 text-[11px] text-sys-dim">{p.horizon}</span></span>
      </div>
      <div className="relative mt-1 h-2.5 w-full rounded-sm bg-sys-elevated" role="img" aria-label={`${p.label}: ${pct(p.probability)} within ${p.horizon}${lo != null && hi != null ? `, 90% interval ${pct(lo)} to ${pct(hi)}` : ''}`}>
        {lo != null && hi != null && <div className="absolute inset-y-0 rounded-sm bg-[#7db6f5]/25" style={{ left: `${lo * 100}%`, width: `${Math.max((hi - lo) * 100, 1)}%` }} />}
        <div className="absolute inset-y-0 left-0 rounded-sm bg-[#7db6f5]" style={{ width: `${(p.probability ?? 0) * 100}%` }} />
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-sys-dim">
        {lo != null && hi != null && <span>90% interval {pct(lo)}–{pct(hi)}</span>}
        <Pill tone={p.confidence === 'insufficient' ? 'warning' : 'neutral'} title="Evidence grade from the number of independent historical triggers. Not a measure of calibration.">{p.confidence}</Pill>
        {status && status !== 'pending' && <Pill tone={STATUS_TONE(status)}>{STATUS_TEXT(status)}</Pill>}
        {p.linked && <span>earlier forecast</span>}
      </div>
    </li>
  )
}

export function ProbabilityBars({ entry, details }: { entry: NextNewsEntry; details?: Record<string, PredictionDetail> }) {
  const groups = HORIZON_ORDER.map(h => ({ h, rows: entry.predictions.filter(p => p.horizon === h) })).filter(g => g.rows.length)
  return (
    <div>
      <div className="mb-1 text-[11px] text-sys-dim">Each bar is a separate forecast. They are not alternatives and do not add up to 100%: more than one can happen.</div>
      {groups.map(g => (
        <div key={g.h} className="mt-2">
          <div className="sys-label">{HORIZON_TEXT[g.h]}</div>
          <ul className="divide-y divide-sys-border">{g.rows.map(p => <Bar key={p.id} p={p} detail={details?.[p.id]} />)}</ul>
        </div>))}
      <p className="mt-2 text-[11px] text-sys-dim">Only windows with a forecast are shown. Basis: {entry.n_independent_triggers} independent earlier episodes{entry.pooled ? ', pooled across companies' : ''}.</p>
    </div>
  )
}

/** Mutually exclusive scenarios: one branch happens first. Probabilities sum to 100%. */
export function ScenarioBranches({ entry }: { entry: NextNewsEntry }) {
  const sc = entry.scenario
  if (!sc) return null
  const rows = Object.entries(sc.probabilities).sort((a, b) => b[1] - a[1])
  const total = rows.reduce((a, [, v]) => a + v, 0)
  return (
    <div className="rounded-md border border-sys-border p-3">
      <div className="sys-label mb-1">Which development is reported first? (mutually exclusive · within {sc.window_days} days)</div>
      <div className="flex items-start gap-3">
        <div className="mt-1 shrink-0 rounded-sm border border-sys-border bg-sys-elevated px-2 py-1 text-[11px]">Current story</div>
        <ul className="min-w-0 flex-1 space-y-1.5 border-l border-sys-border pl-3">
          {rows.map(([k, v]) => (
            <li key={k} className="relative">
              <span className="absolute -left-3 top-3 h-px w-3 bg-sys-border" aria-hidden />
              <div className="flex justify-between gap-2 text-[12px]"><span className={k === 'none_catalogued' ? 'text-sys-muted' : 'text-[#e6e1d3]'}>{sc.labels[k] ?? k}</span><span className="font-mono">{pct(v)}</span></div>
              <div className="h-1.5 rounded-sm bg-sys-elevated"><div className={`h-full rounded-sm ${k === 'none_catalogued' ? 'bg-sys-dim' : 'bg-[#e0b050]'}`} style={{ width: `${v * 100}%` }} /></div>
            </li>))}
        </ul>
      </div>
      <p className="mt-2 text-[11px] text-sys-dim">Branches sum to {Math.round(total * 100)}%. Based on {sc.n_triggers} independent earlier episodes ({sc.grade}); smoothed, so rare outcomes are not shown as impossible. {entry.scenario_id && <Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${entry.scenario_id}`}>Scenario record</Link>}</p>
    </div>
  )
}

function NodeDetail({ p, d }: { p: NextNewsPrediction; d?: PredictionDetail }) {
  if (!d) return <p className="mt-2 text-[11px] text-sys-dim">Loading forecast record…</p>
  const rc = d.reference_class, imp = d.conditional_market_impact
  return (
    <div className="mt-2 space-y-1.5 text-[11px] leading-relaxed text-sys-muted">
      <p>{d.explanation}</p>
      <p>Reference class: {rc.basis}, {rc.raw_triggers} triggers, {rc.effective_independent} independent{rc.events_in_window != null ? `, ${rc.events_in_window} followed in the window` : ''}. Interval {p.interval_90 ? `${pct(p.interval_90[0])}–${pct(p.interval_90[1])}` : 'n/a'}. Model {d.model_version}.</p>
      {rc.trigger_events && rc.trigger_events.length > 0 && <p>Precedents: {rc.trigger_events.map(e => <Link key={e} className="mr-2 text-[#7db6f5] hover:underline" href={`/coverage/${TICKER_SLUG[d.company]}#events`}>{e}</Link>)}</p>}
      {imp?.status === 'insufficient' ? <p>Market implication: not estimable. Only {imp.effective_independent} independent comparable episode{imp.effective_independent === 1 ? '' : 's'}.</p>
        : imp ? <p>If it happens, past one-day reactions vs benchmark: positive {pct(imp.p_positive)}, negative {pct(imp.p_negative)}, neutral {pct(imp.p_neutral)}. Occurrence is not the same as a market surprise.</p> : null}
      <Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${p.id}`}>Full forecast record</Link>
    </div>
  )
}

/** Time-ordered flow. Columns are time windows, not causal links: the model does not chain forecasts. */
export function EvolutionFlow({ entry, title, classification, details }: { entry: NextNewsEntry; title: string; classification?: StoryClassification; details?: Record<string, PredictionDetail> }) {
  const near = entry.predictions.filter(p => p.horizon === '7d' || p.horizon === '30d')
  const later = entry.predictions.filter(p => p.horizon === '90d' || p.horizon === '180d')
  const c = classification?.companies.find(x => x.ticker === entry.ticker)
  const col = 'rounded-md border p-2.5 text-[12px]'
  const node = (p: NextNewsPrediction) => {
    const st = details?.[p.id]?.status
    const done = st === 'occurred' || st === 'partially_occurred'
    return (
      <details key={p.id} className={`${col} ${done ? 'border-[#5fbf7f] bg-[#5fbf7f]/10' : 'border-dashed border-sys-dim'}`}>
        <summary className="cursor-pointer list-none">
          <div className="text-[#e6e1d3]">{p.label}</div>
          <div className="mt-0.5 font-mono text-[11px] text-sys-muted">{pct(p.probability)} · {p.horizon} · {p.confidence}</div>
          <div className="mt-0.5 text-[10px] uppercase tracking-wider text-sys-dim">{done ? 'Subsequently occurred' : 'Model-generated · not an event'}</div>
        </summary>
        <NodeDetail p={p} d={details?.[p.id]} />
      </details>)
  }
  const none = (t: string) => <div className={`${col} border-dashed border-sys-border text-sys-dim`}>{t}</div>
  const impacts = entry.predictions.map(p => ({ p, i: details?.[p.id]?.conditional_market_impact })).filter(x => x.i)
  const est = impacts.filter(x => x.i?.status !== 'insufficient')
  return (
    <div>
      <div className="grid gap-2 md:grid-cols-5">
        <div><div className="sys-label mb-1">Current news</div><div className={`${col} border-[#e0b050] bg-[#e0b050]/10 text-[#e6e1d3]`}>{title}<div className="mt-1 text-[10px] uppercase tracking-wider text-sys-dim">Reported</div></div></div>
        <div><div className="sys-label mb-1">Possible next · ≤30 days</div><div className="space-y-2">{near.length ? near.map(node) : none('No forecast supported for this window.')}</div></div>
        <div><div className="sys-label mb-1">Possible later · 90–180 days</div><div className="space-y-2">{later.length ? later.map(node) : none('No forecast supported for this window.')}</div></div>
        <div><div className="sys-label mb-1">Company consequence</div>
          <div className={`${col} border-dashed border-sys-border`}>{c ? <>Exposure: {c.affected_segments.join(', ') || 'not specified'}.<div className="mt-1 text-sys-muted">Expected direction: {c.financial_direction}; size {c.financial_magnitude}.</div><div className="mt-1 text-[10px] uppercase tracking-wider text-sys-dim">Model hypothesis</div></> : 'Not classified.'}</div></div>
        <div><div className="sys-label mb-1">Potential market impact</div>
          <div className={`${col} border-dashed border-sys-border`}>{est.length ? est.map(x => <div key={x.p.id}>{x.p.label}: {pct(x.i?.p_positive)} up / {pct(x.i?.p_negative)} down / {pct(x.i?.p_neutral)} flat (one day, vs benchmark)</div>)
            : <>Not estimable: too few independent comparable episodes.</>}<div className="mt-1 text-[10px] uppercase tracking-wider text-sys-dim">Conditional on occurrence</div></div></div>
      </div>
      <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-sys-dim">
        <span><i className="mr-1 inline-block h-2 w-2 rounded-sm bg-[#e0b050]" />Current reported</span>
        <span><i className="mr-1 inline-block h-2 w-2 rounded-sm border border-dashed border-sys-dim" />Predicted (model)</span>
        <span><i className="mr-1 inline-block h-2 w-2 rounded-sm bg-[#5fbf7f]" />Predicted, then occurred</span>
        <span><i className="mr-1 inline-block h-2 w-2 rounded-sm bg-[#7db6f5]" />Confirmed historical (see precedents)</span>
      </div>
      <p className="mt-1 text-[11px] text-sys-dim">Columns show time windows. Forecasts are not chained: one does not cause the next. Click a node to inspect it.</p>
    </div>
  )
}

export function BacktestLinks({ ticker, compact }: { ticker?: Ticker; compact?: boolean }) {
  return (
    <div className={`flex flex-wrap gap-x-4 gap-y-1 text-[12px] ${compact ? '' : 'mt-3'}`}>
      <Link href="/news-evolution/backtest" className="font-medium text-[#7db6f5] hover:underline">View backtest →</Link>
      <Link href="/news-evolution/backtest#stock" className="text-[#7db6f5] hover:underline">Stock-reaction backtest</Link>
      <Link href="/news-evolution#track" className="text-[#7db6f5] hover:underline">Live track record</Link>
      {ticker && <Link href={`/coverage/${TICKER_SLUG[ticker]}`} className="text-[#7db6f5] hover:underline">{COMPANY_NAME[ticker]} page</Link>}
    </div>
  )
}

/** Forecast panel used in the brief and on story pages. */
export function NextPanel({ entries, skipped, title, classification, detailed = true }: {
  entries?: NextNewsEntry[]; skipped?: { code: string; text: string }; title: string; classification?: StoryClassification; detailed?: boolean
}) {
  const preds = usePredictions()
  const details = preds?.predictions
  const est = (entries ?? []).filter(e => e.status === 'estimated')
  const none = (entries ?? []).filter(e => e.status !== 'estimated')
  return (
    <div className="space-y-4">
      {est.map(e => (
        <div key={e.ticker} className="rounded-md border border-sys-border bg-sys-surface p-3 md:p-4">
          <div className="mb-2 flex flex-wrap items-center gap-2 text-[13px]"><b>{COMPANY_NAME[e.ticker]}</b>{e.trigger_label && <span className="text-sys-muted">after: {e.trigger_label}</span>}
            <Pill tone="info">experimental · not validated</Pill></div>
          <div className="grid items-start gap-4 lg:grid-cols-2"><ProbabilityBars entry={e} details={details} /><ScenarioBranches entry={e} /></div>
          {detailed && <details className="mt-3"><summary className="cursor-pointer text-[12px] text-[#7db6f5]">News evolution map</summary><div className="mt-2"><EvolutionFlow entry={e} title={title} classification={classification} details={details} /></div></details>}
        </div>))}
      {none.map(e => <p key={e.ticker} className="rounded-md border border-sys-border p-3 text-[12px] text-sys-muted"><b>{COMPANY_NAME[e.ticker]}:</b> No reliable next-news estimate. {e.reason}</p>)}
      {est.length === 0 && none.length === 0 && (
        <p className="rounded-md border border-sys-border p-3 text-[12px] text-sys-muted">No reliable next-news estimate is available for this story. {skipped?.text ?? 'No forecast was generated for it.'} This is a normal outcome, not a fault: Meridian gives no probability where history is too thin.</p>)}
    </div>
  )
}
