import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { ScoreAgg, Tracker } from '@/lib/meridian/types'
import { Empty, ExtLink, PageHeader, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { fmtDate, fmtDateTime, fmtProb } from '@/lib/meridian/format'

export const metadata: Metadata = { title: 'Prediction Tracker' }

function AggTable({ title, rows }: { title: string; rows: Record<string, ScoreAgg> }) {
  const entries = Object.entries(rows)
  return (
    <div>
      <div className="sys-label mb-2">{title}</div>
      {entries.length === 0 ? <p className="text-[12px] text-sys-dim">No resolved forecasts yet.</p> : (
        <table className="w-full text-left font-mono text-[12px]">
          <thead><tr className="text-[11px] text-sys-dim"><th className="py-1 font-normal">Group</th><th className="py-1 font-normal">n</th><th className="py-1 font-normal">Brier</th><th className="py-1 font-normal">Baseline</th></tr></thead>
          <tbody>{entries.map(([k, v]) => <tr key={k} className="border-t border-[#1a1a1a]"><td className="py-1">{k}</td><td>{v.n}</td><td>{v.brier ?? '—'}</td><td>{v.baseline_brier ?? '—'}</td></tr>)}</tbody>
        </table>
      )}
    </div>
  )
}

export default function TrackerPage() {
  const t = readData<Tracker>('tracker.json')
  if (!t) return <div className="px-4 py-10 text-sys-muted">No data published yet.</div>
  const o = t.score.overall
  const latest = new Map<string, (typeof t.snapshots)[number]>()
  t.snapshots.forEach(s => latest.set(s.forecast_id, s))
  const res = Object.fromEntries(t.resolutions.map(r => [r.forecast_id, r]))
  const small = o.n < t.score.min_sample_for_conclusions
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Prediction Tracker" title="Every forecast, every outcome, scored"
        intro="Forecasts are written to a public, append-only registry before outcomes are known. Nothing is deleted or rewritten. Resolved forecasts are scored with the Brier score (0 is perfect, 0.25 is what always saying 50% earns) and compared with each forecast's simple baseline." />

      {small && (
        <div className="mb-6 rounded-md border border-[#fbb315]/40 bg-[#fbb315]/[0.06] px-4 py-3 text-[13px] text-[#e9d29a]">
          {o.n === 0 ? 'No forecast has resolved yet.' : `Only ${o.n} forecast${o.n === 1 ? ' has' : 's have'} resolved.`} At least {t.score.min_sample_for_conclusions} are needed before the track record says anything meaningful. Until then, read the scores as a record, not as evidence of skill.
        </div>
      )}

      <div className="mb-8 grid grid-cols-2 gap-3 md:grid-cols-4">
        {[['Forecasts', t.n_forecasts], ['Open', t.n_open], ['Resolved', t.n_resolved], ['Brier (lower is better)', o.n ? o.brier : '—']].map(([k, v]) => (
          <div key={k as string} className="rounded-md border border-sys-border bg-sys-surface p-4">
            <div className="sys-label mb-2">{k}</div><div className="font-mono text-[24px] leading-none">{v as string | number}</div>
          </div>
        ))}
      </div>

      <Section title="Calibration" kicker="Do 30% forecasts happen 30% of the time?">
        <TableWrap>
          <table className="w-full min-w-[480px] text-left font-mono text-[12px]">
            <thead><tr className="border-b border-sys-border text-[11px] text-sys-dim"><th className="py-2 font-normal">Forecast range</th><th className="py-2 font-normal">n</th><th className="py-2 font-normal">Average forecast</th><th className="py-2 font-normal">Observed frequency</th></tr></thead>
            <tbody>{t.score.calibration.map(b => (
              <tr key={b.bin} className="border-b border-[#1a1a1a]"><td className="py-1.5">{b.bin}</td><td>{b.n}</td><td>{b.mean_forecast != null ? fmtProb(b.mean_forecast) : '—'}</td><td>{b.observed_frequency != null ? fmtProb(b.observed_frequency) : '—'}</td></tr>
            ))}</tbody>
          </table>
        </TableWrap>
      </Section>

      <div className="mb-10 grid gap-6 md:grid-cols-3">
        <AggTable title="By tier" rows={t.score.by_tier} />
        <AggTable title="By horizon" rows={t.score.by_horizon} />
        <AggTable title="By category" rows={t.score.by_category} />
      </div>

      <Section title="Registry" right={<ExtLink href={t.registry_url}>Raw registry file</ExtLink>}>
        {latest.size === 0 ? <Empty>The registry is empty.</Empty> : (
          <TableWrap>
            <table className="w-full min-w-[720px] text-left text-[12px]">
              <thead><tr className="border-b border-sys-border text-[11px] text-sys-dim">
                <th className="py-2 pr-3 font-normal">ID</th><th className="py-2 pr-3 font-normal">Question</th><th className="py-2 pr-3 font-normal">Tier</th>
                <th className="py-2 pr-3 font-normal">Latest</th><th className="py-2 pr-3 font-normal">Snapshots</th><th className="py-2 pr-3 font-normal">Recorded</th><th className="py-2 font-normal">Outcome</th>
              </tr></thead>
              <tbody>
                {Array.from(latest.values()).map(f => (
                  <tr key={f.forecast_id} className="border-b border-[#1a1a1a] align-top">
                    <td className="py-2 pr-3 font-mono"><Link href={`/radar/${f.forecast_id}`} className="hover:underline">{f.forecast_id}</Link></td>
                    <td className="py-2 pr-3 text-sys-muted">{f.question}</td>
                    <td className="py-2 pr-3 font-mono">{f.tier}</td>
                    <td className="py-2 pr-3 font-mono">{fmtProb(f.probability)}</td>
                    <td className="py-2 pr-3 font-mono">{f.snapshot}</td>
                    <td className="py-2 pr-3 font-mono text-sys-dim">{fmtDate(f.created_at)}</td>
                    <td className="py-2">{res[f.forecast_id] ? <Pill tone="strong">{res[f.forecast_id].outcome === 'annulled' ? 'annulled' : res[f.forecast_id].outcome === 1 ? 'YES' : 'NO'}</Pill> : <span className="text-sys-dim">pending · {fmtDate(f.resolution_deadline)}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )}
        <p className="mt-3 text-[12px] text-sys-dim">
          Integrity check on the last build: {t.integrity_errors.length === 0 ? 'every hash and chain verified.' : `${t.integrity_errors.length} problem(s): ${t.integrity_errors.join('; ')}`}
          {t.resolutions.length > 0 && <> Last resolution recorded {fmtDateTime(t.resolutions[t.resolutions.length - 1].recorded_at)}.</>}
        </p>
      </Section>
    </div>
  )
}
