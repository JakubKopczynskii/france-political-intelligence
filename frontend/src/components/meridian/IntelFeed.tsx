'use client'

import { useMemo, useState } from 'react'
import type { Story } from '@/lib/meridian/types'
import { StoryRow } from './cards'
import { Empty } from './ui'

export function IntelFeed({ stories, categories, regions, themeTitles, now }: {
  stories: Story[]; categories: Record<string, string>; regions: Record<string, string>; themeTitles: Record<string, string>; now: number
}) {
  const [region, setRegion] = useState('')
  const [category, setCategory] = useState('')
  const [theme, setTheme] = useState('')
  const [officialOnly, setOfficialOnly] = useState(false)
  const shown = useMemo(() => stories.filter(s =>
    (!region || s.regions.includes(region)) && (!category || s.categories.includes(category)) &&
    (!theme || s.themes.includes(theme)) && (!officialOnly || s.information_type === 'official_release')), [stories, region, category, theme, officialOnly])
  const usedRegions = Object.keys(regions).filter(r => stories.some(s => s.regions.includes(r)))
  const usedCats = Object.keys(categories).filter(c => stories.some(s => s.categories.includes(c)))
  const usedThemes = Object.keys(themeTitles).filter(t => stories.some(s => s.themes.includes(t)))
  const sel = 'rounded border border-sys-border bg-sys-surface px-2 py-1.5 text-[13px] text-sys-text'
  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-2">
        <select aria-label="Region" className={sel} value={region} onChange={e => setRegion(e.target.value)}>
          <option value="">All regions</option>
          {usedRegions.map(r => <option key={r} value={r}>{regions[r]}</option>)}
        </select>
        <select aria-label="Category" className={sel} value={category} onChange={e => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {usedCats.map(c => <option key={c} value={c}>{categories[c]}</option>)}
        </select>
        <select aria-label="Theme" className={sel} value={theme} onChange={e => setTheme(e.target.value)}>
          <option value="">All themes</option>
          {usedThemes.map(t => <option key={t} value={t}>{themeTitles[t]}</option>)}
        </select>
        <label className="flex items-center gap-2 text-[13px] text-sys-muted">
          <input type="checkbox" checked={officialOnly} onChange={e => setOfficialOnly(e.target.checked)} /> Official releases only
        </label>
        <span className="ml-auto font-mono text-[11px] text-sys-dim">{shown.length} of {stories.length}</span>
      </div>
      {shown.length ? shown.map(s => <StoryRow key={s.id} s={s} categories={categories} themeTitles={themeTitles} now={now} />)
        : <Empty>Nothing matches these filters.</Empty>}
    </div>
  )
}
