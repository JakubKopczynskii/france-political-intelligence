'use client'

import Link from 'next/link'
import { useEffect, useMemo, useState } from 'react'
import { BASE_PATH } from '@/lib/api'
import type { NextNewsFile, NextNewsEntry, SituationItem, Ticker } from '@/lib/coverage/types'
import { Empty, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { COMPANY_NAME } from '@/components/coverage/format'
import { BacktestLinks } from '@/components/evolution/NextVisual'

const TICKERS: Ticker[] = ['NVDA', 'AAPL', 'MBG.DE']
export const pct = (p: number | null | undefined) => (p == null ? 'n/a' : `${Math.round(p * 100)}%`)
const dirTone = (d: string) => (d === 'bullish' ? 'good' : d === 'bearish' ? 'critical' : d === 'uncertain' ? 'warning' : 'neutral') as 'good' | 'critical' | 'warning' | 'neutral'

export function useNextNews() {
  const [d, setD] = useState<NextNewsFile | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    fetch(`${BASE_PATH}/data/coverage/next_news.json`).then(r => r.json()).then(setD).catch(() => setErr(true))
  }, [])
  return { d, err }
}

function Item({ s }: { s: SituationItem }) {
  return (
    <li className="rounded-md border border-sys-border bg-sys-surface p-2.5 text-[13px]">
      <div className="flex flex-wrap items-center gap-1.5">
        <Pill tone={dirTone(s.financial_direction)} title="Expected financial direction (not the tone of the wording)">{s.financial_direction}</Pill>
        <Pill title="Linguistic tone of the text">{s.sentiment} tone</Pill>
        {s.novelty && <Pill tone={s.novelty === 'repeat' ? 'warning' : 'info'}>{s.novelty}</Pill>}
        <Pill title="What kind of statement this is">{s.evidence_kind.replace(/_/g, ' ')}</Pill>
      </div>
      <Link href={`/coverage/story?id=${encodeURIComponent(s.id)}`} className="mt-1 block text-[#7db6f5] hover:underline">{s.title}</Link>
      <div className="mt-0.5 text-[11px] text-sys-dim">{s.publisher} · published {fmtDateTime(s.published_at)}{s.available_at ? ` · available ${fmtDateTime(s.available_at)}` : ''} · relevance {s.relevance} · confidence {s.classification_confidence}</div>
    </li>
  )
}

function Group({ title, items }: { title: string; items: SituationItem[] }) {
  return (
    <div>
      <h4 className="sys-label mb-1.5">{title}</h4>
      {items.length ? <ul className="space-y-2">{items.map(s => <Item key={s.id} s={s} />)}</ul> : <p className="text-[12px] text-sys-dim">Nothing in the current feed.</p>}
    </div>
  )
}

export function NextForStory({ entries }: { entries: NextNewsEntry[] }) {
  return (
    <div className="space-y-4">
      {entries.map(e => (
        <div key={e.ticker} className="rounded-md border border-sys-border bg-sys-surface p-3">
          <div className="flex flex-wrap items-center gap-2 text-[13px]"><b>{COMPANY_NAME[e.ticker]}</b>{e.trigger_label && <span className="text-sys-muted">after: {e.trigger_label}</span>}
            <Pill tone={e.status === 'estimated' ? 'info' : 'warning'}>{e.status === 'estimated' ? 'experimental estimate' : 'insufficient evidence'}</Pill></div>
          {e.status !== 'estimated' ? <p className="mt-1.5 text-[12px] text-sys-muted">{e.reason}</p> : (
            <>
              <TableWrap><table className="mt-2 w-full text-[12px]"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Development reported</th><th className="pr-3">Within</th><th className="pr-3">Probability</th><th>Evidence</th></tr></thead><tbody>
                {e.predictions.map(p => (
                  <tr key={p.id} className="border-t border-sys-border align-top">
                    <td className="py-1.5 pr-3"><Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${p.id}`}>{p.label}</Link></td>
                    <td className="pr-3 font-mono">{p.horizon}</td>
                    <td className="pr-3 font-mono">{pct(p.probability)}{p.interval_90 ? <span className="text-sys-dim"> ({pct(p.interval_90[0])}–{pct(p.interval_90[1])})</span> : null}</td>
                    <td className="text-sys-muted">{p.confidence}{p.linked ? ' · earlier forecast' : ''}</td>
                  </tr>))}
              </tbody></table></TableWrap>
              <p className="mt-2 text-[11px] text-sys-dim">{e.n_independent_triggers} independent earlier episodes{e.pooled ? ' pooled across companies' : ''}. Probabilities are the chance a development is reported, from historical frequency. Not advice, not a price forecast.</p>
            </>
          )}
        </div>
      ))}
    </div>
  )
}

function Situation({ d, t }: { d: NextNewsFile; t: Ticker }) {
  const s = d.situations[t]
  if (!s) return <Empty>No situation data.</Empty>
  const c = s.counts
  return (
    <div className="space-y-5">
      <div className="grid gap-2 text-[12px] md:grid-cols-4">
        <div className="rounded-md border border-sys-border p-2.5"><div className="sys-label">Stories now</div><div className="font-mono text-lg">{c.stories}</div><div className="text-sys-dim">{c.new} new · {c.repeats} repeats</div></div>
        <div className="rounded-md border border-sys-border p-2.5"><div className="sys-label">Financial direction</div>{Object.entries(c.financial_direction).map(([k, v]) => <div key={k}>{k}: <b>{v}</b></div>)}</div>
        <div className="rounded-md border border-sys-border p-2.5"><div className="sys-label">News volume</div><div>{s.news_volume.last_7d} vs {s.news_volume.previous_7d} the week before</div><div className="text-sys-dim">{s.news_volume.reading}</div></div>
        <div className="rounded-md border border-sys-border p-2.5"><div className="sys-label">Market volatility</div><div>{s.market.volatility.reading}</div><div className="text-sys-dim">Volume: {s.market.volume.status.replace(/_/g, ' ')}</div></div>
      </div>
      <p className="text-[11px] text-sys-dim">{s.news_volume.note}</p>
      <Group title="Most important developments" items={s.top_developments.slice(0, 3)} />
      <details className="rounded-md border border-sys-border p-3"><summary className="cursor-pointer text-[13px] text-[#7db6f5]">More: all developments, risks, opportunities, regulatory, competitors, supply chain</summary>
        <div className="mt-4 space-y-5">
          <Group title="All developments" items={s.top_developments.slice(3)} />
          <div className="grid gap-5 md:grid-cols-2"><Group title="Risks" items={s.risks} /><Group title="Opportunities" items={s.opportunities} /></div>
          <div className="grid gap-5 md:grid-cols-2"><Group title="Announcements" items={s.announcements} /><Group title="Regulatory and political" items={s.regulatory_political} /></div>
          <div className="grid gap-5 md:grid-cols-2"><Group title="Competitors" items={s.competitors} /><Group title="Supply chain" items={s.supply_chain} /></div>
        </div></details>
      <div className="rounded-md border border-sys-border p-3 text-[12px]"><div className="sys-label mb-1">Scheduled catalysts</div>{s.scheduled_catalysts.note}</div>
      {s.macro_geopolitical.length > 0 && <details className="text-[12px]"><summary className="cursor-pointer text-[#7db6f5]">Macro, geopolitics and Big Cycle context</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">{s.macro_geopolitical.map(m => <li key={m.id}><b>{m.label}</b>{m.interpretation ? `: ${m.interpretation}` : ''}</li>)}</ul></details>}
    </div>
  )
}

function Impact({ d, t }: { d: NextNewsFile; t: Ticker }) {
  const items = [...d.situations[t].top_developments]
  return (
    <div className="space-y-3">
      <p className="max-w-3xl text-[12px] text-sys-muted">Each story is classified separately for tone and for expected financial effect. Magnitude is relative to the company. Whether the market was surprised is not assessed because no consensus data is held.</p>
      <TableWrap><table className="w-full text-[12px]"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Story</th><th className="pr-3">Tone</th><th className="pr-3">Financial direction</th><th className="pr-3">Category</th><th>Confidence</th></tr></thead><tbody>
        {items.map(s => <tr key={s.id} className="border-t border-sys-border align-top"><td className="py-1.5 pr-3"><Link className="text-[#7db6f5] hover:underline" href={`/coverage/story?id=${encodeURIComponent(s.id)}`}>{s.title}</Link></td>
          <td className="pr-3">{s.sentiment}</td><td className="pr-3"><Pill tone={dirTone(s.financial_direction)}>{s.financial_direction}</Pill></td><td className="pr-3">{s.category ? d.taxonomy.categories[s.category]?.label : '—'}</td><td>{s.classification_confidence}</td></tr>)}
      </tbody></table></TableWrap>
    </div>
  )
}

function Next({ d, t }: { d: NextNewsFile; t: Ticker }) {
  const rows = d.track_record.predictions.filter(p => p.company === t && p.status === 'pending')
  return (
    <div className="space-y-3">
      <p className="max-w-3xl text-[12px] text-sys-muted">{d.caveat}</p>
      {rows.length === 0 ? <Empty>No open forecasts for this company. Either no story qualifies, or the catalogue holds too few independent precedents (fewer than 5) to say anything. Insufficient evidence is a valid result.</Empty> : (
        <TableWrap><table className="w-full text-[12px]"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Development</th><th className="pr-3">Horizon</th><th className="pr-3">Original probability</th><th className="pr-3">Expires</th><th>After story</th></tr></thead><tbody>
          {rows.map(r => <tr key={r.prediction_id} className="border-t border-sys-border align-top"><td className="py-1.5 pr-3"><Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${r.prediction_id}`}>{r.target_label}</Link></td>
            <td className="pr-3 font-mono">{r.horizon}</td><td className="pr-3 font-mono">{r.target === 'scenario_set' ? 'scenario set' : pct(r.original_probability)}</td><td className="pr-3">{fmtDateTime(r.forecast_expiry)}</td><td className="text-sys-muted">{r.trigger_title}</td></tr>)}
        </tbody></table></TableWrap>)}
    </div>
  )
}

const KIND_STYLE: Record<string, string> = { historical: 'border-[#7db6f5] bg-[#7db6f5]/10', current: 'border-[#e0b050] bg-[#e0b050]/10', model: 'border-dashed border-sys-dim', occurred: 'border-[#5fbf7f] bg-[#5fbf7f]/10' }

function EvolutionMap({ d, t }: { d: NextNewsFile; t: Ticker }) {
  const seqs = d.sequences.filter(s => s.tickers.includes(t)).slice(0, 8)
  const open = d.track_record.predictions.filter(p => p.company === t && p.status === 'pending' && p.target !== 'scenario_set').slice(0, 5)
  const done = d.track_record.predictions.filter(p => p.company === t && ['occurred', 'partially_occurred'].includes(p.status))
  const [sel, setSel] = useState<string | null>(null)
  const detail = useMemo(() => seqs.flatMap(s => s.steps).find(x => x.event_id === sel), [seqs, sel])
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 text-[11px]">
        <span className={`rounded-sm border px-1.5 py-0.5 ${KIND_STYLE.historical}`}>Confirmed historical</span>
        <span className={`rounded-sm border px-1.5 py-0.5 ${KIND_STYLE.current}`}>Current reported</span>
        <span className={`rounded-sm border px-1.5 py-0.5 ${KIND_STYLE.model}`}>Model-generated potential (not a fact)</span>
        <span className={`rounded-sm border px-1.5 py-0.5 ${KIND_STYLE.occurred}`}>Subsequently occurred</span>
      </div>
      {seqs.map(s => (
        <div key={s.group} className="overflow-x-auto"><div className="flex min-w-max items-stretch gap-1.5">
          {s.steps.map((x, i) => (
            <div key={x.event_id} className="flex items-center gap-1.5">
              {i > 0 && <span className="text-[10px] text-sys-dim">{x.gap_days}d →</span>}
              <button onClick={() => setSel(x.event_id)} className={`max-w-[200px] rounded-md border p-2 text-left text-[11px] ${KIND_STYLE.historical}`}>
                <div className="font-mono text-sys-dim">{x.date}</div><div>{d.taxonomy.categories[x.category]?.label}</div></button>
            </div>))}
        </div></div>))}
      {detail && <div className="rounded-md border border-sys-border p-3 text-[12px]"><b>{detail.title}</b><div className="text-sys-dim">{detail.date} · evidence {detail.evidence_quality} · {d.taxonomy.categories[detail.category]?.label}</div>
        <Link className="text-[#7db6f5] hover:underline" href={`/coverage/${t === 'MBG.DE' ? 'mbg' : t.toLowerCase()}`}>See the company page and its verified events</Link></div>}
      {(open.length > 0 || done.length > 0) && (
        <div className="flex flex-wrap gap-2">
          {done.map(p => <Link key={p.prediction_id} href={`/news-evolution/prediction?id=${p.prediction_id}`} className={`rounded-md border p-2 text-[11px] ${KIND_STYLE.occurred}`}>{p.target_label} ✓ occurred</Link>)}
          {open.map(p => <Link key={p.prediction_id} href={`/news-evolution/prediction?id=${p.prediction_id}`} className={`rounded-md border p-2 text-[11px] ${KIND_STYLE.model}`}>{p.target_label}<br />{pct(p.original_probability)} · {p.horizon} · model</Link>)}
        </div>)}
      <p className="text-[11px] text-sys-dim">{seqs[0]?.data_quality.note}</p>
    </div>
  )
}

export function TrackRecord({ d, company }: { d: NextNewsFile; company?: Ticker }) {
  const tr = d.track_record
  const rows = tr.predictions.filter(p => !company || p.company === company)
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 text-[12px]">{Object.entries(tr.counts).map(([k, v]) => <Pill key={k} tone={k === 'pending' ? 'info' : 'neutral'}>{k.replace(/_/g, ' ')}: {v}</Pill>)}
        <Pill tone="warning">{tr.label.replace(/_/g, ' ')}</Pill></div>
      <p className="max-w-3xl text-[12px] text-sys-muted">{tr.reading}</p>
      {tr.binary && <p className="text-[12px]">Scored: {tr.binary.n} · Brier {tr.binary.brier_original} (baseline {tr.binary.brier_unconditional_baseline ?? 'n/a'}) · observed frequency {pct(tr.binary.observed_frequency)}</p>}
      {rows.length === 0 ? <Empty>No forecasts recorded yet. They appear here from the moment they are created and are never removed.</Empty> : (
        <TableWrap><table className="w-full text-[12px]"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Created</th><th className="pr-3">Company</th><th className="pr-3">Development</th><th className="pr-3">Original</th><th className="pr-3">Latest</th><th>Status</th></tr></thead><tbody>
          {rows.map(r => <tr key={r.prediction_id} className="border-t border-sys-border"><td className="py-1.5 pr-3">{fmtDateTime(r.created_at)}</td><td className="pr-3">{r.company}</td>
            <td className="pr-3"><Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${r.prediction_id}`}>{r.target_label}</Link> <span className="text-sys-dim">{r.horizon}</span></td>
            <td className="pr-3 font-mono">{r.target === 'scenario_set' ? '—' : pct(r.original_probability)}</td><td className="pr-3 font-mono">{r.target === 'scenario_set' ? '—' : pct(r.latest_probability)}</td>
            <td>{r.status.replace(/_/g, ' ')}{r.needs_review ? ' · needs review' : ''}</td></tr>)}
        </tbody></table></TableWrap>)}
    </div>
  )
}

function Validation({ d }: { d: NextNewsFile }) {
  const b = d.backtest
  if (b.status !== 'run') return <Empty>{b.reading ?? 'Backtest not available.'}</Empty>
  return (
    <div className="space-y-3 text-[12px]">
      <div className="flex flex-wrap gap-2"><Pill tone="warning">{b.label.replace(/_/g, ' ')}</Pill><Pill>backtest, not live</Pill><Pill>{d.model_version}</Pill></div>
      <p className="max-w-3xl text-sys-muted">{b.method} {b.n_forecasts} forecasts from only {b.independent_trigger_clusters} independent trigger clusters ({b.trigger_period?.join(' to ')}). This is too few to claim skill.</p>
      <TableWrap><table className="w-full"><thead><tr className="text-left text-sys-dim"><th className="py-1 pr-3">Measure (lower is better)</th><th>Value</th></tr></thead><tbody>
        <tr className="border-t border-sys-border"><td className="py-1 pr-3">Model Brier score</td><td className="font-mono">{b.model?.brier}</td></tr>
        <tr className="border-t border-sys-border"><td className="py-1 pr-3">Baseline: any-trigger frequency</td><td className="font-mono">{b.baselines?.unconditional_any_trigger.brier}</td></tr>
        <tr className="border-t border-sys-border"><td className="py-1 pr-3">Baseline: constant sample rate</td><td className="font-mono">{b.baselines?.constant_sample_rate.brier}</td></tr>
        <tr className="border-t border-sys-border"><td className="py-1 pr-3">Model minus baseline (clustered 90% interval)</td><td className="font-mono">{b.model_minus_unconditional_brier ? `${b.model_minus_unconditional_brier.mean} [${b.model_minus_unconditional_brier.ci90.join(', ')}]` : 'n/a'}</td></tr>
        <tr className="border-t border-sys-border"><td className="py-1 pr-3">Calibration error / mean predicted vs observed</td><td className="font-mono">{b.calibration_error} / {pct(b.mean_predicted)} vs {pct(b.observed_frequency)}</td></tr>
      </tbody></table></TableWrap>
      <div><div className="sys-label mb-1">Reliability (predicted vs observed)</div>
        <TableWrap><table className="w-full"><thead><tr className="text-left text-sys-dim"><th>Bin</th><th>n</th><th>Predicted</th><th>Observed</th></tr></thead><tbody>
          {b.calibration?.map(c => <tr key={c.bin} className="border-t border-sys-border"><td className="py-1">{c.bin}</td><td>{c.n}</td><td>{pct(c.mean_predicted)}</td><td>{pct(c.observed_frequency)}</td></tr>)}</tbody></table></TableWrap></div>
      <ul className="list-disc space-y-1 pl-5 text-sys-muted">{b.limitations?.map(l => <li key={l}>{l}</li>)}</ul>
      <p><b>Promotion:</b> {b.promotion?.status}. {b.promotion?.requirements}</p>
    </div>
  )
}

function Strip({ d, t }: { d: NextNewsFile; t: Ticker }) {
  const b = d.briefs?.[t]
  if (!b) return null
  const open = d.track_record.predictions.filter(p => p.company === t && p.status === 'pending')
  const top = open.filter(p => p.target !== 'scenario_set').sort((x, y) => (y.original_probability ?? 0) - (x.original_probability ?? 0))[0]
  const bt = d.backtest
  const cell = (k: string, v: React.ReactNode, sub?: string) => <div className="rounded-md border border-sys-border bg-sys-surface p-2.5"><div className="sys-label">{k}</div><div className="text-[14px]">{v}</div>{sub && <div className="text-[11px] text-sys-dim">{sub}</div>}</div>
  return (
    <div className="mb-6 grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">
      {cell('News tone', b.tone.label.replace(/_/g, ' '))}
      {cell('Financial tilt', b.financial_tilt.label.replace(/_/g, ' '), `${b.financial_tilt.stories_counted} stories`)}
      {cell('News activity', `${b.news_flow.last_7d} in 7 days`, `previous week ${b.news_flow.previous_7d}`)}
      {cell('Open predictions', open.length)}
      {cell('Most likely next', top ? <Link className="text-[#7db6f5] hover:underline" href={`/news-evolution/prediction?id=${top.prediction_id}`}>{top.target_label} · {pct(top.original_probability)}</Link> : 'none supported')}
      {cell('Model evidence', <Link className="text-[#7db6f5] hover:underline" href="/news-evolution/backtest">{bt.label.replace(/_/g, ' ')}</Link>, `${bt.independent_trigger_clusters ?? 0} independent clusters`)}
    </div>
  )
}

export function NewsEvolutionView() {
  const { d, err } = useNextNews()
  const [t, setT] = useState<Ticker>('NVDA')
  if (err) return <Empty>News Evolution data failed to load.</Empty>
  if (!d) return <Empty>Loading…</Empty>
  if (!d.situations) return <Empty>News Evolution data has not been built yet. Run <code>python -m meridian.publish</code>.</Empty>
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Company">
        {TICKERS.map(x => <button key={x} role="tab" aria-selected={x === t} onClick={() => setT(x)} className={`rounded-md border px-3 py-1.5 text-[13px] ${x === t ? 'border-[#7db6f5] bg-[#7db6f5]/10 text-sys-text' : 'border-sys-border text-sys-muted'}`}>{COMPANY_NAME[x]}</button>)}
      </div>
      <Strip d={d} t={t} />
      <Section title="A · Current situation" kicker={`${COMPANY_NAME[t]} · as of ${fmtDateTime(d.situations[t].as_of)}`}><Situation d={d} t={t} /></Section>
      <Section title="B · News impact" kicker="Tone is not financial effect"><Impact d={d} t={t} /></Section>
      <Section title="C · What happens next?" kicker="Open forecasts"><Next d={d} t={t} /></Section>
      <Section title="D · News evolution map" kicker="Click a step to read the record"><EvolutionMap d={d} t={t} /></Section>
      <Section title="E · Prediction track record" kicker="Append-only ledger" id="track"><TrackRecord d={d} company={t} /></Section>
      <Section title="F · Model validation" kicker="What can and cannot be claimed" id="validation" right={<Link href="/news-evolution/backtest" className="text-[#7db6f5] hover:underline">Full backtest →</Link>}><Validation d={d} /><BacktestLinks /></Section>
    </>
  )
}
