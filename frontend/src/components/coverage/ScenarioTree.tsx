'use client'

import { useState } from 'react'
import type { ScenarioTemplate } from '@/lib/coverage/types'
import { Pill } from '@/components/meridian/ui'

const TONE: Record<string, 'good' | 'neutral' | 'warning' | 'critical'> = { Upside: 'good', Central: 'neutral', Downside: 'warning', 'Tail risk': 'critical' }
const KIND: Record<string, string> = { conditional: 'Conditional: depends on a decision not yet taken', speculative: 'Speculative: no known trigger' }

export function ScenarioTree({ label, tpl }: { label: string; tpl: ScenarioTemplate }) {
  const [open, setOpen] = useState(0)
  const s = tpl.scenarios[open]
  const orders: [string, string[]][] = [['First-order effects', tpl.chain.first_order], ['Second-order effects', tpl.chain.second_order], ['Third-order effects', tpl.chain.third_order]]
  return (
    <div className="rounded-md border border-sys-border bg-sys-surface p-4">
      <h3 className="mb-3 text-[15px] font-medium text-sys-text">{label}</h3>
      <ol className="mb-4 grid gap-2 md:grid-cols-3">
        {orders.map(([t, items], i) => (
          <li key={t} className="rounded-sm border border-[#1f1f1f] p-3">
            <div className="sys-label mb-1">{i + 1}. {t}</div>
            <ul className="list-disc space-y-1 pl-4 text-[13px] leading-relaxed text-[#d4d4d4]">{items.map(x => <li key={x}>{x}</li>)}</ul>
          </li>
        ))}
      </ol>
      <div className="mb-3 flex flex-wrap gap-1.5" role="tablist" aria-label="Scenarios">
        {tpl.scenarios.map((x, i) => (
          <button key={x.name} role="tab" aria-selected={open === i} onClick={() => setOpen(i)}
            className={`rounded-sm border px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider ${open === i ? 'border-[#5a5a5a] text-sys-text' : 'border-sys-border text-sys-muted hover:text-sys-text'}`}>{x.name}</button>
        ))}
      </div>
      {s && (
        <div role="tabpanel" className="space-y-2 text-[13px] leading-relaxed">
          <div className="flex flex-wrap gap-1.5"><Pill tone={TONE[s.name] ?? 'neutral'}>{s.name}</Pill><Pill>{KIND[s.kind] ?? s.kind}</Pill><Pill>{s.timeframe}</Pill></div>
          <p className="text-[#d4d4d4]">{s.description}</p>
          <p><span className="text-sys-muted">Trigger: </span>{s.trigger}</p>
          <p><span className="text-sys-muted">Would confirm it: </span>{s.confirm.join('; ')}</p>
          <p><span className="text-sys-muted">Would rule it out: </span>{s.invalidate.join('; ')}</p>
          <p><span className="text-sys-muted">What the library says: </span>{s.implication}</p>
        </div>
      )}
      <p className="mt-3 text-[11px] text-sys-dim">AI-assisted draft for review. Scenarios have no probabilities and no price targets; nothing here is confirmed news.</p>
    </div>
  )
}
