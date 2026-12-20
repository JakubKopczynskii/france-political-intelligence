import type { Metadata } from 'next'
import Link from 'next/link'
import { notFound } from 'next/navigation'
import { readData } from '@/lib/meridian/data'
import type { CaseDetail, HistoryIndex, ThemeCard } from '@/lib/meridian/types'
import { DraftNotice, EvidenceBadge, ExtLink, KV, PageHeader, Pill, Section } from '@/components/meridian/ui'
import { Layers } from '@/components/meridian/Layers'
import { MatchCard } from '@/components/meridian/analysis'

export const dynamicParams = false

export function generateStaticParams() {
  return (readData<HistoryIndex>('history/index.json')?.cases ?? []).map(c => ({ slug: c.slug }))
}

export function generateMetadata({ params }: { params: { slug: string } }): Metadata {
  const c = readData<CaseDetail>(`history/cases/${params.slug}.json`)
  return { title: c?.title ?? 'Case', description: c?.summary }
}

const GLANCE = ['context', 'causes', 'short_term_outcome', 'lessons']
const INVESTOR = ['market_consequences', 'winners_losers', 'monetary_fiscal', 'responses', 'spillovers']
const RESEARCH = ['initial_conditions', 'triggers', 'social_effects', 'long_term_outcome', 'subsequent_decades', 'limitations']

export default function CasePage({ params }: { params: { slug: string } }) {
  const c = readData<CaseDetail>(`history/cases/${params.slug}.json`)
  if (!c) notFound()
  const themes = Object.fromEntries((readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []).map(t => [t.slug, t.short_title]))
  const refs = Object.fromEntries(c.references.map(r => [r.id, r]))
  const refNum = Object.fromEntries(c.references.map((r, i) => [r.id, i + 1]))

  const sec = (key: string) => {
    const s = c.sections[key]
    if (!s) return null
    return (
      <Section key={key} title={c.section_labels[key] ?? key} right={<EvidenceBadge level={s.evidence} />}>
        <div className="max-w-3xl text-[14px] leading-[1.7] text-[#d4d4d4]">
          {s.text}
          {s.citations.length > 0 && (
            <span className="ml-1 font-mono text-[11px] text-sys-dim">
              [{s.citations.map((id, i) => <span key={id}>{i > 0 && ', '}<a href={`#ref-${id}`} title={refs[id]?.citation} className="hover:text-sys-muted">{refNum[id] ?? id}</a></span>)}]
            </span>
          )}
        </div>
      </Section>
    )
  }

  const refsBlock = (
    <Section title="References" id="references">
      <ol className="grid list-decimal gap-2 pl-5 text-[13px] leading-relaxed text-sys-muted">
        {c.references.map(r => <li key={r.id} id={`ref-${r.id}`} className="scroll-mt-28">{r.url ? <ExtLink href={r.url}>{r.citation}</ExtLink> : r.citation}</li>)}
      </ol>
    </Section>
  )

  const glance = (
    <>
      <Section title="Summary"><p className="max-w-3xl text-[15px] leading-[1.7] text-[#e5e5e5]">{c.summary}</p></Section>
      {c.key_facts && c.key_facts.length > 0 && (
        <Section title="Key facts">
          <div className="max-w-xl">{c.key_facts.map(k => <KV key={k.label} k={k.label} v={<span className="font-sans">{k.value}{k.citation && <a href={`#ref-${k.citation}`} className="ml-1 font-mono text-[11px] text-sys-dim">[{refNum[k.citation]}]</a>}</span>} />)}</div>
        </Section>
      )}
      {GLANCE.map(sec)}
    </>
  )
  const investor = (
    <>
      {INVESTOR.map(sec)}
      {c.related_themes.length > 0 && (
        <Section title="Echoes in today's themes">
          <div className="grid gap-3">{c.related_themes.map(m => <MatchCard key={m.theme} m={m} showCase={false} showTheme themeTitle={themes[m.theme]} />)}</div>
        </Section>
      )}
    </>
  )
  const research = (
    <>
      <Section title="Mechanisms">
        <ul className="grid gap-2 md:grid-cols-2">
          {c.mechanism_details.map(m => (
            <li key={m.id} className="rounded-md border border-sys-border p-3">
              <div className="mb-1 flex items-center gap-2"><span className="text-[14px] text-sys-text">{m.label}</span><Pill>{m.role}</Pill></div>
              <p className="text-[12px] leading-relaxed text-sys-muted">{m.description}</p>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Structural attributes used for matching">
        <div className="max-w-xl">{Object.entries(c.attribute_labels).map(([k, v]) => <KV key={k} k={k.replace(/_/g, ' ')} v={<span className="font-sans">{v}</span>} />)}</div>
      </Section>
      {RESEARCH.map(sec)}
    </>
  )

  return (
    <div className="mx-auto max-w-[1080px] px-4 pt-6 md:px-6 md:pt-10">
      <Link href="/history" className="text-[12px] text-sys-dim hover:text-sys-muted">← Historical Echoes</Link>
      <PageHeader kicker={`${c.period.display} · ${c.regions.join(', ')}`} title={c.title}>
        <div className="mt-3 flex flex-wrap gap-2"><EvidenceBadge level={c.evidence_overall} /></div>
      </PageHeader>
      <DraftNotice review={c.review} />
      {c.image && (
        <figure className="mb-6">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={c.image.url} alt={c.image.caption} className="max-h-[360px] w-full rounded-md object-cover" />
          <figcaption className="mt-1.5 text-[11px] text-sys-dim">{c.image.caption}. <ExtLink href={c.image.page}>{c.image.credit}, {c.image.license}</ExtLink></figcaption>
        </figure>
      )}
      <Layers glance={glance} investor={investor} research={research} />
      {c.reading && c.reading.length > 0 && (
        <Section title="Further reading">
          <ul className="grid list-disc gap-1.5 pl-5 text-[13px] text-sys-muted">
            {c.reading.map(r => <li key={r.url}><ExtLink href={r.url}>{r.title}</ExtLink></li>)}
          </ul>
        </Section>
      )}
      {refsBlock}
    </div>
  )
}
