'use client'

import { useEffect, useState, type ReactNode } from 'react'

const LAYERS = [
  { id: 'glance', label: 'At a glance', hint: 'Plain-English summary' },
  { id: 'investor', label: 'Investor view', hint: 'Scenarios and market impact' },
  { id: 'research', label: 'Research view', hint: 'Methods, evidence and history' },
] as const

type LayerId = (typeof LAYERS)[number]['id']

/** Three depths of the same page. Content is rendered on the server; this only switches what is visible. */
export function Layers({ glance, investor, research }: { glance: ReactNode; investor: ReactNode; research: ReactNode }) {
  const [layer, setLayer] = useState<LayerId>('glance')
  useEffect(() => {
    const h = window.location.hash.replace('#', '')
    if (LAYERS.some(l => l.id === h)) setLayer(h as LayerId)
  }, [])
  const choose = (id: LayerId) => {
    setLayer(id)
    history.replaceState(null, '', `#${id}`)
  }
  return (
    <div>
      <div role="tablist" aria-label="Level of detail" className="sticky top-[52px] md:top-[56px] z-20 -mx-4 mb-6 flex gap-1 overflow-x-auto border-b border-sys-border bg-sys-bg/95 px-4 backdrop-blur md:mx-0 md:px-0">
        {LAYERS.map(l => (
          <button
            key={l.id}
            role="tab"
            aria-selected={layer === l.id}
            onClick={() => choose(l.id)}
            title={l.hint}
            className={`whitespace-nowrap border-b-2 px-3 py-3 text-[13px] transition-colors ${layer === l.id ? 'border-sys-text text-sys-text' : 'border-transparent text-sys-dim hover:text-sys-muted'}`}
          >
            {l.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" hidden={layer !== 'glance'}>{glance}</div>
      <div role="tabpanel" hidden={layer !== 'investor'}>{investor}</div>
      <div role="tabpanel" hidden={layer !== 'research'}>{research}</div>
    </div>
  )
}
