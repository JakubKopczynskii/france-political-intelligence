import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { Intelligence, StoryInsight, ThemeCard } from '@/lib/meridian/types'
import { PageHeader } from '@/components/meridian/ui'
import { ThemeTile } from '@/components/meridian/cards'

export const metadata: Metadata = { title: 'Themes' }

export default function ThemesPage() {
  const themes = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  const press = readData<{ articles: { id: number; title: string; story?: StoryInsight | null }[] }>('api/news.json')?.articles ?? []
  const official = readData<Intelligence>('intelligence.json')?.stories ?? []
  const items = [
    ...press.map(a => ({ href: `/france/news/story?id=${a.id}`, title: a.title, themes: a.story?.other_themes ?? [] })),
    ...official.map(s => ({ href: `/intelligence/story?id=${s.id}`, title: s.title, themes: s.story?.other_themes ?? [] })),
  ]
  // Group by topic name, busiest first.
  const groups = new Map<string, { name: string; items: typeof items }>()
  for (const item of items) {
    for (const name of item.themes) {
      const key = name.toLowerCase()
      if (!groups.has(key)) groups.set(key, { name, items: [] })
      groups.get(key)!.items.push(item)
    }
  }
  const emerging = Array.from(groups.values()).sort((a, b) => b.items.length - a.items.length).slice(0, 12)
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Themes" title="The stories behind the headlines"
        intro="A theme is a lasting economic situation that many news items feed into. Each one links today's data and news to historical parallels, scenarios, market estimates and forecasts." />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{themes.map(t => <ThemeTile key={t.slug} t={t} />)}</div>
      {emerging.length > 0 && (
        <section id="emerging" className="mt-10 scroll-mt-20">
          <h2 className="border-b border-sys-border pb-2 text-[16px] font-medium text-sys-text">Other themes in the news</h2>
          <p className="mt-2 max-w-3xl text-[13px] text-sys-muted">Matched from recent stories by keyword. They have no data, scenarios or forecasts attached until promoted to a full theme.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {emerging.map(g => (
              <div key={g.name} className="rounded-md border border-sys-border bg-sys-surface p-4">
                <h3 className="text-[14px] font-medium text-sys-text">{g.name} <span className="text-[12px] text-sys-dim">· {g.items.length}</span></h3>
                <ul className="mt-2 grid gap-1.5 text-[12px]">
                  {g.items.slice(0, 4).map(i => <li key={i.href}><Link href={i.href} className="text-sys-muted hover:text-sys-text hover:underline">{i.title}</Link></li>)}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
