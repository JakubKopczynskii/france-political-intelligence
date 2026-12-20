'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState, type ReactNode } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { BASE_PATH } from '@/lib/api'
import type { CompanyBriefData, NextNewsFile, StoriesFile, Ticker } from '@/lib/coverage/types'
import { Empty, Pill, Section } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { COMPANY_NAME, TICKERS, TICKER_SLUG, fp } from '@/components/coverage/format'
import { BacktestLinks, NextPanel } from '@/components/evolution/NextVisual'

const DIR_LABEL: Record<string, string> = { bullish: 'Bullish', bearish: 'Bearish', mixed: 'Mixed', uncertain: 'Uncertain', neutral: 'Neutral', insufficient_evidence: 'Insufficient evidence' }
const TONE_LABEL: Record<string, string> = { positive: 'Positive', negative: 'Negative', mixed: 'Mixed', neutral: 'Neutral', insufficient_evidence: 'Insufficient evidence' }
const dirTone = (d: string) => (d === 'bullish' ? 'good' : d === 'bearish' ? 'critical' : d === 'mixed' || d === 'uncertain' ? 'warning' : 'neutral') as 'good' | 'critical' | 'warning' | 'neutral'

function Stack({ parts }: { parts: { label: string; n: number; cls: string }[] }) {
  const total = parts.reduce((a, p) => a + p.n, 0)
  if (!total) return null
  return (
    <div>
      <div className="flex h-2 overflow-hidden rounded-sm bg-sys-elevated" role="img" aria-label={parts.map(p => `${p.label} ${p.n}`).join(', ')}>
        {parts.filter(p => p.n).map(p => <div key={p.label} className={p.cls} style={{ width: `${(p.n / total) * 100}%` }} />)}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-sys-dim">{parts.filter(p => p.n).map(p => <span key={p.label}>{p.label} {p.n}</span>)}</div>
    </div>
  )
}

function Card({ label, children }: { label: string; children: ReactNode }) {
  return <div className="rounded-md border border-sys-border bg-sys-surface p-3"><div className="sys-label mb-1.5">{label}</div>{children}</div>
}

function Brief({ b, nn, stories }: { b: CompanyBriefData; nn: NextNewsFile; stories: StoriesFile | null }) {
  const t = b.ticker
  const w = b.financial_tilt.weight_by_direction
  const wt = Object.values(w).reduce((a, v) => a + v, 0) || 1
  const nv = b.news_flow
  const chg = nv.last_7d - nv.previous_7d
  const mk = b.market
  const withForecast = (stories?.stories ?? []).filter(s => s.next_news?.some(e => e.ticker === t && e.status === 'estimated'))
  const lead = withForecast[0]
  const stale = Date.now() - new Date(nn.generated_at).getTime() > 3 * 86400000
  return (
    <div className="space-y-8">
      <section aria-labelledby="exec" className="rounded-md border border-sys-border bg-sys-surface p-4 md:p-5">
        <div className="flex flex-wrap items-center gap-2"><h2 id="exec" className="font-serif text-[24px] text-[#f5f1e8] md:text-[28px]">{b.name}</h2><Pill tone="strong">{t}</Pill><Pill tone={dirTone(b.financial_tilt.label)}>{b.situation_label}</Pill></div>
        <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-[#e6e1d3]">{b.summary}</p>
        <p className="mt-2 max-w-3xl text-[13px] leading-relaxed text-sys-muted"><b className="font-medium text-sys-text">Why it matters:</b> {b.why}</p>
        <p className="mt-3 text-[11px] text-sys-dim">Updated {fmtDateTime(nn.generated_at)}{stale ? ' · this data is more than 3 days old' : ''} · built from {b.stories} linked stories · {nn.taxonomy.version}</p>
      </section>

      <section aria-label="Indicators" className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
        <Card label="News tone (wording)">
          <div className="text-[18px]">{TONE_LABEL[b.tone.label]}</div>
          <Stack parts={[{ label: 'positive', n: b.tone.counts.positive, cls: 'bg-[#5fbf7f]' }, { label: 'neutral', n: b.tone.counts.neutral, cls: 'bg-sys-dim' }, { label: 'mixed', n: b.tone.counts.mixed, cls: 'bg-[#e0b050]' }, { label: 'negative', n: b.tone.counts.negative, cls: 'bg-[#d46a6a]' }]} />
          <p className="mt-1 text-[11px] text-sys-dim">What the words say, {b.tone.stories} non-repeat stories.</p>
        </Card>
        <Card label="Expected financial direction">
          <div className="text-[18px]">{DIR_LABEL[b.financial_tilt.label]}</div>
          {b.financial_tilt.label !== 'insufficient_evidence' && <Stack parts={[{ label: 'bullish', n: Math.round((w.bullish / wt) * 100), cls: 'bg-[#5fbf7f]' }, { label: 'neutral', n: Math.round((w.neutral / wt) * 100), cls: 'bg-sys-dim' }, { label: 'uncertain', n: Math.round((w.uncertain / wt) * 100), cls: 'bg-[#e0b050]/70' }, { label: 'bearish', n: Math.round((w.bearish / wt) * 100), cls: 'bg-[#d46a6a]' }]} />}
          <p className="mt-1 text-[11px] text-sys-dim">Share of weight, {b.financial_tilt.stories_counted} stories. Not the same as tone.</p>
          <details className="mt-1 text-[11px] text-sys-dim"><summary className="cursor-pointer text-[#7db6f5]">How this is calculated</summary>
            <p className="mt-1 whitespace-pre-line">{b.financial_tilt.method}</p>
            <ul className="mt-1 space-y-0.5">{b.financial_tilt.rows.map(r => <li key={r.id}>{r.direction} · weight {r.weight}{r.novelty === 'repeat' ? ' (repeat, excluded)' : ''} · {r.title.slice(0, 60)}</li>)}</ul></details>
        </Card>
        <Card label="News flow">
          <div className="text-[18px]">{nv.last_7d} <span className="text-[13px] text-sys-muted">stories in 7 days</span></div>
          <p className="text-[12px] text-sys-muted">{chg === 0 ? 'Same as' : `${chg > 0 ? '+' : ''}${chg} vs`} the previous 7 days ({nv.previous_7d}).</p>
          <p className="mt-1 text-[11px] text-sys-dim">{nv.reading === 'insufficient history' ? `Only ${nv.history_days_available} days of history, so "unusual" cannot be judged.` : `Reads ${nv.reading}.`}</p>
        </Card>
        <Card label="Market reaction (observed)">
          {mk['1d'] ? <>
            <div className="text-[13px]">1 day <b className="font-mono">{fp(mk['1d'].stock_pct)}</b> <span className="text-sys-dim">vs {fp(mk['1d'].benchmark_pct)} market</span></div>
            {mk['5d'] && <div className="text-[13px]">5 days <b className="font-mono">{fp(mk['5d'].stock_pct)}</b> <span className="text-sys-dim">vs {fp(mk['5d'].benchmark_pct)}</span></div>}
            {mk['20d'] && <div className="text-[13px]">20 days <b className="font-mono">{fp(mk['20d'].stock_pct)}</b> <span className="text-sys-dim">vs {fp(mk['20d'].benchmark_pct)}</span></div>}
            <p className="mt-1 text-[11px] text-sys-dim">Volatility {mk.volatility.reading}. Observed moves, not attributed to one story. To {mk.as_of}.</p></> : <p className="text-[12px] text-sys-muted">No price snapshot available.</p>}
        </Card>
      </section>

      {(b.risks.length > 0 || b.opportunities.length > 0) && (
        <section className="grid gap-3 md:grid-cols-2" aria-label="Risks and opportunities">
          {[['Main risks', b.risks], ['Main opportunities', b.opportunities]].map(([l, items]) => (
            <div key={l as string} className="rounded-md border border-sys-border p-3"><div className="sys-label mb-1">{l as string}</div>
              {(items as CompanyBriefData['risks']).length ? <ul className="space-y-1 text-[13px]">{(items as CompanyBriefData['risks']).map(i => <li key={i.id}><Link href={`/coverage/story?id=${encodeURIComponent(i.id)}`} className="text-[#7db6f5] hover:underline">{i.title}</Link></li>)}</ul> : <p className="text-[12px] text-sys-dim">None identified in the current feed.</p>}
            </div>))}
        </section>)}

      <Section title="Three things to know" kicker="Ranked by relevance × importance, repeats removed" id="three">
        {b.top3.length === 0 ? <Empty>No story is strongly enough linked to this company to rank.</Empty> : (
          <ol className="space-y-3">
            {b.top3.map((s, i) => (
              <li key={s.id} className="rounded-md border border-sys-border bg-sys-surface p-3 md:p-4">
                <div className="flex flex-wrap items-center gap-1.5"><span className="font-mono text-[12px] text-sys-dim">{i + 1}</span>
                  <Pill tone={dirTone(s.financial_direction)} title="Expected financial direction">{DIR_LABEL[s.financial_direction] ?? s.financial_direction}</Pill>
                  <Pill>{s.sentiment} tone</Pill><Pill title="How strongly the story is tied to this company">relevance {Math.round(s.relevance * 100)}%</Pill></div>
                <Link href={`/coverage/story?id=${encodeURIComponent(s.id)}`} className="mt-1 block font-serif text-[18px] leading-snug text-[#f5f1e8] hover:underline">{s.title}</Link>
                <p className="mt-1 text-[13px] text-sys-muted">{s.category_label ? `Classified as: ${s.category_label}.` : s.mechanism ? `Touches ${s.mechanism.replace(/_/g, ' ')}; direction cannot be read from the text.` : 'Linked through company coverage.'}{s.segments.length ? ` Exposure: ${s.segments.join(', ')}.` : ''}</p>
                <p className="mt-1 text-[11px] text-sys-dim">{s.publisher} · {fmtDateTime(s.published_at)} · classification confidence {s.classification_confidence}</p>
              </li>))}
          </ol>)}
        <p className="mt-2 text-[12px]"><a href="#all-news" className="text-[#7db6f5] hover:underline">See all news ↓</a></p>
      </Section>

      <Section title="What might be reported next" kicker={lead ? `After: ${lead.title.slice(0, 80)}` : 'Experimental · historical frequency'} id="next">
        {lead ? <NextPanel entries={lead.next_news!.filter(e => e.ticker === t)} skipped={lead.next_news_skipped} title={lead.title} classification={lead.classification} />
          : <Empty>No story currently qualifies for a reliable next-news estimate for {COMPANY_NAME[t]}. Meridian gives no probability when fewer than five independent historical precedents exist.</Empty>}
        {withForecast.length > 1 && <p className="mt-2 text-[12px] text-sys-muted">{withForecast.length - 1} more stor{withForecast.length === 2 ? 'y has' : 'ies have'} forecasts: open them from the news list.</p>}
        <BacktestLinks ticker={t} />
        <p className="mt-2 max-w-3xl text-[11px] text-sys-dim">Probabilities estimate that a development is <i>reported</i>, from {nn.model_version} on a small curated catalogue. They are not validated, not price forecasts and not advice.</p>
      </Section>

      <Section title="Go deeper" kicker="Optional">
        <div className="grid gap-2 text-[13px] md:grid-cols-3">
          <Link href="/news-evolution" className="rounded-md border border-sys-border p-3 hover:bg-sys-elevated">News Evolution workspace<div className="text-[12px] text-sys-muted">Full situation, impact table, evolution map, track record.</div></Link>
          <Link href={`/coverage/${TICKER_SLUG[t]}`} className="rounded-md border border-sys-border p-3 hover:bg-sys-elevated">{COMPANY_NAME[t]} company page<div className="text-[12px] text-sys-muted">Profile, historical events and what the stock did.</div></Link>
          <Link href="/news-evolution/backtest" className="rounded-md border border-sys-border p-3 hover:bg-sys-elevated">View backtest<div className="text-[12px] text-sys-muted">How well the next-news model did on history, and the stock-reaction tests.</div></Link>
        </div>
      </Section>
    </div>
  )
}

function Inner({ feed }: { feed: ReactNode }) {
  const router = useRouter()
  const q = useSearchParams().get('c')
  const t = (TICKERS as readonly string[]).includes(q ?? '') ? (q as Ticker) : 'NVDA'
  const [nn, setNn] = useState<NextNewsFile | null>(null)
  const [stories, setStories] = useState<StoriesFile | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => {
    fetch(`${BASE_PATH}/data/coverage/next_news.json`).then(r => r.json()).then(setNn).catch(() => setErr(true))
    fetch(`${BASE_PATH}/data/coverage/stories.json`).then(r => r.json()).then(setStories).catch(() => setStories(null))
  }, [])
  return (
    <>
      <div className="mb-5 flex flex-wrap gap-2" role="tablist" aria-label="Company">
        {TICKERS.map(x => (
          <button key={x} role="tab" aria-selected={x === t} onClick={() => router.replace(`/coverage?c=${x}`, { scroll: false })}
            className={`flex-1 rounded-md border px-3 py-2 text-left md:flex-none md:min-w-[190px] ${x === t ? 'border-[#7db6f5] bg-[#7db6f5]/10' : 'border-sys-border text-sys-muted hover:text-sys-text'}`}>
            <div className="text-[14px] text-sys-text">{COMPANY_NAME[x]}</div><div className="font-mono text-[11px] text-sys-dim">{x}</div></button>))}
      </div>
      {err ? <Empty>The brief could not be loaded. Run <code>python -m meridian.publish</code> to rebuild it.</Empty>
        : !nn ? <Empty>Loading…</Empty>
        : !nn.briefs?.[t] ? <Empty>This dataset predates the Company Brief. Rebuild it with <code>python -m meridian.publish</code>.</Empty>
        : <Brief b={nn.briefs[t]} nn={nn} stories={stories} />}
      <section id="all-news" className="mt-10 scroll-mt-24"><h2 className="sys-label mb-3">All news</h2>{feed}</section>
    </>
  )
}

export function CompanyBrief({ feed }: { feed: ReactNode }) {
  return <Suspense fallback={<Empty>Loading…</Empty>}><Inner feed={feed} /></Suspense>
}
