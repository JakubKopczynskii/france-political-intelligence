import type { Metadata } from 'next'
import { readData } from '@/lib/meridian/data'
import type { Intelligence, ThemeCard } from '@/lib/meridian/types'
import { PageHeader, Section, Pill } from '@/components/meridian/ui'
import { IntelFeed } from '@/components/meridian/IntelFeed'
import { fmtDateTime } from '@/lib/meridian/format'

export const metadata: Metadata = { title: "Today's Intelligence" }

export default function IntelligencePage() {
  const intel = readData<Intelligence>('intelligence.json')
  const themes = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  const themeTitles = Object.fromEntries(themes.map(t => [t.slug, t.short_title]))
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Today's Intelligence" title="Economic developments, ranked by significance"
        intro="Official central-bank and government releases from the last 14 days, plus economic headlines from news publishers from the last 3 days, grouped when several sources cover the same event. Open an item for its themes, exposed stocks and historical parallels. French press coverage is under France 2027 → News. Ranking is a transparent formula, not an editorial judgement — hover a score to see its parts.">
        {intel && <p className="mt-2 font-mono text-[11px] text-sys-dim">Collected {fmtDateTime(intel.generated_at)}</p>}
      </PageHeader>
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div>
          {intel ? <IntelFeed stories={intel.stories} categories={intel.categories} regions={intel.regions} themeTitles={themeTitles}
            now={new Date(intel.generated_at).getTime()} /> : <p className="text-sys-muted">No data published yet.</p>}
        </div>
        <aside className="text-[13px] leading-relaxed text-sys-muted">
          <Section kicker="Sources" title="Feeds on the last update">
            <ul className="grid gap-1.5">
              {intel?.feeds.map(f => (
                <li key={f.id} className="flex items-center justify-between gap-2">
                  <span>{f.publisher}</span>
                  {f.ok ? <span className="font-mono text-[11px] text-sys-dim">{f.items} items</span> : <Pill tone="critical">failed</Pill>}
                </li>
              ))}
            </ul>
          </Section>
          <Section kicker="Method" title="How items are ranked">
            <div className="grid gap-3 text-[12px]">
              {intel && Object.entries(intel.method).map(([k, v]) => (
                <div key={k}><div className="sys-label mb-1">{k}</div><p>{v}</p></div>
              ))}
            </div>
          </Section>
        </aside>
      </div>
    </div>
  )
}
