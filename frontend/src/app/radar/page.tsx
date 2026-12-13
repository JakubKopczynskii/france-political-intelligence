import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { ForecastIndex } from '@/lib/meridian/types'
import { Empty, PageHeader, Pill, Section } from '@/components/meridian/ui'
import { ForecastRow } from '@/components/meridian/cards'

export const metadata: Metadata = { title: 'Probability Radar' }

export default function RadarPage() {
  const idx = readData<ForecastIndex>('forecasts/index.json')
  const fc = idx?.forecasts ?? []
  const open = fc.filter(f => f.status === 'open')
  const done = fc.filter(f => f.status !== 'open')
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Probability Radar" title="Forecasts with their working shown"
        intro={<>Each number comes from a stated method and is compared with a simple baseline (the tick on each bar). Forecasts are recorded in a public, append-only registry before the outcome is known, and scored afterwards on the <Link href="/tracker" className="text-sys-text underline">Prediction Tracker</Link>.</>} />

      <Section title={`Open (${open.length})`}>
        {open.length ? <div className="grid gap-3 md:grid-cols-2">{open.map(f => <ForecastRow key={f.forecast_id} f={f} />)}</div> : <Empty>No open forecasts.</Empty>}
      </Section>
      {done.length > 0 && (
        <Section title={`Closed and resolved (${done.length})`}>
          <div className="grid gap-3 md:grid-cols-2">{done.map(f => <ForecastRow key={f.forecast_id} f={f} />)}</div>
        </Section>
      )}

      <Section title="Questions without a defensible number" kicker="Tier D">
        <p className="mb-3 max-w-3xl text-[13px] text-sys-muted">For these, any precise probability would be invented. We give a qualitative assessment and the reasoning, and do not score them.</p>
        <div className="grid gap-2 md:grid-cols-2">
          {idx?.qualitative.map(q => (
            <div key={q.question} className="rounded-md border border-sys-border p-3">
              <div className="mb-1 flex flex-wrap items-center gap-2"><Pill>{q.horizon}</Pill><Pill tone="strong">{q.assessment}</Pill>
                <Link href={`/themes/${q.theme}`} className="ml-auto text-[11px] text-[#7db6f5] hover:underline">{q.theme_title} →</Link></div>
              <p className="text-[14px] text-sys-text">{q.question}</p>
              <p className="mt-1 text-[13px] text-sys-muted">{q.reason}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section title="How forecasts are made">
        <dl className="grid gap-3 text-[13px] md:grid-cols-2">
          {idx && Object.entries(idx.tiers).map(([k, v]) => (
            <div key={k} className="rounded-md border border-sys-border p-3"><dt className="mb-1 font-mono text-[11px] text-sys-text">Tier {k}</dt><dd className="text-sys-muted">{v}</dd></div>
          ))}
        </dl>
        <p className="mt-3 max-w-3xl text-[13px] text-sys-muted">{idx?.update_rule}</p>
      </Section>
    </div>
  )
}
