import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { Markets } from '@/lib/meridian/types'
import { PageHeader, Pill, Section, Sparkline, TableWrap } from '@/components/meridian/ui'
import { ImpactTable } from '@/components/meridian/analysis'
import { fmtChange, fmtDate, fmtValue } from '@/lib/meridian/format'

export const metadata: Metadata = { title: 'Market Impact' }

export default function MarketsPage() {
  const m = readData<Markets>('markets.json')
  if (!m) return <div className="px-4 py-10 text-sys-muted">No data published yet.</div>
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Market Impact" title="What the scenarios could mean for markets"
        intro="Two independent methods for each theme: what happened after comparable past events (event study), and what measured sensitivities imply for each scenario's shocks (factor model). Where they disagree, we say so." />

      <Section title="Scenario estimates by theme" kicker="20 trading days">
        <div className="grid gap-8">
          {m.impact.map(i => (
            <div key={i.theme} className="min-w-0">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-[15px] font-medium"><Link href={`/themes/${i.theme}#investor`} className="hover:underline">{i.title}</Link></h3>
                <span className="text-[12px] text-sys-dim">Past episodes: {i.event_label}</span>
              </div>
              <ImpactTable rows={i.rows} names={i.scenario_names} comparison={i.comparison} />
            </div>
          ))}
        </div>
        <p className="mt-4 max-w-3xl text-[12px] leading-relaxed text-sys-dim">
          Ranges reflect uncertainty in the measured sensitivities only, not the much larger day-to-day noise of markets (hover for the typical 20-day noise). These are conditional illustrations — “if these shocks happen” — not predictions that they will.
        </p>
      </Section>

      <Section title="Market board">
        <p className="mb-2 text-[12px] text-sys-dim">{m.notes.units}</p>
        <TableWrap>
          <table className="w-full min-w-[760px] text-left text-[13px]">
            <thead>
              <tr className="border-b border-sys-border text-[11px] text-sys-dim">
                <th className="py-2 pr-3 font-normal">Series</th><th className="py-2 pr-3 font-normal">Latest</th><th className="py-2 pr-3 font-normal">1 month</th>
                <th className="py-2 pr-3 font-normal">Year to date</th><th className="py-2 pr-3 font-normal">1 year</th><th className="py-2 pr-3 font-normal">1-year range position</th>
                <th className="py-2 pr-3 font-normal">Last 12 months</th><th className="py-2 font-normal">As of</th>
              </tr>
            </thead>
            {Object.entries(m.groups).map(([g, label]) => {
              const rows = m.series.filter(s => s.asset_class === g)
              if (!rows.length) return null
              return (
                <tbody key={g} className="font-mono">
                  <tr><td colSpan={8} className="pb-1 pt-4 font-sans text-[11px] uppercase tracking-wider text-sys-dim">{label}</td></tr>
                  {rows.map(s => (
                    <tr key={s.id} className="border-b border-[#1a1a1a]">
                      <td className="py-2 pr-3 font-sans text-sys-muted">{s.label}</td>
                      {s.available ? (
                        <>
                          <td className="py-2 pr-3 text-sys-text">{s.redistribution === 'full' ? fmtValue(s.value, s.unit) : <span className="text-sys-dim" title={m.notes.derived_only}>changes only</span>}</td>
                          <td className="py-2 pr-3">{fmtChange(s.change_1m, s.change_unit)}</td>
                          <td className="py-2 pr-3">{fmtChange(s.change_ytd, s.change_unit)}</td>
                          <td className="py-2 pr-3">{fmtChange(s.change_1y, s.change_unit)}</td>
                          <td className="py-2 pr-3">{s.percentile_1y != null ? `${s.percentile_1y}th pct` : '—'}</td>
                          <td className="py-2 pr-3"><Sparkline points={(s.history ?? s.history_indexed ?? []).slice(-53)} label={s.label} width={100} height={24} /></td>
                          <td className="py-2 text-[11px] text-sys-dim">{fmtDate(s.last_date)} {s.stale && <Pill tone="warning">stale</Pill>}</td>
                        </>
                      ) : <td colSpan={7} className="py-2 font-sans text-[12px] text-sys-dim">Unavailable on the last update</td>}
                    </tr>
                  ))}
                </tbody>
              )
            })}
          </table>
        </TableWrap>
        <p className="mt-2 text-[12px] text-sys-dim">{m.notes.derived_only} Sources and licences: <Link href="/sources" className="underline">Data sources</Link>.</p>
      </Section>
    </div>
  )
}
