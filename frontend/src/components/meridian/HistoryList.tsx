'use client'

import Link from 'next/link'
import { useMemo, useState } from 'react'
import type { CaseCard, MechanismDetail } from '@/lib/meridian/types'
import { EvidenceBadge, Pill } from './ui'

const ERA_LABEL: Record<string, string> = {
  antiquity: 'Antiquity', medieval: 'Medieval', early_modern: 'Early modern',
  industrial: 'Industrial era', interwar: 'Interwar', postwar: 'Post-war', contemporary: 'Contemporary',
}

export function HistoryList({ cases, mechanisms, families }: { cases: CaseCard[]; mechanisms: MechanismDetail[]; families: Record<string, string> }) {
  const [family, setFamily] = useState('')
  const [mech, setMech] = useState('')
  const mechById = Object.fromEntries(mechanisms.map(m => [m.id, m]))
  const shown = useMemo(() => cases.filter(c =>
    (!mech || c.mechanisms.some(m => m.id === mech)) &&
    (!family || c.mechanisms.some(m => mechById[m.id]?.family === family))), [cases, mech, family, mechById])
  const sel = 'rounded border border-sys-border bg-sys-surface px-2 py-1.5 text-[13px] text-sys-text max-w-full'
  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-2">
        <select aria-label="Mechanism family" className={sel} value={family} onChange={e => { setFamily(e.target.value); setMech('') }}>
          <option value="">All mechanism families</option>
          {Object.entries(families).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select aria-label="Mechanism" className={sel} value={mech} onChange={e => setMech(e.target.value)}>
          <option value="">Any mechanism</option>
          {mechanisms.filter(m => !family || m.family === family).filter(m => cases.some(c => c.mechanisms.some(x => x.id === m.id)))
            .map(m => <option key={m.id} value={m.id}>{m.label}</option>)}
        </select>
        <span className="ml-auto font-mono text-[11px] text-sys-dim">{shown.length} of {cases.length} cases</span>
      </div>
      <ol className="relative ml-1 border-l border-sys-border pl-5">
        {shown.map(c => (
          <li key={c.slug} className="relative mb-4">
            <span className="absolute -left-[25px] top-4 h-2 w-2 rounded-full border border-sys-bg bg-[#338ced]" aria-hidden />
            <Link href={`/history/${c.slug}`} className="block rounded-md border border-sys-border bg-sys-surface p-4 transition-colors hover:border-[#3a3a3a] hover:bg-sys-elevated">
              <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px] text-sys-dim">
                <span className="font-mono text-sys-muted">{c.period.display}</span>
                <span>· {ERA_LABEL[c.era] ?? c.era}</span>
                <span>· {c.regions.join(', ')}</span>
              </div>
              {c.image && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={c.image.url} alt="" loading="lazy" className="float-right mb-2 ml-3 h-16 w-20 rounded object-cover md:h-24 md:w-36" />
              )}
              <h3 className="text-[15px] font-medium text-sys-text">{c.title}</h3>
              <p className="mt-1.5 line-clamp-3 text-[13px] leading-relaxed text-sys-muted">{c.summary}</p>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <EvidenceBadge level={c.evidence} />
                {c.review.status === 'ai_assisted_draft' && <Pill tone="warning">Draft</Pill>}
                {c.mechanisms.filter(m => m.role === 'primary').map(m => <Pill key={m.id}>{mechById[m.id]?.label ?? m.id}</Pill>)}
              </div>
            </Link>
          </li>
        ))}
      </ol>
    </div>
  )
}
