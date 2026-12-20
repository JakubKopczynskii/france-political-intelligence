import type { Metadata } from 'next'
import Link from 'next/link'
import { notFound } from 'next/navigation'
import { readData } from '@/lib/meridian/data'
import type { BigCycleFile, CompaniesFile, EventsFile, StoriesFile } from '@/lib/coverage/types'
import { BigCyclePanel } from '@/components/coverage/BigCycle'
import { Card, Empty, ExtLink, KV, PageHeader, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { EventChart } from '@/components/coverage/EventChart'
import { ReturnTable } from '@/components/coverage/ReturnTable'
import { Card as StoryCard } from '@/components/coverage/CoverageFeed'
import { BENCH_LABEL, HORIZON_ORDER, fp, tone } from '@/components/coverage/format'
import { Credit, Picture } from '@/components/coverage/Picture'

const SLUGS: Record<string, string> = { nvda: 'NVDA', aapl: 'AAPL', mbg: 'MBG.DE' }
export const dynamicParams = false
export function generateStaticParams() {
  return Object.keys(SLUGS).map(ticker => ({ ticker }))
}
export function generateMetadata({ params }: { params: { ticker: string } }): Metadata {
  const t = SLUGS[params.ticker]
  return { title: t ? `${t}: news, exposures and historical events` : 'Company' }
}

export default function CompanyPage({ params }: { params: { ticker: string } }) {
  const t = SLUGS[params.ticker]
  const companies = readData<CompaniesFile>('coverage/companies.json')
  const c = companies?.companies[t]
  if (!t || !c) notFound()
  const events = readData<EventsFile>('coverage/events.json')
  const stories = readData<StoriesFile>('coverage/stories.json')
  const bigcycle = readData<BigCycleFile>('coverage/bigcycle.json')
  const mine = (events?.events ?? []).filter(e => e.observations.some(o => o.ticker === t))
  const news = (stories?.stories ?? []).filter(s => s.relevance.some(r => r.ticker === t)).slice(0, 6)
  const primary = c.benchmarks.primary
  const base = c.baseline
  const strongest = [...c.exposures].sort((a, b) => b.evidence.filter(e => e.status !== 'to_verify').length - a.evidence.filter(e => e.status !== 'to_verify').length)

  return (
    <div className="mx-auto max-w-[1100px] px-4 pb-20 pt-6 md:px-6 md:pt-10">
      <Link href="/coverage" className="text-[12px] text-sys-muted hover:text-sys-text">← Coverage</Link>
      <PageHeader kicker={`${c.exchange} · ${c.ticker} · ${c.currency}`} title={c.name} intro={c.summary} />
      {c.image && <figure className="-mt-2 mb-8"><Picture image={c.image} priority className="h-[200px] w-full rounded-md md:h-[320px]" /><Credit image={c.image} /></figure>}

      <Section title="Current news" kicker="Stories linked to this company">
        {news.length ? news.map(s => <StoryCard key={s.id} s={s} />) : <Empty>No current story has a documented link to {c.name}.</Empty>}
      </Section>

      <Section title="What the company is exposed to" kicker="Evidence-based profile" id="exposures">
        <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">Each row is a mechanism through which news can reach the company. Figures link to the source; “to verify” means the claim has no confirming source yet. A direction is a hint, not a forecast.</p>
        <div className="space-y-3">
          {strongest.map(x => (
            <details key={x.channel} className="rounded-md border border-sys-border bg-sys-surface px-4 py-3">
              <summary className="cursor-pointer text-[14px] text-sys-text">
                {x.channel_label} <span className="ml-2 text-[12px] text-sys-muted">{x.direction_hint} · confidence {x.confidence}</span>
              </summary>
              <div className="mt-3 space-y-2 text-[13px] leading-relaxed text-[#d4d4d4]">
                <p>{x.mechanism}</p>
                {x.evidence.length > 0 && <ul className="list-disc space-y-1 pl-5">{x.evidence.map(e => <li key={e.fact}>{e.fact} <ExtLink href={e.url}>source</ExtLink> <span className="text-sys-dim">({e.as_of}; {e.status.replace(/_/g, ' ')})</span></li>)}</ul>}
                {x.evidence_against.length > 0 && <p><span className="text-sys-muted">Evidence against: </span>{x.evidence_against.join(' ')}</p>}
                {x.missing.length > 0 && <p><span className="text-sys-muted">Missing data: </span>{x.missing.join(' ')}</p>}
              </div>
            </details>
          ))}
        </div>
        {c.unknown.length > 0 && <p className="mt-3 text-[12px] text-sys-dim">Not established: {c.unknown.join(' ')}</p>}
      </Section>

      <Section title="Past events and what the stock did" kicker={`${c.events.length} verified observations`} id="events">
        {mine.length === 0 ? <Empty>No verified events yet.</Empty> : (
          <div className="space-y-8">
            {mine.map(e => {
              const o = e.observations.find(x => x.ticker === t)!
              const d0 = o.windows.d0
              return (
                <article key={e.id}>
                  <div className="mb-1 flex flex-wrap items-center gap-1.5"><Pill>{e.date}</Pill><Pill>{e.kind}</Pill>{d0 && <Pill tone={d0.stock! < 0 ? 'warning' : 'good'}>event day {fp(d0.stock)}</Pill>}</div>
                  <h3 className="font-serif text-[19px] font-medium text-[#f5f1e8]">{e.title}</h3>
                  <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-[#cfcabd]">{e.summary}</p>
                  <details className="mt-2"><summary className="cursor-pointer text-[12px] text-[#7db6f5]">Returns, chart, confounders and sources</summary>
                    <div className="mt-3 space-y-4">
                      <ReturnTable obs={o} primary={primary} sector={c.benchmarks.sector} />
                      <EventChart obs={o} primary={primary} />
                      {e.confounders.length > 0 && <p className="text-[13px]"><span className="text-sys-muted">Other things happening: </span>{e.confounders.join(' ')}</p>}
                      {o.data_flags.length > 0 && <p className="text-[12px] text-[#fbc94f]">Data note: {o.data_flags.join('; ')}</p>}
                      <p className="text-[12px] text-sys-muted">Sources: {e.sources.map((s, i) => <span key={s.url}>{i > 0 && ' · '}<ExtLink href={s.url}>{s.publisher}</ExtLink></span>)}</p>
                    </div>
                  </details>
                </article>
              )
            })}
          </div>
        )}
      </Section>

      <Section title="How the stock normally behaves" kicker="Tier C · unconditional baseline" id="baseline">
        <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">
          Ranges built by resampling {base.sample_days.toLocaleString('en-GB')} trading days ({base.sample_start} to {base.sample_end}) in 10-day blocks, {base.simulations.toLocaleString('en-GB')} simulations.
          This describes ordinary behaviour, not the effect of any news. The sample&apos;s own drift ({fp(base.sample_abnormal_drift_annual_pct)} a year versus {BENCH_LABEL[primary] ?? primary}) is a feature of the last five years, not a prediction; the abnormal column removes it.
        </p>
        <TableWrap>
          <table className="w-full min-w-[680px] border-collapse text-[12px]">
            <thead><tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted"><th className="py-1.5 pr-3 font-normal">Horizon</th><th className="px-2 text-right font-normal">5th</th><th className="px-2 text-right font-normal">Median</th><th className="px-2 text-right font-normal">95th</th><th className="px-2 text-right font-normal">Chance of a rise</th><th className="px-2 text-right font-normal">Abnormal 5th–95th, no drift</th></tr></thead>
            <tbody>{HORIZON_ORDER.filter(k => base.horizons[k]).map(k => { const h = base.horizons[k]; return (
              <tr key={k} className="border-t border-[#1a1a1a]"><th scope="row" className="py-1.5 pr-3 text-left font-normal text-sys-muted">{h.label}</th>
                <td className={`px-2 text-right font-mono ${tone(h.stock.p5)}`}>{fp(h.stock.p5)}</td><td className={`px-2 text-right font-mono ${tone(h.stock.median)}`}>{fp(h.stock.median)}</td><td className={`px-2 text-right font-mono ${tone(h.stock.p95)}`}>{fp(h.stock.p95)}</td>
                <td className="px-2 text-right font-mono">{Math.round(h.stock.prob_positive * 100)}%</td>
                <td className="px-2 text-right font-mono text-sys-muted">{fp(h.abnormal_no_drift.p5)} to {fp(h.abnormal_no_drift.p95)}</td></tr>) })}</tbody>
          </table>
        </TableWrap>
      </Section>

      <Section title="What moves the stock" kicker="Factor model (experimental)" id="factors">
        {!c.factors.available ? <Empty>{c.factors.error ?? 'Factor model unavailable.'}</Empty> : (
          <>
            <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">{c.factors.rationale} Regression on non-overlapping 20-trading-day windows, {c.factors.n} observations ({c.factors.sample_start} to {c.factors.sample_end}), R² {c.factors.r2?.toFixed(2)} (first half {c.factors.r2_first_half?.toFixed(2)}, second half {c.factors.r2_second_half?.toFixed(2)}).</p>
            <TableWrap><table className="w-full min-w-[620px] border-collapse text-[12px]">
              <thead><tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted"><th className="py-1.5 pr-3 font-normal">Factor</th><th className="px-2 text-right font-normal">Coefficient</th><th className="px-2 text-right font-normal">90% interval</th><th className="px-2 text-right font-normal">First / second half</th><th className="px-2 font-normal">Reading</th></tr></thead>
              <tbody>{c.factors.coefficients?.map(f => (
                <tr key={f.factor} className="border-t border-[#1a1a1a]"><th scope="row" className="py-1.5 pr-3 text-left font-normal text-sys-text">{f.label}</th>
                  <td className="px-2 text-right font-mono">{f.beta.toFixed(2)}</td><td className="px-2 text-right font-mono text-sys-muted">{f.ci90[0].toFixed(2)} to {f.ci90[1].toFixed(2)}</td>
                  <td className="px-2 text-right font-mono text-sys-muted">{f.first_half.toFixed(2)} / {f.second_half.toFixed(2)}</td>
                  <td className="px-2 text-sys-muted">{f.significant && f.stable_sign ? 'significant, stable' : f.significant ? 'significant, unstable sign' : 'not distinguishable from zero'}</td></tr>))}</tbody>
            </table></TableWrap>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[11px] text-sys-dim">{c.factors.limitations?.map(l => <li key={l}>{l}</li>)}</ul>
          </>
        )}
      </Section>

      {c.fundamentals && (
        <Section title="Medium and long-term drivers" kicker="From company disclosures" id="drivers">
          <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">Facts below come from the company&apos;s own reporting. The drivers are questions to track over one to three years, not predictions; no valuation model is built because no estimate data is held. One-year views elsewhere are conditional scenarios.</p>
          <ul className="mb-4 space-y-1 text-[13px]">{c.fundamentals.disclosed.map(d => <li key={d.fact}>{d.fact} <span className="text-sys-dim">(<ExtLink href={d.url}>{d.source}</ExtLink>, {d.as_of})</span></li>)}</ul>
          <div className="grid gap-3 md:grid-cols-2">{c.fundamentals.drivers.map(d => (
            <div key={d.name} className="rounded-md border border-sys-border bg-sys-surface p-3 text-[12px]">
              <div className="text-[13px] font-medium text-sys-text">{d.name}</div>
              <p className="mt-1 text-[#cfcabd]">{d.why}</p>
              <p className="mt-1 text-sys-muted"><span className="sys-label">Watch</span> {d.watch}</p>
              {d.not_collected.length > 0 && <p className="mt-1 text-sys-dim">Not collected here: {d.not_collected.join('; ')}.</p>}
            </div>))}</div>
        </Section>
      )}

      {bigcycle && (
        <Section title="Wider context" kicker="Big Cycle lens" id="bigcycle">
          <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">Five background forces, each with the numbers this project can measure and a separate interpretation for {c.ticker}. It is context for reading the news, not a score or a forecast.</p>
          <BigCyclePanel data={bigcycle} ticker={c.ticker} />
        </Section>
      )}

      <Section title="Forecast record" kicker="Tracking" id="record">
        <Card><p className="text-[13px] leading-relaxed text-sys-muted">{c.forecast_history.note}</p>
          <p className="mt-2 text-[13px]"><Link href="/coverage/validation" className="text-[#7db6f5] hover:underline">See the backtests</Link></p></Card>
        <div className="mt-4 max-w-md"><KV k="Primary benchmark" v={BENCH_LABEL[primary] ?? primary} /><KV k="Sector benchmark" v={BENCH_LABEL[c.benchmarks.sector] ?? c.benchmarks.sector} /><KV k="Next results date" v="Check investor relations (not verified)" /></div>
      </Section>
    </div>
  )
}
