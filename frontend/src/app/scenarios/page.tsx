import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { Markets, ThemeCard, ThemeDetail } from '@/lib/meridian/types'
import { PageHeader, Section } from '@/components/meridian/ui'
import { ScenarioGrid } from '@/components/meridian/analysis'

export const metadata: Metadata = { title: 'Economic Scenarios' }

export default function ScenariosPage() {
  const cards = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  const themes = cards.map(c => readData<ThemeDetail>(`themes/${c.slug}.json`)).filter((t): t is ThemeDetail => !!t)
  const markets = readData<Markets>('markets.json')
  const labels = Object.fromEntries((markets?.series ?? []).map(s => [s.id, s.label]))
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Economic Scenarios" title="Upside, central and downside paths for each theme"
        intro="Every step in a scenario is labelled: observed (already in the data), historical (it happened in a comparable episode) or assumption (a judgement). Likelihood is given in words because a scenario is a story, not an event that can be scored.">
        <p className="mt-3 text-[12px] text-sys-dim">Looking for the France 2027 political scenarios? They are now at <Link href="/france/scenarios" className="text-sys-muted underline">France 2027 → Political scenarios</Link>.</p>
      </PageHeader>
      {themes.map(t => (
        <Section key={t.slug} title={t.title} right={<Link href={`/themes/${t.slug}#investor`} className="hover:text-sys-text">Market impact →</Link>}>
          <ScenarioGrid scenarios={t.scenarios} seriesLabels={labels} />
        </Section>
      ))}
    </div>
  )
}
