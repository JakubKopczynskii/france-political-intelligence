'use client'

import Link from 'next/link'
import { useMemo, useState } from 'react'
import type { CoverageStory, StoriesFile } from '@/lib/coverage/types'
import { Empty, Pill } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { COMPANY_NAME, TICKERS } from './format'
import { Credit, Picture } from './Picture'

const SECTIONS: { id: string; title: string; test: (s: CoverageStory, kinds: Record<string, string>) => boolean }[] = [
  { id: 'company', title: 'Company developments', test: s => s.entities.companies.length > 0 },
  { id: 'results', title: 'Results and announcements', test: s => s.entities.channels.some(c => c.id === 'guidance_earnings' || c.id === 'corporate_governance') },
  { id: 'policy', title: 'Regulation, trade and geopolitics', test: (s, k) => s.entities.channels.some(c => ['policy', 'geopolitical', 'regulation'].includes(k[c.id])) },
  { id: 'macro', title: 'Demand, rates and global macro', test: () => true },
]

function relevanceLabel(s: CoverageStory) {
  const top = Math.max(...s.relevance.map(r => r.score))
  return top >= 0.7 ? 'High' : top >= 0.45 ? 'Medium' : 'Low'
}
function analogueLabel(s: CoverageStory) {
  if (!s.analogues.length) return 'No reliable precedent'
  const order = ['strong', 'moderate', 'weak']
  const best = s.analogues.map(a => a.similarity.strength).sort((a, b) => order.indexOf(a) - order.indexOf(b))[0]
  return `${s.analogues.length} precedent${s.analogues.length > 1 ? 's' : ''}, best: ${best}`
}

export function Card({ s, lead = false }: { s: CoverageStory; lead?: boolean }) {
  const summary = s.summary ?? s.ai_summary
  const aiOnly = !s.summary && !!s.ai_summary
  const href = `/coverage/story?id=${encodeURIComponent(s.id)}`
  return (
    <article className={`border-t border-sys-border py-5 ${lead ? 'md:py-7' : ''}`}>
      {lead && s.image && (
        <figure className="mb-4">
          <Link href={href} tabIndex={-1} aria-hidden className="block overflow-hidden rounded-md">
            <Picture image={s.image} priority className="h-[200px] w-full md:h-[320px]" />
          </Link>
          <Credit image={s.image} />
        </figure>
      )}
      <div className={!lead && s.image ? 'grid gap-4 md:grid-cols-[1fr_168px]' : ''}>
        <div>
          <div className="mb-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-sys-muted">
            <span className="font-mono uppercase tracking-wider">{s.publisher}</span>
            <span>{fmtDateTime(s.published_at)}</span>
            {s.relevance.map(r => (
              <Link key={r.ticker} href={`/coverage/${r.ticker === 'MBG.DE' ? 'mbg' : r.ticker.toLowerCase()}`} className="rounded-sm border border-[#5a5a5a] px-1.5 font-mono text-[11px] text-sys-text hover:bg-sys-elevated">{r.ticker}</Link>
            ))}
          </div>
          <h3 className={`font-serif font-medium leading-snug text-[#f5f1e8] ${lead ? 'text-[26px] md:text-[34px]' : 'text-[19px] md:text-[21px]'}`}>
            <Link href={href} className="hover:underline">{s.title}</Link>
          </h3>
          {summary && <p className={`mt-2 max-w-3xl leading-relaxed text-[#cfcabd] ${lead ? 'text-[16px]' : 'text-[14px]'}`}>{summary}{aiOnly && <span className="ml-2 whitespace-nowrap font-mono text-[10px] uppercase tracking-wider text-sys-dim">AI summary</span>}</p>}
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {s.entities.channels.slice(0, 2).map(c => <Pill key={c.id}>{c.label}</Pill>)}
            <Pill tone="strong" title={s.importance.parts.map(p => `${p.name.replace(/_/g, ' ')} ${p.value}`).join(' · ')}>Importance {s.importance.score}</Pill>
            <Pill tone="info" title="How strongly the story connects to the company's documented exposures">Relevance: {relevanceLabel(s)}</Pill>
            <Pill title="Closest verified precedents in the event library">{analogueLabel(s)}</Pill>
          </div>
        </div>
        {!lead && s.image && (
          <Link href={href} tabIndex={-1} aria-hidden className="hidden overflow-hidden rounded-md md:block">
            <Picture image={s.image} className="h-[112px] w-full" />
          </Link>
        )}
      </div>
    </article>
  )
}

export function CoverageFeed({ data }: { data: StoriesFile }) {
  const [company, setCompany] = useState('')
  const [region, setRegion] = useState('')
  const [channel, setChannel] = useState('')
  const [age, setAge] = useState('all')
  const [minImp, setMinImp] = useState(0)
  const kinds = useMemo(() => Object.fromEntries(Object.entries(data.channels).map(([k, v]) => [k, v.kind])), [data.channels])
  const regions = useMemo(() => Array.from(new Set(data.stories.flatMap(s => s.regions))).sort(), [data.stories])
  const newest = useMemo(() => Math.max(...data.stories.map(s => new Date(s.published_at).getTime()), 0), [data.stories])

  const shown = data.stories
    .filter(s => (!company || s.relevance.some(r => r.ticker === company)) && (!region || s.regions.includes(region))
      && (!channel || s.entities.channels.some(c => c.id === channel)) && s.importance.score >= minImp
      && (age === 'all' || newest - new Date(s.published_at).getTime() <= (age === '1' ? 1 : 3) * 86400000))
    .sort((a, b) => b.importance.score - a.importance.score || b.published_at.localeCompare(a.published_at))

  const lead = shown[0]
  const rest = shown.slice(1)
  const placed = new Set<string>()
  const sections = SECTIONS.map(sec => {
    const items = rest.filter(s => !placed.has(s.id) && sec.test(s, kinds))
    items.forEach(s => placed.add(s.id))
    return { ...sec, items }
  }).filter(s => s.items.length)

  const sel = 'rounded-sm border border-sys-border bg-sys-surface px-2 py-1.5 text-[13px] text-sys-text'
  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center gap-2" role="group" aria-label="Filters">
        <div className="flex flex-wrap gap-1.5">
          {[['', 'All three'], ...TICKERS.map(t => [t, COMPANY_NAME[t]])].map(([v, l]) => (
            <button key={v} onClick={() => setCompany(v)} aria-pressed={company === v}
              className={`rounded-sm border px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider ${company === v ? 'border-[#5a5a5a] text-sys-text' : 'border-sys-border text-sys-muted hover:text-sys-text'}`}>{l}</button>
          ))}
        </div>
        <select aria-label="Region" className={sel} value={region} onChange={e => setRegion(e.target.value)}><option value="">All regions</option>{regions.map(r => <option key={r}>{r}</option>)}</select>
        <select aria-label="Category" className={sel} value={channel} onChange={e => setChannel(e.target.value)}><option value="">All categories</option>{Object.entries(data.channels).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select>
        <select aria-label="Date" className={sel} value={age} onChange={e => setAge(e.target.value)}><option value="all">Any date</option><option value="1">Last 24 hours</option><option value="3">Last 3 days</option></select>
        <select aria-label="Importance" className={sel} value={minImp} onChange={e => setMinImp(Number(e.target.value))}><option value={0}>Any importance</option><option value={50}>Importance 50+</option><option value={65}>Importance 65+</option></select>
        <span className="ml-auto text-[12px] text-sys-muted">{shown.length} of {data.stories.length} stories</span>
      </div>
      {!lead ? <Empty>Nothing in the current news matches these filters. Only stories with a documented link to NVIDIA, Apple or Mercedes-Benz are shown, so quiet days are normal.</Empty> : (
        <>
          <Card s={lead} lead />
          {sections.map(sec => (
            <section key={sec.id} className="mt-8" aria-labelledby={`h-${sec.id}`}>
              <h2 id={`h-${sec.id}`} className="sys-label mb-1">{sec.title}</h2>
              {sec.items.map(s => <Card key={s.id} s={s} />)}
            </section>
          ))}
        </>
      )}
    </div>
  )
}
