import Link from 'next/link'
import type { ReactNode } from 'react'
import { fmtProb } from '@/lib/meridian/format'

export function PageHeader({ kicker, title, intro, children }: { kicker: string; title: string; intro?: ReactNode; children?: ReactNode }) {
  return (
    <header className="mb-6 md:mb-8">
      <div className="sys-label mb-2">{kicker}</div>
      <h1 className="text-[22px] md:text-[28px] font-medium leading-tight text-sys-text">{title}</h1>
      {intro && <p className="mt-3 max-w-3xl text-[14px] leading-relaxed text-sys-muted">{intro}</p>}
      {children}
    </header>
  )
}

export function Section({ title, kicker, right, children, id }: { title?: string; kicker?: string; right?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section id={id} className="mb-8 md:mb-10 scroll-mt-28">
      {(title || kicker) && (
        <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 mb-3 border-b border-sys-border pb-2">
          <div>
            {kicker && <div className="sys-label mb-1">{kicker}</div>}
            {title && <h2 className="text-[15px] md:text-[16px] font-medium text-sys-text">{title}</h2>}
          </div>
          {right && <div className="text-[12px] text-sys-muted">{right}</div>}
        </div>
      )}
      {children}
    </section>
  )
}

export function Card({ children, className = '', href }: { children: ReactNode; className?: string; href?: string }) {
  const cls = `block rounded-md border border-sys-border bg-sys-surface p-4 ${href ? 'transition-colors hover:border-[#3a3a3a] hover:bg-sys-elevated' : ''} ${className}`
  return href ? <Link href={href} className={cls}>{children}</Link> : <div className={cls}>{children}</div>
}

export function Pill({ children, tone = 'neutral', title }: { children: ReactNode; tone?: 'neutral' | 'strong' | 'good' | 'warning' | 'critical' | 'info'; title?: string }) {
  const tones: Record<string, string> = {
    neutral: 'border-sys-border text-sys-muted',
    strong: 'border-[#5a5a5a] text-sys-text',
    good: 'border-[#0aac23]/50 text-[#5fd66f]',
    warning: 'border-[#fbb315]/50 text-[#fbc94f]',
    critical: 'border-[#dc3c3d]/60 text-[#f08788]',
    info: 'border-[#338ced]/50 text-[#7db6f5]',
  }
  return (
    <span title={title} className={`inline-flex max-w-full items-center gap-1 rounded-sm border px-1.5 py-0.5 font-mono text-[11px] uppercase tracking-wider ${tones[tone]}`}>
      {children}
    </span>
  )
}

export function EvidenceBadge({ level }: { level?: string }) {
  if (!level) return null
  const tone = level === 'high' ? 'strong' : level === 'medium' ? 'neutral' : 'warning'
  return <Pill tone={tone} title="Strength of the evidence behind this text, as stated by the cited sources">Evidence: {level}</Pill>
}

export function LevelBadge({ level }: { level: string }) {
  const tone = level === 'strong' ? 'strong' : level === 'partial' ? 'neutral' : 'neutral'
  return <Pill tone={tone}>{level} match</Pill>
}

export function TierBadge({ tier }: { tier: string }) {
  const label: Record<string, string> = { A: 'Tier A · model', B: 'Tier B · reference class', C: 'Tier C · market', D: 'Tier D · qualitative' }
  return <Pill tone="info" title="Forecast tier: how the number was produced">{label[tier] ?? tier}</Pill>
}

export function DraftNotice({ review }: { review?: { status: string; note?: string; date?: string } }) {
  if (!review || review.status !== 'ai_assisted_draft') return null
  return (
    <div className="mb-6 rounded-md border border-[#fbb315]/40 bg-[#fbb315]/[0.06] px-4 py-3 text-[13px] leading-relaxed text-[#e9d29a]">
      <span className="font-mono text-[11px] uppercase tracking-wider text-[#fbc94f]">⚠ Draft — not yet reviewed</span>
      <p className="mt-1">{review.note ?? 'Drafted with AI assistance. Citations have not yet been independently checked.'}</p>
    </div>
  )
}

/** Horizontal probability bar with an optional baseline tick. Values are whole percentages. */
export function ProbBar({ p, baseline, label }: { p: number; baseline?: number | null; label?: string }) {
  const pct = Math.round(p * 100)
  return (
    <div className="w-full" role="img" aria-label={`${label ?? 'Probability'} ${pct}%${baseline != null ? `, baseline ${Math.round(baseline * 100)}%` : ''}`}>
      <div className="relative h-[6px] w-full rounded-full bg-[#1d1d1d]">
        <div className="absolute inset-y-0 left-0 rounded-full bg-[#338ced]" style={{ width: `${pct}%` }} />
        {baseline != null && (
          <div className="absolute -top-[3px] h-[12px] w-[2px] bg-sys-text" style={{ left: `calc(${Math.round(baseline * 100)}% - 1px)` }} title={`Baseline ${fmtProb(baseline)}`} />
        )}
      </div>
    </div>
  )
}

/** Single-series sparkline. No axes: it shows shape; the numbers sit next to it. */
export function Sparkline({ points, width = 120, height = 32, label }: { points: [string, number][]; width?: number; height?: number; label: string }) {
  if (!points || points.length < 2) return null
  const vals = points.map(p => p[1])
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const span = max - min || 1
  const step = width / (points.length - 1)
  const d = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${(i * step).toFixed(1)},${(height - 3 - ((p[1] - min) / span) * (height - 6)).toFixed(1)}`).join(' ')
  const last = points[points.length - 1]
  const lx = (points.length - 1) * step
  const ly = height - 3 - ((last[1] - min) / span) * (height - 6)
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${label}: ${points[0][0]} to ${last[0]}`} className="overflow-visible">
      <title>{`${label}: ${points[0][0]} → ${last[0]}`}</title>
      <path d={d} fill="none" stroke="#338ced" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={lx} cy={ly} r={2.5} fill="#338ced" stroke="#101010" strokeWidth={1.5} />
    </svg>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-md border border-dashed border-sys-border px-4 py-6 text-center text-[13px] text-sys-dim">{children}</div>
}

export function Prose({ children }: { children: ReactNode }) {
  return <div className="max-w-3xl text-[14px] leading-[1.7] text-[#d4d4d4] [&_p+p]:mt-3">{children}</div>
}

export function KV({ k, v }: { k: ReactNode; v: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-[#1a1a1a] py-1.5 text-[13px]">
      <span className="text-sys-muted">{k}</span>
      <span className="text-right font-mono text-sys-text">{v}</span>
    </div>
  )
}

export function TableWrap({ children }: { children: ReactNode }) {
  return <div className="-mx-4 overflow-x-auto px-4 md:mx-0 md:px-0">{children}</div>
}

export function ExtLink({ href, children }: { href: string; children: ReactNode }) {
  const safe = /^https:\/\//.test(href) ? href : undefined
  if (!safe) return <span>{children}</span>
  return (
    <a href={safe} target="_blank" rel="noopener noreferrer" className="underline decoration-[#3a3a3a] underline-offset-2 hover:decoration-sys-text">
      {children}
    </a>
  )
}
