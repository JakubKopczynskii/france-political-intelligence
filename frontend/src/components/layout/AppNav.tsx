'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import {
  Activity, BookOpen, Compass, Gauge, GitBranch, History, Home, LineChart, MoreHorizontal, Newspaper, Target, X, Database, Flag,
} from 'lucide-react'

const PRIMARY = [
  { href: '/', label: 'Overview', short: 'Home', icon: Home },
  { href: '/intelligence', label: "Today's Intelligence", short: 'Today', icon: Newspaper },
  { href: '/radar', label: 'Probability Radar', short: 'Radar', icon: Target },
  { href: '/history', label: 'Historical Echoes', short: 'History', icon: History },
  { href: '/coverage', label: 'Stocks in the News', short: 'Stocks', icon: LineChart },
  { href: '/news-evolution', label: 'News Evolution', short: 'Next', icon: LineChart },
  { href: '/markets', label: 'Market Impact', short: 'Markets', icon: LineChart },
  { href: '/scenarios', label: 'Economic Scenarios', short: 'Scenarios', icon: GitBranch },
  { href: '/tracker', label: 'Prediction Tracker', short: 'Tracker', icon: Gauge },
]

const SECONDARY = [
  { href: '/france/news', label: 'French news', icon: Newspaper },
  { href: '/themes', label: 'Themes', icon: Compass },
  { href: '/france', label: 'France 2027 module', icon: Flag },
  { href: '/methodology', label: 'Methodology', icon: BookOpen },
  { href: '/sources', label: 'Data sources', icon: Database },
]

// Mobile bottom bar: four destinations plus "More".
const MOBILE = [PRIMARY[0], PRIMARY[1], PRIMARY[2], PRIMARY[3]]

function isActive(pathname: string, href: string) {
  const p = pathname.replace(/\/$/, '') || '/'
  return href === '/' ? p === '/' : p === href || p.startsWith(`${href}/`)
}

export function AppNav() {
  const pathname = usePathname() || '/'
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [pathname])

  return (
    <>
      {/* Top bar */}
      <header className="sticky top-0 z-30 border-b border-sys-border bg-sys-bg/95 backdrop-blur">
        <div className="mx-auto flex h-[52px] md:h-[56px] max-w-[1280px] items-center gap-6 px-4 md:px-6">
          <Link href="/" className="flex shrink-0 items-center gap-2">
            <Activity size={16} className="text-sys-text" aria-hidden />
            <span className="text-[14px] font-medium tracking-tight text-sys-text">Meridian</span>
            <span className="hidden sm:inline font-mono text-[11px] uppercase tracking-widest text-sys-dim">Economic intelligence</span>
          </Link>
          <nav aria-label="Main" className="hidden lg:flex flex-1 items-center gap-1 overflow-x-auto">
            {PRIMARY.slice(1).map(({ href, short, label }) => (
              <Link key={href} href={href} title={label}
                className={`whitespace-nowrap rounded px-2.5 py-1.5 text-[13px] transition-colors ${isActive(pathname, href) ? 'bg-sys-elevated text-sys-text' : 'text-sys-muted hover:text-sys-text'}`}>
                {short}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <Link href="/france" className={`hidden lg:inline whitespace-nowrap rounded px-2.5 py-1.5 text-[13px] ${isActive(pathname, '/france') ? 'bg-sys-elevated text-sys-text' : 'text-sys-muted hover:text-sys-text'}`}>France 2027</Link>
            <button onClick={() => setOpen(true)} aria-label="More sections" className="hidden md:inline-flex lg:hidden items-center gap-1 rounded px-2.5 py-1.5 text-[13px] text-sys-muted hover:text-sys-text">
              <MoreHorizontal size={16} /> Menu
            </button>
            <button onClick={() => setOpen(true)} aria-label="More sections" className="hidden lg:inline-flex items-center rounded p-1.5 text-sys-muted hover:text-sys-text">
              <MoreHorizontal size={16} />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile bottom tab bar */}
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 border-t border-sys-border bg-sys-bg/95 backdrop-blur md:hidden" style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        <div className="grid grid-cols-5">
          {MOBILE.map(({ href, short, icon: Icon }) => {
            const active = isActive(pathname, href)
            return (
              <Link key={href} href={href} className={`flex flex-col items-center gap-1 py-2 text-[11px] ${active ? 'text-sys-text' : 'text-sys-dim'}`} aria-current={active ? 'page' : undefined}>
                <Icon size={18} aria-hidden />
                {short}
              </Link>
            )
          })}
          <button onClick={() => setOpen(true)} className="flex flex-col items-center gap-1 py-2 text-[11px] text-sys-dim" aria-label="More sections">
            <MoreHorizontal size={18} aria-hidden />
            More
          </button>
        </div>
      </nav>

      {/* "More" sheet */}
      {open && (
        <div className="fixed inset-0 z-40" role="dialog" aria-modal="true" aria-label="All sections">
          <button className="absolute inset-0 bg-black/70" onClick={() => setOpen(false)} aria-label="Close menu" />
          <div className="absolute inset-x-0 bottom-0 max-h-[85vh] overflow-y-auto rounded-t-xl border-t border-sys-border bg-sys-surface p-4 md:inset-x-auto md:right-4 md:top-14 md:bottom-auto md:w-[320px] md:rounded-xl md:border" style={{ paddingBottom: 'calc(1rem + env(safe-area-inset-bottom))' }}>
            <div className="mb-3 flex items-center justify-between">
              <span className="sys-label">All sections</span>
              <button onClick={() => setOpen(false)} aria-label="Close" className="p-1 text-sys-muted hover:text-sys-text"><X size={16} /></button>
            </div>
            <ul className="grid gap-1">
              {[...PRIMARY, ...SECONDARY].map(({ href, label, icon: Icon }) => (
                <li key={href}>
                  <Link href={href} className={`flex items-center gap-3 rounded px-3 py-2.5 text-[14px] ${isActive(pathname, href) ? 'bg-sys-elevated text-sys-text' : 'text-sys-muted hover:bg-sys-elevated hover:text-sys-text'}`}>
                    <Icon size={16} aria-hidden /> {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </>
  )
}
