import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { ValidationFile } from '@/lib/coverage/types'
import { Empty, Pill, PageHeader, Section, TableWrap } from '@/components/meridian/ui'
import { HORIZON_ORDER } from '@/components/coverage/format'

export const metadata: Metadata = { title: 'Validation and methods: company coverage' }

export default function Validation() {
  const v = readData<ValidationFile>('coverage/validation.json')
  return (
    <div className="mx-auto max-w-[1000px] px-4 pb-20 pt-6 md:px-6 md:pt-10">
      <Link href="/coverage" className="text-[12px] text-sys-muted hover:text-sys-text">← Coverage</Link>
      <PageHeader kicker="Validation" title="How far to trust the numbers"
        intro="Every model on these pages is tested against simple baselines on data it had not seen. Where the sample is too small to test, the page says so and does not present a forecast." />
      {!v ? <Empty>Validation data has not been built yet.</Empty> : (
        <>
          <Section title="Reliability tiers">
            <ul className="space-y-2 text-[13px]">{Object.entries(v.tiers).map(([k, d]) => <li key={k}><Pill tone={k === 'A' ? 'warning' : 'info'}>Tier {k}</Pill> <span className="ml-1 text-[#d4d4d4]">{d}</span></li>)}</ul>
          </Section>
          <Section title="Event-based estimates" kicker="Reference-class backtest">
            <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">
              {v.distinct_events} verified events and {Object.values(v.observations).reduce((a, b) => a + b, 0)} company observations ({Object.entries(v.observations).map(([t, n]) => `${t} ${n}`).join(', ')}).
              <strong className="ml-1 font-medium text-sys-text">Verdict: {v.reference_class_backtest.verdict.replace(/_/g, ' ')}.</strong> {v.reference_class_backtest.reading}
            </p>
            <TableWrap><table className="w-full min-w-[560px] border-collapse text-[12px]">
              <thead><tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted"><th className="py-1.5 pr-3 font-normal">Horizon</th><th className="px-2 text-right font-normal">Predictions</th><th className="px-2 text-right font-normal">Model error</th><th className="px-2 text-right font-normal">Zero-effect error</th><th className="px-2 text-right font-normal">Direction right</th></tr></thead>
              <tbody>{Object.entries(v.reference_class_backtest.horizons).map(([k, h]) => (
                <tr key={k} className="border-t border-[#1a1a1a]"><th scope="row" className="py-1.5 pr-3 text-left font-normal">{h.label}</th><td className="px-2 text-right font-mono">{h.n_predictions}</td>
                  <td className="px-2 text-right font-mono">{h.mae_model_pct ?? '—'}</td><td className="px-2 text-right font-mono">{h.mae_zero_pct ?? '—'}</td><td className="px-2 text-right font-mono">{h.directional_accuracy != null ? `${Math.round(h.directional_accuracy * 100)}%` : '—'}</td></tr>))}</tbody>
            </table></TableWrap>
          </Section>
          <Section title="Normal-range baselines" kicker="Walk-forward backtest, Tier C">
            {Object.values(v.baseline_backtests).map(b => (
              <div key={b.ticker} className="mb-6">
                <h3 className="mb-1 text-[14px] font-medium">{b.ticker} <span className="font-normal text-sys-muted">· forecasts made every {b.origin_step_days} days since {b.since}</span></h3>
                <p className="mb-2 max-w-3xl text-[12px] leading-relaxed text-sys-muted">{b.reading}</p>
                <TableWrap><table className="w-full min-w-[640px] border-collapse text-[12px]">
                  <thead><tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted"><th className="py-1.5 pr-3 font-normal">Horizon</th><th className="px-2 text-right font-normal">Origins</th><th className="px-2 text-right font-normal">90% interval hit rate</th><th className="px-2 text-right font-normal">50% hit rate</th><th className="px-2 text-right font-normal">Error vs zero-return</th></tr></thead>
                  <tbody>{HORIZON_ORDER.filter(k => b.horizons[k]).map(k => { const h = b.horizons[k]; const off = Math.abs(h.coverage_90 - 0.9) > 0.1; return (
                    <tr key={k} className="border-t border-[#1a1a1a]"><th scope="row" className="py-1.5 pr-3 text-left font-normal">{h.label}</th><td className="px-2 text-right font-mono">{h.origins}</td>
                      <td className={`px-2 text-right font-mono ${off ? 'text-[#fbc94f]' : ''}`}>{Math.round(h.coverage_90 * 100)}%{off ? ' ⚠' : ''}</td><td className="px-2 text-right font-mono">{Math.round(h.coverage_50 * 100)}%</td>
                      <td className="px-2 text-right font-mono">{h.mae_median_pct} vs {h.mae_zero_pct}</td></tr>) })}</tbody>
                </table></TableWrap>
              </div>
            ))}
            <p className="text-[11px] text-sys-dim">A well-calibrated 90% interval contains the outcome about 90% of the time. ⚠ marks a gap of more than 10 points. Overlapping horizons mean far fewer independent tests than origins.</p>
          </Section>
          <Section title="Data quality">
            <ul className="list-disc space-y-1 pl-5 text-[13px] leading-relaxed text-[#d4d4d4]">{v.data.notes.map(n => <li key={n}>{n}</li>)}
              <li>Latest prices: {Object.entries(v.data.last_price_dates).map(([t, d]) => `${t} ${d}`).join(', ')}.</li></ul>
            {v.data.flags.length > 0 && <p className="mt-3 text-[12px] text-[#fbc94f]">Flagged windows: {v.data.flags.map(f => `${f.ticker} ${f.event_id} (${f.flags.join('; ')})`).join('; ')}</p>}
          </Section>
          <Section title="Not yet done">
            <ul className="list-disc space-y-1 pl-5 text-[13px] leading-relaxed text-sys-muted">
              <li>No Tier A model exists. Nothing here has been validated out of sample on enough independent events.</li>
              <li>No company forecast is in the append-only registry, so there is no live track record.</li>
              <li>No consensus or options data, so “already priced in” cannot be measured.</li>
              <li>No Mercedes-Benz newsroom feed is reachable by script; Mercedes news arrives through general publishers.</li>
            </ul>
          </Section>
        </>
      )}
    </div>
  )
}
