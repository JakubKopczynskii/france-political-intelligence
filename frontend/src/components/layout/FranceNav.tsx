'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { STATIC_MODE } from '@/lib/api'

const ITEMS = [
  { href: '/france', label: 'Overview' },
  { href: '/france/election', label: 'Election 2027' },
  { href: '/france/scenarios', label: 'Political scenarios' },
  { href: '/france/news', label: 'News' },
  { href: '/france/companies', label: 'CAC 40' },
  { href: '/france/portfolio', label: 'Demo portfolio' },
  { href: '/france/stress-test', label: 'Stress test' },
  { href: '/france/ecb', label: 'ECB' },
  { href: '/france/methodology', label: 'Methods' },
]

export function FranceNav() {
  const pathname = (usePathname() || '').replace(/\/$/, '')
  return (
    <div className="border-b border-sys-border bg-sys-bg">
      <div className="mx-auto max-w-[1280px] px-4 md:px-6">
        <div className="flex items-center gap-3 pt-3">
          <span className="sys-label">France 2027 module</span>
          {STATIC_MODE && (
            <span className="font-mono text-[10px] uppercase tracking-wider text-sys-dim">Read-only snapshot · demo portfolio only</span>
          )}
        </div>
        <nav aria-label="France module" className="-mx-1 flex gap-1 overflow-x-auto py-2">
          {ITEMS.map(i => {
            const active = i.href === '/france' ? pathname === '/france' : pathname.startsWith(i.href)
            return (
              <Link key={i.href} href={i.href}
                className={`whitespace-nowrap rounded px-2.5 py-1.5 text-[12px] ${active ? 'bg-sys-elevated text-sys-text' : 'text-sys-muted hover:text-sys-text'}`}>
                {i.label}
              </Link>
            )
          })}
        </nav>
      </div>
    </div>
  )
}
