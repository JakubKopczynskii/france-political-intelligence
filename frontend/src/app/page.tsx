import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { ForecastIndex, Intelligence, Manifest, Markets, ThemeCard } from '@/lib/meridian/types'
import { Section, Empty } from '@/components/meridian/ui'
import { ForecastRow, SeriesTile, StoryRow, ThemeTile } from '@/components/meridian/cards'
import { fmtDateTime } from '@/lib/meridian/format'

const KEY_SERIES = ['us_10y', 'uk_10y', 'ea_10y_aaa', 'brent', 'eurusd', 'gbpusd', 'spx', 'gold']

export default function Overview() {
  const manifest = readData<Manifest>('manifest.json')
  const intel = readData<Intelligence>('intelligence.json')
  const themes = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes ?? []
  const forecasts = readData<ForecastIndex>('forecasts/index.json')
  const markets = readData<Markets>('markets.json')
  const now = manifest ? new Date(manifest.generated_at).getTime() : Date.now()
  const themeTitles = Object.fromEntries(themes.map(t => [t.slug, t.short_title]))
  const open = (forecasts?.forecasts ?? []).filter(f => f.status === 'open')
  const series = KEY_SERIES.map(id => markets?.series.find(s => s.id === id)).filter(Boolean)

  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <div className="mb-8 md:mb-12">
        <div className="sys-label mb-2">{manifest ? `Updated ${fmtDateTime(manifest.generated_at)}` : 'No data yet'}</div>
        <h1 className="max-w-3xl text-[26px] font-medium leading-tight md:text-[36px]">
          What is happening in the world economy, what history suggests, and how confident anyone should be.
        </h1>
        <p className="mt-4 max-w-2xl text-[14px] leading-relaxed text-sys-muted">
          Official sources first. Every probability shows its method and baseline, and is recorded publicly before the outcome is known.
          Historical parallels describe shared mechanisms, not destinies.
        </p>
      </div>

      <section aria-label="Company Brief" className="mb-8 rounded-md border border-sys-border bg-sys-surface p-4 md:mb-10 md:p-5">
        <div className="sys-label mb-2">Company Brief</div>
        <p className="mb-3 max-w-2xl text-[14px] text-sys-muted">The situation, what may be reported next, and the evidence, for three companies. Thirty seconds to read.</p>
        <div className="flex flex-wrap gap-2">
          {[['NVDA', 'NVIDIA'], ['AAPL', 'Apple'], ['MBG.DE', 'Mercedes-Benz']].map(([t, n]) => (
            <Link key={t} href={`/coverage?c=${t}`} className="rounded-md border border-sys-border px-3 py-2 text-[13px] hover:bg-sys-elevated">{n} <span className="font-mono text-[11px] text-sys-dim">{t}</span></Link>))}
          <Link href="/news-evolution/backtest" className="rounded-md px-3 py-2 text-[13px] text-[#7db6f5] hover:underline">View backtest →</Link>
        </div>
      </section>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-10">
        <div>
          <Section kicker="Today's Intelligence" title="Most significant developments" right={<Link href="/intelligence" className="hover:text-sys-text">All items →</Link>}>
            {intel?.stories.length ? intel.stories.slice(0, 6).map(s => <StoryRow key={s.id} s={s} categories={intel.categories} themeTitles={themeTitles} now={now} />)
              : <Empty>No items in the last 14 days from the monitored official feeds.</Empty>}
          </Section>

          <Section kicker="Themes" title="What we are tracking" right={<Link href="/themes" className="hover:text-sys-text">All themes →</Link>}>
            <div className="grid gap-3 sm:grid-cols-2">
              {themes.map(t => <ThemeTile key={t.slug} t={t} />)}
            </div>
          </Section>
        </div>

        <aside>
          <Section kicker="Probability Radar" title="Open forecasts" right={<Link href="/radar" className="hover:text-sys-text">Radar →</Link>}>
            <div className="grid gap-3">
              {open.length ? open.map(f => <ForecastRow key={f.forecast_id} f={f} />) : <Empty>No open forecasts.</Empty>}
            </div>
            <p className="mt-3 text-[12px] leading-relaxed text-sys-dim">
              Probability is not confidence: each forecast also states how much its method can be trusted. Fewer than 30 resolved forecasts means the track record says little yet.
            </p>
          </Section>

          <Section kicker="Markets" title="Key prices" right={<Link href="/markets" className="hover:text-sys-text">Market impact →</Link>}>
            <div className="grid grid-cols-2 gap-2">
              {series.map(s => <SeriesTile key={s!.id} s={s!} compact />)}
            </div>
            <p className="mt-2 text-[11px] text-sys-dim">{markets?.notes.derived_only}</p>
          </Section>
        </aside>
      </div>
    </div>
  )
}
