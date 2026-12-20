import Link from 'next/link'
import type { Forecast, SeriesEntry, Story, ThemeCard } from '@/lib/meridian/types'
import { fmtChange, fmtDate, fmtProb, fmtValue, LEVEL_TEXT } from '@/lib/meridian/format'
import { Card, ExtLink, Pill, ProbBar, Sparkline, TierBadge } from './ui'

export function StoryRow({ s, categories, themeTitles }: { s: Story; categories: Record<string, string>; themeTitles?: Record<string, string>; now?: number }) {
  return (
    <article className="border-b border-[#1a1a1a] py-4 first:pt-0">
      <div className="mb-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-sys-dim">
        <span className="font-medium text-sys-muted">{s.publisher}</span>
        <time dateTime={s.published_at} title={s.published_at}>{fmtDate(s.published_at)}</time>
        {s.information_type === 'official_release'
          ? <Pill tone="strong" title="Published by the institution itself: a primary source">Official release</Pill>
          : <Pill title="Reported by a publisher: a claim, not a verified fact">Reported</Pill>}
      </div>
      <h3 className="text-[15px] font-medium leading-snug text-sys-text">
        {s.story
          ? <Link href={`/intelligence/story?id=${s.id}`} className="hover:underline">{s.title}</Link>
          : <ExtLink href={s.url}>{s.title}</ExtLink>}
      </h3>
      {s.summary && !s.summary.trim().toLowerCase().startsWith(s.title.trim().toLowerCase()) && <p className="mt-1.5 text-[13px] leading-relaxed text-sys-muted">{s.summary}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {s.categories.slice(0, 2).map(c => <Pill key={c}>{categories[c] ?? c}</Pill>)}
        {s.regions.map(r => <Pill key={r}>{r}</Pill>)}
        {s.themes.map(t => (
          <Link key={t} href={`/themes/${t}`} className="font-mono text-[11px] uppercase tracking-wider text-[#7db6f5] hover:underline">
            → {themeTitles?.[t] ?? t}
          </Link>
        ))}
        {s.story && <span className="text-[11px] text-sys-muted"><ExtLink href={s.url}>source</ExtLink></span>}
        <span className="ml-auto font-mono text-[11px] text-sys-dim" title={Object.entries(s.significance_parts).map(([k, v]) => `${k}: ${v}`).join('\n')}>
          significance {Math.round(s.significance)}
        </span>
      </div>
      {s.also_reported_by.length > 0 && (
        <p className="mt-1.5 text-[11px] text-sys-dim">
          Also: {s.also_reported_by.map((r, i) => <span key={r.url}>{i > 0 && ', '}<ExtLink href={r.url}>{r.publisher}</ExtLink></span>)}
        </p>
      )}
    </article>
  )
}

export function ThemeTile({ t }: { t: ThemeCard }) {
  return (
    <Card href={`/themes/${t.slug}`} className="flex h-full flex-col">
      <div className="mb-2 flex items-center gap-2">
        {t.regions.map(r => <Pill key={r}>{r}</Pill>)}
        {t.n_stories > 0 && <span className="font-mono text-[11px] text-sys-dim">{t.n_stories} new item{t.n_stories > 1 ? 's' : ''}</span>}
      </div>
      <h3 className="text-[15px] font-medium leading-snug text-sys-text">{t.short_title}</h3>
      <p className="mt-2 line-clamp-3 text-[13px] leading-relaxed text-sys-muted">{t.at_a_glance}</p>
      <div className="mt-auto pt-3 text-[12px] text-sys-dim">
        {t.top_match?.case_card && (
          <div>
            <span className="text-sys-muted">Closest historical echo:</span> {t.top_match.case_card.title}{' '}
            <span className="whitespace-nowrap">({LEVEL_TEXT[t.top_match.level]?.toLowerCase()})</span>
          </div>
        )}
      </div>
    </Card>
  )
}

export function ForecastRow({ f }: { f: Forecast }) {
  const moved = f.first_probability != null && f.first_probability !== f.probability ? f.probability - f.first_probability : null
  return (
    <Link href={`/radar/${f.forecast_id}`} className="block rounded-md border border-sys-border bg-sys-surface p-4 transition-colors hover:border-[#3a3a3a] hover:bg-sys-elevated">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <TierBadge tier={f.tier} />
        <Pill>{f.horizon}</Pill>
        {f.experimental && <Pill tone="warning" title="Does not beat its baseline in backtests">Experimental</Pill>}
        {f.status && f.status !== 'open' && <Pill tone="strong">{f.status}</Pill>}
        <span className="ml-auto font-mono text-[11px] text-sys-dim">{f.forecast_id}</span>
      </div>
      <div className="flex items-start gap-4">
        <p className="flex-1 text-[14px] leading-snug text-sys-text">{f.question}</p>
        <div className="text-right">
          <div className="font-mono text-[22px] leading-none text-sys-text">{fmtProb(f.probability)}</div>
          {moved !== null && <div className="mt-1 font-mono text-[11px] text-sys-dim">{fmtChange(moved * 100, 'pp', 0)} since first</div>}
        </div>
      </div>
      <div className="mt-3"><ProbBar p={f.probability} baseline={f.baseline?.probability} /></div>
      <div className="mt-2 flex flex-wrap justify-between gap-2 text-[11px] text-sys-dim">
        <span>Baseline {fmtProb(f.baseline?.probability)} <span className="text-sys-dim">(tick)</span></span>
        <span>Resolves by {fmtDate(f.resolution_deadline)}</span>
      </div>
    </Link>
  )
}

export function SeriesTile({ s, compact = false }: { s: SeriesEntry; compact?: boolean }) {
  if (!s.available) {
    return (
      <div className="rounded-md border border-dashed border-sys-border p-3">
        <div className="text-[12px] text-sys-muted">{s.label}</div>
        <div className="mt-1 text-[11px] text-sys-dim">Unavailable on the last update.</div>
      </div>
    )
  }
  const pts = s.history ?? s.history_indexed ?? []
  const derived = s.redistribution !== 'full'
  return (
    <div className="rounded-md border border-sys-border bg-sys-surface p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="text-[12px] leading-tight text-sys-muted">{s.label}</div>
        {s.stale && <Pill tone="warning" title={`Last observation ${s.last_date}`}>stale</Pill>}
      </div>
      <div className="mt-2 flex items-end justify-between gap-3">
        <div>
          {derived ? (
            <div className="font-mono text-[18px] leading-none text-sys-text" title="Licence allows changes only, not levels">
              {fmtChange(s.change_1m, s.change_unit)}<span className="ml-1 text-[11px] text-sys-dim">1m</span>
            </div>
          ) : (
            <div className="font-mono text-[18px] leading-none text-sys-text">{fmtValue(s.value, s.unit)}</div>
          )}
          {!compact && (
            <div className="mt-1.5 font-mono text-[11px] text-sys-dim">
              {!derived && <>1m {fmtChange(s.change_1m, s.change_unit)} · </>}1y {fmtChange(s.change_1y, s.change_unit)}
            </div>
          )}
        </div>
        <Sparkline points={pts.slice(-60)} label={s.label} width={compact ? 70 : 90} height={28} />
      </div>
      <div className="mt-1.5 font-mono text-[11px] text-sys-dim">{fmtDate(s.last_date)}</div>
    </div>
  )
}
