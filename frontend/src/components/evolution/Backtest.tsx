'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { BASE_PATH } from '@/lib/api'
import type { CalBin, NextNewsFile } from '@/lib/coverage/types'
import { Empty, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { COMPANY_NAME } from '@/components/coverage/format'

const pct = (p: number | null | undefined) => (p == null ? 'n/a' : `${Math.round(p * 1000) / 10}%`)

type WF = { overall?: Record<string, unknown>; promotion?: { status?: string; reason?: string } & Record<string, unknown> }
type Val = { distinct_events: number; sample_sizes: { observations: number; events: number; effective_independent: number }; walk_forward: WF; reference_class_backtest: { verdict: string; reading: string; total_predictions: number }; generated_at: string }

function Count({ k, v, sub }: { k: string; v: React.ReactNode; sub: string }) {
  return <div className="rounded-md border border-sys-border bg-sys-surface p-3"><div className="sys-label">{k}</div><div className="font-mono text-[22px]">{v}</div><div className="text-[11px] leading-snug text-sys-dim">{sub}</div></div>
}

function Compare({ rows }: { rows: { label: string; v: number; note?: string; hi?: boolean }[] }) {
  const max = Math.max(...rows.map(r => r.v), 0.0001)
  return (
    <ul className="space-y-2">{rows.map(r => (
      <li key={r.label}><div className="flex justify-between text-[12px]"><span>{r.label}</span><span className="font-mono">{r.v.toFixed(4)}</span></div>
        <div className="h-2.5 rounded-sm bg-sys-elevated"><div className={`h-full rounded-sm ${r.hi ? 'bg-[#7db6f5]' : 'bg-sys-dim'}`} style={{ width: `${(r.v / max) * 100}%` }} /></div>
        {r.note && <div className="text-[11px] text-sys-dim">{r.note}</div>}</li>))}</ul>
  )
}

function Reliability({ bins, label }: { bins: CalBin[]; label: string }) {
  const W = 300, H = 300, P = 34
  const sx = (v: number) => P + v * (W - 2 * P), sy = (v: number) => H - P - v * (H - 2 * P)
  const maxn = Math.max(...bins.map(b => b.n), 1)
  const top = Math.min(1, Math.max(0.5, ...bins.map(b => Math.max(b.mean_predicted, b.observed_frequency)))) // keep the diagonal square
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-[340px]" role="img" aria-label="Reliability chart: predicted probability against observed frequency">
        <rect x={P} y={P} width={W - 2 * P} height={H - 2 * P} fill="none" stroke="#3a3a3a" />
        <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="#7a7a7a" strokeDasharray="4 3" />
        {bins.map(b => <g key={b.bin}><circle cx={sx(b.mean_predicted)} cy={sy(b.observed_frequency)} r={4 + 8 * Math.sqrt(b.n / maxn)} fill="#7db6f5" fillOpacity={0.55} stroke="#7db6f5" /><title>{`Predicted ${pct(b.mean_predicted)}, observed ${pct(b.observed_frequency)}, n=${b.n}`}</title></g>)}
        <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="10" fill="#8a8a8a">Predicted probability</text>
        <text x={10} y={H / 2} textAnchor="middle" fontSize="10" fill="#8a8a8a" transform={`rotate(-90 10 ${H / 2})`}>Observed frequency</text>
        {[0, 0.5, 1].map(v => <g key={v}><text x={sx(v)} y={H - P + 12} textAnchor="middle" fontSize="9" fill="#8a8a8a">{v * 100}%</text><text x={P - 4} y={sy(v) + 3} textAnchor="end" fontSize="9" fill="#8a8a8a">{v * 100}%</text></g>)}
      </svg>
      <p className="text-[11px] text-sys-dim">Dots on the dashed line would mean perfectly calibrated. Dot size shows how many forecasts fall in the bin (largest {maxn}). {label} Chart range is 0–100%; most forecasts sit near the bottom (top bin reaches {pct(top)}).</p>
    </div>
  )
}

function Breakdown({ title, rows }: { title: string; rows?: Record<string, { n_forecasts: number; clusters: number; brier_model: number; brier_unconditional: number; label: string }> }) {
  if (!rows) return null
  return (
    <div><div className="sys-label mb-1">{title}</div>
      <TableWrap><table className="w-full min-w-[460px] text-[12px]"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Group</th><th className="pr-3">Rows</th><th className="pr-3">Independent clusters</th><th className="pr-3">Model</th><th className="pr-3">Baseline</th><th>Reading</th></tr></thead><tbody>
        {Object.entries(rows).map(([k, r]) => <tr key={k} className="border-t border-sys-border"><td className="py-1 pr-3">{COMPANY_NAME[k] ?? k.replace(/_/g, ' ')}</td><td className="pr-3 font-mono">{r.n_forecasts}</td><td className="pr-3 font-mono">{r.clusters}</td><td className="pr-3 font-mono">{r.brier_model}</td><td className="pr-3 font-mono">{r.brier_unconditional}</td><td className="text-sys-dim">{r.label.replace(/_/g, ' ')}</td></tr>)}
      </tbody></table></TableWrap></div>
  )
}

export function BacktestView() {
  const [d, setD] = useState<NextNewsFile | null>(null)
  const [v, setV] = useState<Val | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    fetch(`${BASE_PATH}/data/coverage/next_news.json`).then(r => r.json()).then(setD).catch(() => setErr(true))
    fetch(`${BASE_PATH}/data/coverage/validation.json`).then(r => r.json()).then(setV).catch(() => setV(null))
  }, [])
  if (err) return <Empty>Backtest data failed to load.</Empty>
  if (!d) return <Empty>Loading…</Empty>
  const b = d.backtest, tr = d.track_record
  const live = tr.counts
  const resolved = (live.occurred ?? 0) + (live.partially_occurred ?? 0) + (live.not_observed_by_expiry ?? 0) + (live.inconclusive ?? 0) + (live.cancelled_or_invalidated ?? 0)
  const thin = b.label !== 'evaluated'
  return (
    <>
      <nav className="mb-6 flex flex-wrap gap-2 text-[12px]" aria-label="Backtests">
        <a href="#sequence" className="rounded-md border border-sys-border px-3 py-1.5 hover:bg-sys-elevated">A · News-sequence backtest</a>
        <a href="#stock" className="rounded-md border border-sys-border px-3 py-1.5 hover:bg-sys-elevated">B · Stock-reaction backtest</a>
        <a href="#live" className="rounded-md border border-sys-border px-3 py-1.5 hover:bg-sys-elevated">Live track record</a>
      </nav>

      <Section title="A · News-sequence backtest" kicker="What kind of news tended to come next, and how well was it predicted?" id="sequence">
        {b.status !== 'run' ? <Empty>{b.reading ?? 'The backtest has not run.'}</Empty> : (
          <div className="space-y-6">
            <div className={`rounded-md border p-3 text-[13px] leading-relaxed ${thin ? 'border-[#e0b050] bg-[#e0b050]/10' : 'border-sys-border'}`}>
              <Pill tone={thin ? 'warning' : 'info'}>{b.label.replace(/_/g, ' ')}</Pill>{' '}
              {thin ? <>This test rests on only <b>{b.independent_trigger_clusters}</b> independent trigger clusters. The {b.n_forecasts} rows below are not {b.n_forecasts} independent examples: each trigger is scored against many categories and windows, so they are heavily dependent. The numbers show that the machinery runs, not that the model has skill.</> : 'Enough independent triggers for a provisional reading.'}
              {' '}Not validated.
            </div>
            <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
              <Count k="Backtest rows" v={b.n_forecasts} sub="trigger × category × window; not independent" />
              <Count k="Unique events" v={b.events_in_catalogue ?? '—'} sub="in the verified catalogue" />
              <Count k="Independent clusters" v={b.independent_trigger_clusters ?? '—'} sub="what really limits the test" />
              <Count k="Live forecasts issued" v={live.total ?? 0} sub="made in real time, in the ledger" />
              <Count k="Live resolved" v={resolved} sub={`${tr.scored_binary} scored so far`} />
            </div>
            <p className="text-[12px] text-sys-muted">Period of triggers: {b.trigger_period?.join(' to ')}. Windows tested: {b.windows_days?.join(', ')} days. Method: {b.method}</p>

            <div className="grid gap-6 md:grid-cols-2">
              <div>
                <div className="sys-label mb-2">Brier score (lower is better)</div>
                <Compare rows={[
                  { label: 'Meridian next-news model', v: b.model!.brier, hi: true },
                  { label: 'Baseline: rate after any catalogued event', v: b.baselines!.unconditional_any_trigger.brier, note: 'Ignores what the trigger was. The fair comparison.' },
                  { label: 'Baseline: constant sample rate', v: b.baselines!.constant_sample_rate.brier, note: 'Uses the whole sample, including the future, so it is flattering to the baseline.' }]} />
                <p className="mt-2 text-[12px] text-sys-muted">Log loss {b.model!.log_loss} (baseline {b.baselines!.unconditional_any_trigger.log_loss}). Model minus fair baseline: {b.model_minus_unconditional_brier ? `${b.model_minus_unconditional_brier.mean} (90% interval ${b.model_minus_unconditional_brier.ci90.join(' to ')}, resampling ${b.model_minus_unconditional_brier.clusters} clusters)` : 'not computable'}. With so few clusters that interval is not trustworthy.</p>
                <p className="mt-1 text-[12px] text-sys-muted">Calibration error {b.calibration_error}. Average predicted {pct(b.mean_predicted)} versus observed {pct(b.observed_frequency)}: the model over-predicts on this sample.</p>
              </div>
              <div>
                <div className="sys-label mb-2">Reliability: predicted vs observed</div>
                {b.calibration && <Reliability bins={b.calibration} label={thin ? 'Insufficient data: read as a demonstration only.' : ''} />}
                <TableWrap><table className="mt-2 w-full text-[11px]"><thead><tr className="text-left text-sys-dim"><th>Bin</th><th>n</th><th>Predicted</th><th>Observed</th></tr></thead><tbody>
                  {b.calibration?.map(c => <tr key={c.bin} className="border-t border-sys-border"><td>{c.bin}</td><td>{c.n}</td><td>{pct(c.mean_predicted)}</td><td>{pct(c.observed_frequency)}</td></tr>)}</tbody></table></TableWrap>
              </div>
            </div>

            <div className="space-y-4">
              <Breakdown title="By forecast window (days)" rows={b.by_window} />
              <Breakdown title="By company" rows={b.by_company} />
              <Breakdown title="By predicted category" rows={b.by_target_category} />
            </div>

            <div>
              <div className="sys-label mb-1">Limits you should know</div>
              <ul className="list-disc space-y-1 pl-5 text-[12px] text-sys-muted">
                {b.limitations?.map(l => <li key={l}>{l}</li>)}
                <li>The catalogue is a curated selection of notable events, not every possible news development. A missing catalogue follow-up is not proof that nothing happened.</li>
              </ul>
              <p className="mt-2 text-[12px]"><b>Promotion status:</b> {b.promotion?.status}. {b.promotion?.requirements}</p>
            </div>
          </div>)}
      </Section>

      <Section title="B · Stock-reaction backtest" kicker="How did the share price behave after comparable events?" id="stock">
        <p className="max-w-3xl text-[13px] leading-relaxed text-sys-muted">A separate test, built on price data around {v?.distinct_events ?? 43} verified events. It asks whether estimates of abnormal stock returns beat plain baselines, using only information available before each event.</p>
        {v ? (
          <ul className="mt-3 space-y-1.5 text-[13px]">
            <li>{v.sample_sizes.observations} event-company observations, {v.sample_sizes.events} events, {v.sample_sizes.effective_independent} independent clusters.</li>
            <li>Reference-class backtest verdict: <b>{v.reference_class_backtest.verdict}</b>. {v.reference_class_backtest.reading}</li>
            <li>Walk-forward promotion: <b>{String(v.walk_forward.promotion?.status ?? 'not promoted')}</b>. No company model passes the promotion rules.</li>
          </ul>) : <Empty>Validation data not available.</Empty>}
        <p className="mt-3 text-[12px]"><Link href="/coverage/validation" className="font-medium text-[#7db6f5] hover:underline">Open the full stock-reaction validation →</Link> · event charts and return tables sit on each story page under Historical evidence.</p>
      </Section>

      <Section title="Live prediction track record" kicker="Forecasts made in real time" id="live">
        <p className="max-w-3xl text-[13px] text-sys-muted">{live.total ?? 0} forecasts have been issued; {live.pending ?? 0} are pending and {resolved} have a recorded outcome. Until forecasts resolve there is no live performance to report, and none is claimed. Each forecast is stored when it is made and never edited.</p>
        <p className="mt-2 text-[12px]"><Link href="/news-evolution#track" className="text-[#7db6f5] hover:underline">Open the ledger view →</Link> · Data generated {fmtDateTime(d.generated_at)}</p>
      </Section>

      <Section title="Three kinds of evidence, kept apart" kicker="Reading guide">
        <ul className="space-y-1.5 text-[13px] text-sys-muted">
          <li><b className="text-sys-text">Historical precedent:</b> what similar events were and how stocks moved. Descriptive. Per story.</li>
          <li><b className="text-sys-text">News-sequence backtest:</b> the model re-run on history. Section A. One result for the whole model, never for a single story.</li>
          <li><b className="text-sys-text">Live track record:</b> forecasts scored after the fact. The only honest test of performance going forward.</li>
        </ul>
      </Section>
    </>
  )
}
