'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { BASE_PATH } from '@/lib/api'
import type { Analogue, CompaniesFile, CoverageEvent, CoverageStory, EventsFile, StoriesFile, Ticker } from '@/lib/coverage/types'
import { Empty, ExtLink, KV, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { BENCH_LABEL, COMPANY_NAME, fp, tone } from '@/components/coverage/format'
import { EventChart } from '@/components/coverage/EventChart'
import { ReturnTable } from '@/components/coverage/ReturnTable'
import { ImpactDashboard } from '@/components/coverage/ImpactDashboard'
import { ScenarioTree } from '@/components/coverage/ScenarioTree'
import { Credit, Picture } from '@/components/coverage/Picture'
import { BigCycleLoader } from '@/components/coverage/BigCycle'
import { NextForStory } from '@/components/evolution/NewsEvolution'

type Bundle = { stories: StoriesFile; events: EventsFile; companies: CompaniesFile }

function useBundle() {
  const [b, setB] = useState<Bundle | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    const get = (f: string) => fetch(`${BASE_PATH}/data/coverage/${f}.json`).then(r => r.json())
    Promise.all([get('stories'), get('events'), get('companies')]).then(([stories, events, companies]) => setB({ stories, events, companies })).catch(() => setErr(true))
  }, [])
  return { b, err }
}

function Comparison({ story, a, ev, primary, regimeNow }: { story: CoverageStory; a: Analogue; ev: CoverageEvent; primary: string; regimeNow: StoriesFile['regime_now'] }) {
  const obs = ev.observations.find(o => o.ticker === a.company)
  const w = obs?.windows
  const rows: [string, string, string][] = [
    ['Economic mechanism', story.entities.channels.map(c => c.label).join(', ') || '—', obs ? obs.channels.join(', ').replace(/_/g, ' ') : '—'],
    ['Company exposure', COMPANY_NAME[a.for_company], `${COMPANY_NAME[a.company]}${a.company === a.for_company ? '' : ' (peer)'}`],
    ['Interest rates (US 10-year)', regimeNow.us_10y_pct != null ? `${regimeNow.us_10y_pct.toFixed(1)}%` : '—', obs?.regime.us_10y_pct != null ? `${obs.regime.us_10y_pct.toFixed(1)}%` : '—'],
    ['Market volatility (VIX)', regimeNow.vix != null ? regimeNow.vix.toFixed(0) : '—', obs?.regime.vix != null ? obs.regime.vix.toFixed(0) : '—'],
    ['S&P 500, previous year', fp(regimeNow.spx_1y_pct), fp(obs?.regime.spx_1y_pct)],
    ['Market expectations', 'Not assessed (no consensus data)', ev.context.anticipated === 'yes' ? 'Partly anticipated' : ev.context.anticipated === 'no' ? 'Not anticipated' : 'Unknown'],
    ['Actual stock response', 'Developing: see “since publication” above', w?.d0 ? `${fp(w.d0.stock)} on the event day (${fp(w.d0.abnormal[primary])} abnormal)` : '—'],
    ['5-day / 30-day outcome', 'Unknown', w ? `${fp(w.t5?.stock)} / ${fp(w.c30?.stock)}` : '—'],
    ['Long-term outcome (365 days)', 'Unknown', w?.c365 ? `${fp(w.c365.stock)} (${fp(w.c365.abnormal[primary])} abnormal)` : 'Not available'],
  ]
  return (
    <TableWrap>
      <table className="w-full min-w-[560px] border-collapse text-[13px]">
        <caption className="sr-only">Current event compared with {a.title}</caption>
        <thead><tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted"><th scope="col" className="py-1.5 pr-3 font-normal">Dimension</th><th scope="col" className="px-2 font-normal">Current event</th><th scope="col" className="px-2 font-normal">Precedent</th></tr></thead>
        <tbody>{rows.map(([k, now, then]) => (
          <tr key={k} className="border-t border-[#1a1a1a] align-top"><th scope="row" className="py-1.5 pr-3 text-left font-normal text-sys-muted">{k}</th><td className="px-2 py-1.5">{now}</td><td className="px-2 py-1.5">{then}</td></tr>
        ))}</tbody>
      </table>
    </TableWrap>
  )
}

const JUMP: [string, string][] = [['news', 'News'], ['mechanism', 'Why'], ['impact', 'Stock impact'], ['history', 'History'], ['future', 'What next'], ['watch', 'Watch'], ['methods', 'Method']]

function Glance({ story, b }: { story: CoverageStory; b: Bundle }) {
  const lines: { k: string; v: string }[] = []
  lines.push({ k: 'Linked to', v: `${story.relevance.map(r => COMPANY_NAME[r.ticker]).join(' and ')} through ${story.entities.channels.slice(0, 2).map(c => c.label).join(' and ') || 'its coverage'}.` })
  const a = story.analogues[0]
  if (a) {
    const ev = b.events.events.find(e => e.id === a.event_id)
    const o = ev?.observations.find(x => x.ticker === a.company)
    const pb = b.companies.companies[a.company].benchmarks.primary
    const d0 = o?.windows.d0, c30 = o?.windows.c30
    lines.push({ k: 'Closest precedent', v: `${a.title} (${a.date}, ${a.similarity.strength} match). ${COMPANY_NAME[a.company]} moved ${fp(d0?.stock)} on the day (${fp(d0?.abnormal[pb])} beyond the market)${c30 ? ` and ${fp(c30.stock)} over 30 days` : ''}.` })
  } else {
    lines.push({ k: 'Closest precedent', v: 'None reliable in the verified event library.' })
  }
  const im = story.relevance.map(r => b.stories.impacts[story.impact_keys[r.ticker]]?.adverse).find(Boolean)
  if (im) lines.push({ k: 'What the evidence supports', v: im.tier === 'B' ? 'Enough comparable events for a reference-class estimate (Tier B).' : `Only ${Math.max(im.events_own, im.events_pooled)} comparable earlier event${Math.max(im.events_own, im.events_pooled) === 1 ? '' : 's'}, so history is shown but no forecast is made. The normal range of the stock is shown for context.` })
  const rs = Object.entries(story.reaction_so_far).find(([, r]) => r)
  if (rs && rs[1]) lines.push({ k: 'Since publication', v: `${rs[0]} ${fp(rs[1].stock_pct)} versus ${BENCH_LABEL[rs[1].benchmark] ?? rs[1].benchmark} ${fp(rs[1].benchmark_pct)} (to ${rs[1].until}).` })
  return (
    <div className="mb-8 rounded-md border border-sys-border bg-sys-surface p-4 md:p-5">
      <div className="sys-label mb-2">At a glance</div>
      <dl className="space-y-2 text-[14px] leading-relaxed">
        {lines.map(l => (<div key={l.k} className="grid gap-x-4 md:grid-cols-[170px_1fr]"><dt className="text-sys-muted">{l.k}</dt><dd className="text-[#e6e1d3]">{l.v}</dd></div>))}
      </dl>
    </div>
  )
}

function StoryPage() {
  const id = useSearchParams().get('id')
  const { b, err } = useBundle()
  const story = b?.stories.stories.find(s => s.id === id)
  useEffect(() => { if (story) document.title = story.title }, [story])

  if (err) return <div className="mx-auto max-w-[980px] px-4 py-10"><Empty>The coverage data could not be loaded.</Empty></div>
  if (!b) return <div className="mx-auto max-w-[980px] px-4 py-10 text-sys-muted">Loading…</div>
  if (!story) return <div className="mx-auto max-w-[980px] px-4 py-10"><Link href="/coverage" className="text-[12px] text-sys-muted hover:text-sys-text">← Coverage</Link><p className="mt-6 text-sys-muted">That story is no longer in the current news window.</p></div>

  const events = Object.fromEntries(b.events.events.map(e => [e.id, e]))
  const companies = b.companies.companies
  const tickers = story.relevance.map(r => r.ticker)
  const primary = (t: Ticker) => companies[t].benchmarks.primary

  return (
    <div className="mx-auto max-w-[980px] px-4 pb-20 pt-6 md:px-6 md:pt-8">
      <Link href="/coverage" className="text-[12px] text-sys-muted hover:text-sys-text">← Coverage</Link>

      <header className="mb-6 mt-3">
        {story.image && (
          <figure className="mb-5">
            <Picture image={story.image} priority className="h-[180px] w-full rounded-md md:h-[300px]" />
            <Credit image={story.image} />
          </figure>
        )}
        <div className="sys-label mb-2">{story.publisher} · published {fmtDateTime(story.published_at)}</div>
        <h1 className="font-serif text-[28px] font-medium leading-tight text-[#f5f1e8] md:text-[38px]">{story.title}</h1>
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          {tickers.map(t => <Link key={t} href={`/coverage/${t === 'MBG.DE' ? 'mbg' : t.toLowerCase()}`}><Pill tone="strong">{t}</Pill></Link>)}
          <Pill tone="strong">Importance {story.importance.score}</Pill>
          <Pill tone={story.source_kind === 'official' ? 'good' : 'neutral'}>{story.verification.status}</Pill>
        </div>
      </header>

      <Glance story={story} b={b} />
      <nav aria-label="On this page" className="sticky top-[52px] z-20 -mx-4 mb-8 flex gap-1 overflow-x-auto border-b border-sys-border bg-sys-bg/95 px-4 py-2 backdrop-blur md:top-[56px] md:mx-0 md:px-0">
        {JUMP.map(([id, label]) => <a key={id} href={`#${id}`} className="shrink-0 rounded-sm px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider text-sys-muted hover:bg-sys-elevated hover:text-sys-text">{label}</a>)}
      </nav>

      <Section title="A. The news" kicker="Facts first" id="news">
        <div className="grid gap-6 md:grid-cols-[1fr_280px]">
          <div className="space-y-3 text-[14px] leading-[1.7] text-[#d4d4d4]">
            {story.summary && <p><span className="text-sys-muted">Official summary: </span>{story.summary}</p>}
            {story.ai_summary && <p><span className="text-sys-muted">AI summary (local model, check the source): </span>{story.ai_summary}</p>}
            {story.why_it_matters && <p><span className="text-sys-muted">Why it may matter: </span>{story.why_it_matters}</p>}
            {!story.summary && !story.ai_summary && <p className="text-sys-muted">Only the headline and link are available for this source.</p>}
            <p><ExtLink href={story.url}>Read the original at {story.publisher}</ExtLink></p>
            <div>
              <div className="sys-label mb-1">Confirmed and uncertain</div>
              <ul className="list-disc space-y-1 pl-5 text-[13px]">
                <li>Confirmed: this headline was published by {story.publisher} at the time shown ({story.source_quality === 'official' ? 'an official source' : 'a news publisher'}).</li>
                <li>Uncertain: the size, timing and direction of any effect on the companies. A headline cannot establish them.</li>
                <li>{story.event_time_note}</li>
              </ul>
            </div>
            {story.verification.also_reported_by.length > 0 && (
              <p className="text-[13px] text-sys-muted">Also reported by: {story.verification.also_reported_by.map(p => p.publisher).join(', ')}. {story.verification.note}</p>
            )}
          </div>
          <aside className="text-[13px]">
            <KV k="Source quality" v={story.source_quality} />
            <KV k="Verification" v={story.verification.status} />
            <KV k="Regions" v={story.regions.join(', ') || '—'} />
            <KV k="Categories" v={story.categories.join(', ') || '—'} />
            <p className="mt-2 text-[11px] leading-relaxed text-sys-dim">{story.provenance}</p>
          </aside>
        </div>
      </Section>

      <Section title="B. Economic mechanism" kicker="Why these companies" id="mechanism">
        <div className="space-y-4">
          {story.relevance.map(r => {
            const c = companies[r.ticker]
            return (
              <div key={r.ticker} className="rounded-md border border-sys-border bg-sys-surface p-4">
                <h3 className="mb-2 text-[15px] font-medium">{COMPANY_NAME[r.ticker]} <span className="font-mono text-[12px] text-sys-muted">{r.ticker}</span> <span className="ml-2 text-[12px] font-normal text-sys-muted">relevance {Math.round(r.score * 100)} / 100</span></h3>
                <ul className="mb-3 list-disc space-y-1 pl-5 text-[13px] leading-relaxed text-[#d4d4d4]">{r.reasons.map(x => <li key={x}>{x}</li>)}</ul>
                {r.channels.map(ch => {
                  const x = c.exposures.find(e => e.channel === ch)
                  if (!x) return null
                  return (
                    <details key={ch} className="mb-1.5 rounded-sm border border-[#1f1f1f] px-3 py-2 text-[13px]">
                      <summary className="cursor-pointer text-sys-text">Evidence for and against: {x.channel_label}</summary>
                      <div className="mt-2 space-y-2 leading-relaxed">
                        {x.evidence.length ? <ul className="list-disc space-y-1 pl-5">{x.evidence.map(e => <li key={e.fact}>{e.fact} <ExtLink href={e.url}>source</ExtLink> <span className="text-sys-dim">({e.as_of}; {e.status.replace('_', ' ')})</span></li>)}</ul> : <p className="text-sys-muted">No sourced figures yet: this exposure is a stated mechanism only.</p>}
                        {x.evidence_against.length > 0 && <p><span className="text-sys-muted">Against: </span>{x.evidence_against.join(' ')}</p>}
                        {x.missing.length > 0 && <p><span className="text-sys-muted">Missing: </span>{x.missing.join(' ')}</p>}
                        <p className="text-sys-muted">Confidence in this exposure: {x.confidence}.</p>
                      </div>
                    </details>
                  )
                })}
              </div>
            )
          })}
        </div>
        <details className="mt-3 text-[13px]">
          <summary className="cursor-pointer text-sys-muted">How the importance score {story.importance.score} is built</summary>
          <TableWrap><table className="mt-2 w-full min-w-[480px] text-[12px]"><tbody>{story.importance.parts.map(p => (
            <tr key={p.name} className="border-t border-[#1a1a1a]"><td className="py-1 pr-3 text-sys-muted">{p.name.replace(/_/g, ' ')}</td><td className="px-2 font-mono">{p.value.toFixed(2)} × {p.weight}</td><td className="px-2 text-sys-dim">{p.note}</td></tr>
          ))}</tbody></table></TableWrap>
          <p className="mt-1 text-[11px] text-sys-dim">Not assessed: {story.importance.not_assessed.join('; ')}.</p>
        </details>
      </Section>

      <Section title="C. Stock impact" kicker="What the evidence supports" id="impact">
        {Object.values(story.reaction_so_far).some(Boolean) && (
          <div className="mb-4 rounded-md border border-[#338ced]/30 bg-[#338ced]/[0.05] px-4 py-3 text-[13px] leading-relaxed">
            <span className="sys-label">Observed since publication</span>
            {Object.entries(story.reaction_so_far).map(([t, r]) => r && (
              <p key={t} className="mt-1">{t}: <span className={`font-mono ${tone(r.stock_pct)}`}>{fp(r.stock_pct)}</span> vs {BENCH_LABEL[r.benchmark] ?? r.benchmark} <span className={`font-mono ${tone(r.benchmark_pct)}`}>{fp(r.benchmark_pct)}</span> (excess <span className={`font-mono ${tone(r.excess_pct)}`}>{fp(r.excess_pct)}</span>), {r.since} to {r.until}.</p>
            ))}
            <p className="mt-1 text-[11px] text-sys-dim">Observed to the last available close. It includes everything else that moved the stock, so it is not the effect of this story.</p>
          </div>
        )}
        <div className="space-y-4">
          {tickers.map(t => {
            const impact = b.stories.impacts[story.impact_keys[t]]
            const hint = companies[t].exposures.find(e => story.relevance.find(r => r.ticker === t)?.channels.includes(e.channel))?.direction_hint
            return impact ? <ImpactDashboard key={t} ticker={t} impact={impact} hint={hint} /> : null
          })}
        </div>
        <details className="mt-3 text-[13px]">
          <summary className="cursor-pointer text-sys-muted">How each horizon is produced</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed text-sys-muted">
            <li><span className="text-sys-text">Next day to 7 days:</span> earlier events at the same window (event study), updated with a Bayesian prior when there are at least 3.</li>
            <li><span className="text-sys-text">14 to 90 days:</span> the same windows of earlier events. Never extrapolated from the one-day reaction.</li>
            <li><span className="text-sys-text">180 to 365 days:</span> only the normal range of the stock. A one-year view from one headline would be false precision.</li>
          </ul>
        </details>
      </Section>

      <Section title="D. Historical echoes" kicker="Closest verified precedents" id="history">
        {story.analogues.length === 0 ? <Empty>{story.analogue_note}</Empty> : (
          <div className="space-y-6">
            {story.analogues.map(a => {
              const ev = events[a.event_id]
              const obs = ev?.observations.find(o => o.ticker === a.company)
              const key = `${a.event_id}|${a.company}`
              return (
                <article key={key} className="rounded-md border border-sys-border bg-sys-surface p-4">
                  <div className="mb-1 flex flex-wrap items-center gap-1.5">
                    <Pill tone={a.similarity.strength === 'strong' ? 'strong' : 'neutral'}>{a.similarity.strength} match · {Math.round(a.similarity.score * 100)}</Pill>
                    <Pill>{a.date}</Pill><Pill>{COMPANY_NAME[a.company]}</Pill><Pill tone={a.direction === 'adverse' ? 'warning' : 'good'}>{a.direction}</Pill>
                  </div>
                  <h3 className="font-serif text-[19px] font-medium text-[#f5f1e8]">{a.title}</h3>
                  <p className="mt-1 text-[13px] leading-relaxed text-[#cfcabd]">{a.summary}</p>
                  <div className="mt-3 grid gap-4 md:grid-cols-2">
                    <div><div className="sys-label mb-1">Similarities</div><ul className="list-disc space-y-1 pl-5 text-[13px]">{a.similarities.map(x => <li key={x}>{x}</li>)}</ul></div>
                    <div><div className="sys-label mb-1">Differences</div><ul className="list-disc space-y-1 pl-5 text-[13px]">{a.differences.length ? a.differences.map(x => <li key={x}>{x}</li>) : <li>No structural difference identified; market conditions still differ.</li>}</ul></div>
                  </div>
                  <div className="mt-3"><div className="sys-label mb-1">Why the comparison could fail</div><ul className="list-disc space-y-1 pl-5 text-[13px] text-sys-muted">{a.may_fail.map(x => <li key={x}>{x}</li>)}</ul></div>
                  {obs && ev && (
                    <div className="mt-4 space-y-4">
                      <div className="sys-label">Actual market reaction (observed)</div>
                      <ReturnTable obs={obs} primary={primary(a.company)} sector={companies[a.company].benchmarks.sector} />
                      <EventChart obs={obs} primary={primary(a.company)} />
                      <details className="text-[13px]"><summary className="cursor-pointer text-sys-muted">Side by side with today</summary>
                        <div className="mt-2"><Comparison story={story} a={a} ev={ev} primary={primary(a.company)} regimeNow={b.stories.regime_now} /></div>
                        <p className="mt-2 text-[12px] text-sys-dim">{a.similarity.method}. A previous event is context, not a guarantee of repetition.</p>
                        {a.similarity.weights_used && (
                          <div className="mt-2 text-[12px] text-sys-muted">
                            <div className="sys-label mb-1">How this match was scored</div>
                            <ul className="space-y-0.5">{Object.entries(a.similarity.parts).map(([k, v]) => <li key={k}>{k}: <span className="font-mono">{v == null ? 'not measurable' : v.toFixed(2)}</span>{a.similarity.weights_used?.[k] != null && <span className="text-sys-dim"> (weight {Math.round(a.similarity.weights_used[k] * 100)}%)</span>}</li>)}</ul>
                            {a.similarity.sensitivity && <p className="mt-1">Rank under alternative weights: {Object.entries(a.similarity.sensitivity.ranks).map(([k, v]) => `${k.replace(/_/g, ' ')} #${v}`).join(', ')}. {a.similarity.sensitivity.stable_under_alternative_weights ? 'Stable.' : 'Not stable: the ranking depends on the weights.'}</p>}
                            <p className="mt-1 text-sys-dim">A heuristic index of similarity, not a probability and not statistically calibrated.</p>
                          </div>
                        )}
                      </details>
                      <p className="text-[12px] text-sys-muted">Sources: {a.sources.map((s, i) => <span key={s.url}>{i > 0 && ' · '}<ExtLink href={s.url}>{s.publisher}</ExtLink></span>)}</p>
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        )}
      </Section>

      {story.next_news && story.next_news.length > 0 && (
        <Section title="What might be reported next" kicker="Experimental · historical frequency" id="next">
          {story.classification && <p className="mb-3 text-[12px] text-sys-muted">Classified as: {story.classification.companies.map(c => `${c.ticker}: ${c.category_label ?? 'no category'}, expected direction ${c.financial_direction}, ${c.classification_confidence} confidence`).join('; ')}. Tone: {story.classification.linguistic_sentiment.label}. {story.classification.market_surprise.note}</p>}
          <NextForStory entries={story.next_news} />
          <p className="mt-3 text-[12px]"><Link href="/news-evolution" className="text-[#7db6f5] hover:underline">All forecasts and the public track record</Link></p>
        </Section>
      )}

      {story.bigcycle_dimensions && story.bigcycle_dimensions.length > 0 && (
        <Section title="Wider context" kicker="Big Cycle lens">
          <BigCycleLoader ticker={story.relevance[0].ticker} only={story.bigcycle_dimensions} />
        </Section>
      )}

      <Section title="E. What the market had already priced in" kicker="Anticipation">
        <p className="max-w-3xl text-[13px] leading-relaxed text-sys-muted">
          Meridian has no consensus estimates or options data, so it cannot say whether this news was expected. Where a precedent was partly anticipated that is stated in its context.
          The “observed since publication” box above shows what the stock has actually done, which is the only market evidence available.
        </p>
      </Section>

      <Section title="F. Future unfolding" kicker="Scenarios, not forecasts" id="future">
        {story.scenario_channels.length === 0 ? <Empty>No scenario template exists for this kind of story yet.</Empty> : (
          <div className="space-y-4">{story.scenario_channels.slice(0, 2).map(c => <ScenarioTree key={c} label={b.stories.channels[c].label} tpl={b.stories.scenarios[c]} />)}</div>
        )}
      </Section>

      <Section title="G. What to watch next" kicker="Official sources" id="watch">
        <ul className="space-y-1.5 text-[13px]">
          {story.scenario_channels.flatMap(c => b.stories.scenarios[c].watch).filter((w, i, a) => a.findIndex(x => x.item === w.item) === i).map(w => (
            <li key={w.item}><Pill tone={w.type === 'scheduled' ? 'info' : 'neutral'}>{w.type}</Pill> {w.source ? <ExtLink href={w.source}>{w.item}</ExtLink> : w.item}</li>
          ))}
          {story.scenario_channels.length === 0 && <li className="text-sys-muted">No watch list for this kind of story yet.</li>}
        </ul>
        <p className="mt-2 text-[11px] text-sys-dim">No dates are shown because none have been verified.</p>
      </Section>

      <Section title="H. Methodology" kicker="Sources and limits" id="methods">
        <div className="grid gap-6 md:grid-cols-2 text-[13px]">
          <div>
            <KV k="Collected" v={fmtDateTime(b.stories.generated_at)} />
            <KV k="Event library" v={`${b.events.events.length} verified events`} />
            <KV k="Reference classes" v="Tier B needs ≥ 8 independent events" />
            <KV k="Price data" v="Yahoo adjusted closes (unofficial)" />
          </div>
          <p className="leading-relaxed text-sys-muted">The relevance, similarity, tiers and returns are computed in code from sourced data; no language model sets them. The only AI text on this page is the one-line summary, labelled. See <Link href="/coverage/validation" className="text-[#7db6f5] hover:underline">validation and methods</Link>, including backtests and where the models do not beat simple baselines.</p>
        </div>
        <p className="mt-4 text-[12px] text-sys-dim">{b.stories.disclaimer}</p>
      </Section>
    </div>
  )
}

export default function Page() {
  return <Suspense fallback={null}><StoryPage /></Suspense>
}
