import type { Metadata } from 'next'
import { readData } from '@/lib/meridian/data'
import type { ThemeCard } from '@/lib/meridian/types'
import { PageHeader } from '@/components/meridian/ui'
import { ThemeTile } from '@/components/meridian/cards'

export const metadata: Metadata = { title: 'Themes' }

export default function ThemesPage() {
  const themes = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Themes" title="The stories behind the headlines"
        intro="A theme is a lasting economic situation that many news items feed into. Each one links today's data and news to historical parallels, scenarios, market estimates and forecasts." />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{themes.map(t => <ThemeTile key={t.slug} t={t} />)}</div>
    </div>
  )
}
