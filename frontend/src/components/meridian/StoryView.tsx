import Link from 'next/link'
import type { StoryInsight } from '@/lib/meridian/types'
import { ExtLink, Pill, Section } from './ui'

const ARROW = { positive: '▲ likely helped', negative: '▼ likely hurt', unclear: '◆ direction unclear' } as const
const TONE = { positive: 'good', negative: 'critical', unclear: 'neutral' } as const

/** Themes, exposed stocks and historical parallels for one news item. */
export function StoryView({ story }: { story: StoryInsight | null | undefined }) {
  if (!story) {
    return <p className="rounded-md border border-dashed border-sys-border p-4 text-[13px] text-sys-muted">This item has not been analysed yet. It will be picked up by the next daily run.</p>
  }
  return (
    <>
      {story.summary && (
        <Section title="What happened" right="AI summary · check the source">
          <p className="max-w-3xl text-[15px] leading-[1.7] text-[#e5e5e5]">{story.summary}</p>
          {story.why_it_matters && <p className="mt-2 max-w-3xl text-[14px] leading-relaxed text-sys-muted"><span className="text-sys-text">Why it matters: </span>{story.why_it_matters}</p>}
        </Section>
      )}

      <Section title="The bigger picture">
        {story.themes.length || story.other_themes.length ? (
          <div className="flex flex-wrap items-center gap-3 text-[14px]">
            {story.themes.map(t => <Link key={t.slug} href={`/themes/${t.slug}`} className="text-[#7db6f5] hover:underline">{t.title} →</Link>)}
            {story.other_themes.map(n => <Link key={n} href="/themes#emerging" className="text-[#7db6f5] hover:underline">{n} →</Link>)}
          </div>
        ) : <p className="text-[13px] text-sys-muted">No wider economic theme.</p>}
      </Section>

      <Section title="Stocks exposed (CAC 40)" right="Exposure, not a price forecast · not advice">
        {story.named.length === 0 && story.exposure.length === 0 && <p className="text-[13px] text-sys-muted">No clear stock impact.</p>}
        {story.named.length > 0 && (
          <div className="mb-4">
            <div className="sys-label mb-1">Named in the story</div>
            <p className="text-[14px] text-sys-text">{story.named.map(c => `${c.name} (${c.ticker})`).join(' · ')}</p>
          </div>
        )}
        <ul className="grid gap-3">
          {story.exposure.map(e => (
            <li key={e.sector} className="rounded-md border border-sys-border bg-sys-surface p-4">
              <div className="mb-1 flex flex-wrap items-center gap-2">
                <span className="text-[14px] font-medium text-sys-text">{e.sector}</span>
                <Pill tone={TONE[e.direction]}>{ARROW[e.direction]}</Pill>
              </div>
              {e.reason && <p className="text-[13px] text-sys-muted">{e.reason}</p>}
              <p className="mt-2 text-[12px] text-sys-dim">{e.companies.map(c => `${c.name} (${c.ticker})`).join(' · ')}</p>
            </li>
          ))}
        </ul>
        {story.exposure.length > 0 && <p className="mt-3 text-[12px] text-sys-dim">Sectors come from a local AI model (low confidence) or from keyword rules, which claim no direction. Every CAC 40 company in the sector is listed; they will not all react the same way.</p>}
      </Section>

      <Section title="History echoes">
        {story.history.length === 0 && <p className="text-[13px] text-sys-muted">No good historical parallel in the case library.</p>}
        <div className="grid gap-5">
          {story.history.map(h => (
            <article key={h.slug} className="overflow-hidden rounded-md border border-sys-border bg-sys-surface md:grid md:grid-cols-[260px_minmax(0,1fr)]">
              {h.image ? (
                <figure>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={h.image.url} alt={h.image.caption} loading="lazy" className="h-48 w-full object-cover" />
                  <figcaption className="px-3 py-2 text-[11px] leading-snug text-sys-dim">
                    {h.image.caption}. <ExtLink href={h.image.page}>{h.image.credit}, {h.image.license}</ExtLink>
                  </figcaption>
                </figure>
              ) : <div className="hidden items-center justify-center text-[12px] text-sys-dim md:flex">No picture</div>}
              <div className="p-4">
                <div className="sys-label mb-1">{h.period}</div>
                <h3 className="text-[15px] font-medium text-sys-text"><Link href={`/history/${h.slug}`} className="hover:underline">{h.title}</Link></h3>
                <p className="mt-1 text-[12px] text-sys-dim">{h.via_theme ? `Background for the theme “${h.via_theme}” — not a direct parallel to this story` : `Shared mechanism: ${h.shared.join(', ')}`}</p>
                <p className="mt-2 text-[13px] leading-relaxed text-sys-muted">{h.summary}</p>
                {h.differs && <p className="mt-2 text-[13px] leading-relaxed text-sys-muted"><span className="text-sys-text">Where the comparison breaks down: </span>{h.differs}</p>}
                <p className="mt-3 text-[13px]"><Link href={`/history/${h.slug}`} className="text-[#7db6f5] hover:underline">Read the full case →</Link></p>
                {h.reading.length > 0 && (
                  <p className="mt-1 text-[12px] text-sys-muted">Further reading: {h.reading.map((r, i) => <span key={r.url}>{i > 0 && ' · '}<ExtLink href={r.url}>{r.title}</ExtLink></span>)}</p>
                )}
              </div>
            </article>
          ))}
        </div>
      </Section>
    </>
  )
}
