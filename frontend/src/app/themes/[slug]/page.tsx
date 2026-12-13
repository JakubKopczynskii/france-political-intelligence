import type { Metadata } from 'next'
import Link from 'next/link'
import { notFound } from 'next/navigation'
import { readData } from '@/lib/meridian/data'
import type { Intelligence, Markets, ThemeCard, ThemeDetail } from '@/lib/meridian/types'
import { DraftNotice, Empty, PageHeader, Pill, Prose, Section } from '@/components/meridian/ui'
import { Layers } from '@/components/meridian/Layers'
import { ForecastRow, SeriesTile, StoryRow } from '@/components/meridian/cards'
import { EventStudyTable, FactorTable, ImpactTable, MatchCard, ScenarioGrid, SpreadTile } from '@/components/meridian/analysis'
import { SCENARIO_LABEL, SCENARIO_ORDER } from '@/lib/meridian/format'

export const dynamicParams = false

export function generateStaticParams() {
  const themes = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  return themes.map(t => ({ slug: t.slug }))
}

export function generateMetadata({ params }: { params: { slug: string } }): Metadata {
  const t = readData<ThemeDetail>(`themes/${params.slug}.json`)
  return { title: t?.short_title ?? 'Theme', description: t?.at_a_glance }
}

function Paragraphs({ text }: { text: string }) {
  return <Prose>{text.split(/\n\s*\n/).map((p, i) => <p key={i}>{p}</p>)}</Prose>
}

export default function ThemePage({ params }: { params: { slug: string } }) {
  const t = readData<ThemeDetail>(`themes/${params.slug}.json`)
  if (!t) notFound()
  const intel = readData<Intelligence>('intelligence.json')
  const markets = readData<Markets>('markets.json')
  const seriesLabels = Object.fromEntries((markets?.series ?? []).map(s => [s.id, s.label]))
  const impact = markets?.impact.find(i => i.theme === t.slug)
  const stories = (intel?.stories ?? []).filter(s => s.themes.includes(t.slug))
  const now = intel ? new Date(intel.generated_at).getTime() : Date.now()
  const top = t.historical_matches[0]

  const glance = (
    <>
      <Section title="In brief"><Paragraphs text={t.at_a_glance} /></Section>
      <Section title="Why it matters"><Paragraphs text={t.why_it_matters} /></Section>
      <Section title="Indicators to watch">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {t.spreads_live.map(s => <SpreadTile key={s.id} s={s} />)}
          {t.indicators_live.map(s => <SeriesTile key={s.id} s={s} />)}
        </div>
      </Section>
      <Section title="Three ways this could go">
        <div className="grid gap-2 md:grid-cols-3">
          {SCENARIO_ORDER.map(k => t.scenarios[k] && (
            <div key={k} className="rounded-md border border-sys-border p-3">
              <div className="sys-label mb-1">{SCENARIO_LABEL[k]}</div>
              <div className="text-[14px] text-sys-text">{t.scenarios[k].name}</div>
              <div className="mt-1 text-[12px] text-sys-dim">{t.scenarios[k].likelihood}</div>
            </div>
          ))}
        </div>
        <p className="mt-2 text-[12px] text-sys-dim">Likelihoods are words, not numbers: a scenario is a story, and no honest number can be attached to it. Numerical forecasts are on the Probability Radar.</p>
      </Section>
      {top && (
        <Section title="Closest historical echo">
          <MatchCard m={top} />
        </Section>
      )}
      <Section title="Latest related items">
        {stories.length ? stories.slice(0, 5).map(s => <StoryRow key={s.id} s={s} categories={intel!.categories} now={now} />)
          : <Empty>No related items from the monitored official feeds in the last 14 days.</Empty>}
      </Section>
      {t.links && t.links.length > 0 && (
        <Section title="Related">
          <ul className="grid gap-1">{t.links.map(l => <li key={l.href}><Link href={l.href} className="text-[14px] text-[#7db6f5] hover:underline">{l.label} →</Link></li>)}</ul>
        </Section>
      )}
    </>
  )

  const investor = (
    <>
      <Section title="What it means for investors"><Paragraphs text={t.investor_view} /></Section>
      <Section title="Scenarios"><ScenarioGrid scenarios={t.scenarios} seriesLabels={seriesLabels} /></Section>
      <Section title="Estimated market impact over 20 trading days"
        right={<Link href="/markets" className="hover:text-sys-text">All themes →</Link>}>
        {impact ? (
          <>
            <ImpactTable rows={impact.rows} names={impact.scenario_names} comparison={impact.comparison} />
            <p className="mt-2 text-[12px] leading-relaxed text-sys-dim">
              Each estimate applies the scenario&apos;s illustrative shocks to sensitivities measured over the last 10 years (range = 90% interval of the coefficients only; real outcomes vary far more — see the typical noise on hover).
              The past-episodes column shows what actually happened after similar events. When the two disagree, neither should be trusted on its own.
            </p>
          </>
        ) : <Empty>No market estimates for this theme.</Empty>}
      </Section>
      <Section title="Forecasts on this theme" right={<Link href="/radar" className="hover:text-sys-text">Radar →</Link>}>
        {t.forecasts?.length ? <div className="grid gap-3 md:grid-cols-2">{t.forecasts.map(f => <ForecastRow key={f.forecast_id} f={f} />)}</div>
          : <Empty>No numerical forecast for this theme yet.</Empty>}
      </Section>
      {t.qualitative_outlook.length > 0 && (
        <Section title="Longer-term questions (qualitative only)">
          <div className="grid gap-2">
            {t.qualitative_outlook.map(q => (
              <div key={q.question} className="rounded-md border border-sys-border p-3">
                <div className="mb-1 flex flex-wrap items-center gap-2"><Pill tone="info">Tier D</Pill><Pill>{q.horizon}</Pill><Pill tone="strong">{q.assessment}</Pill></div>
                <p className="text-[14px] text-sys-text">{q.question}</p>
                <p className="mt-1 text-[13px] text-sys-muted">{q.reason}</p>
              </div>
            ))}
          </div>
        </Section>
      )}
    </>
  )

  const research = (
    <>
      <Section title="Research notes"><Paragraphs text={t.research_view} /></Section>
      <Section title="Economic mechanisms at work">
        <ul className="grid gap-2 md:grid-cols-2">
          {t.mechanism_details.map(m => (
            <li key={m.id} className="rounded-md border border-sys-border p-3">
              <div className="mb-1 flex items-center gap-2"><span className="text-[14px] text-sys-text">{m.label}</span><Pill>{m.role}</Pill></div>
              <p className="text-[12px] leading-relaxed text-sys-muted">{m.description}</p>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Historical parallels" right={<Link href="/history" className="hover:text-sys-text">All cases →</Link>}>
        <div className="grid gap-3">{t.historical_matches.map(m => <MatchCard key={m.case} m={m} />)}</div>
      </Section>
      {t.event_study_result && <Section title="Event study: what happened after similar events"><EventStudyTable es={t.event_study_result} /></Section>}
      {t.factor_model_result && <Section title="Factor model: measured sensitivities"><FactorTable fm={t.factor_model_result} /></Section>}
    </>
  )

  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker={`Theme · ${t.regions.join(', ')}`} title={t.title} />
      <DraftNotice review={t.review} />
      <Layers glance={glance} investor={investor} research={research} />
    </div>
  )
}
