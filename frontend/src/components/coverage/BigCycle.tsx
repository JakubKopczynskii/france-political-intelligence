'use client'

import { useEffect, useState } from 'react'
import { BASE_PATH } from '@/lib/api'
import type { BigCycleFile, Ticker } from '@/lib/coverage/types'

/** Big Cycle context: measured numbers and the author's interpretation are shown separately; no score is computed. */
export function BigCyclePanel({ data, ticker, only }: { data: BigCycleFile; ticker: Ticker; only?: string[] }) {
  const dims = data.dimensions.filter(d => !only || only.includes(d.id))
  if (!dims.length) return null
  return (
    <div className="space-y-3">
      {dims.map(d => (
        <div key={d.id} className="rounded-md border border-sys-border bg-sys-surface p-3">
          <div className="text-[13px] font-medium text-sys-text">{d.label}</div>
          <p className="text-[12px] text-sys-muted">{d.question}</p>
          <div className="mt-2 grid gap-3 md:grid-cols-2">
            <div>
              <div className="sys-label mb-1">Measured</div>
              {d.measured.length === 0 ? <p className="text-[12px] text-sys-dim">Not measured: this project holds no indicator for it.</p> : (
                <ul className="space-y-1 text-[12px]">
                  {d.measured.map(m => (
                    <li key={m.id} title={m.read}>
                      <span className="text-[#cfcabd]">{m.label}:</span>{' '}
                      <span className="font-mono">{m.value != null ? `${m.value}${m.unit === '%' || m.unit === 'pp' ? (m.unit === '%' ? '%' : ' pp') : ''}` : ''}{m.change_1y != null ? `${m.value != null ? ', ' : ''}${m.change_1y > 0 ? '+' : ''}${m.change_1y} ${m.change_unit} over 1 year` : m.value == null ? 'n/a' : ''}</span>
                      <span className="ml-1 text-sys-dim">({m.as_of})</span>
                    </li>
                  ))}
                </ul>
              )}
              {d.not_collected.length > 0 && <p className="mt-2 text-[11px] text-sys-dim">Not collected: {d.not_collected.join('; ')}.</p>}
            </div>
            <div>
              <div className="sys-label mb-1">Interpretation for {ticker} <span className="normal-case text-sys-dim">(opinion, not data)</span></div>
              <p className="text-[12px] leading-relaxed text-[#cfcabd]">{d.interpretation[ticker]}</p>
            </div>
          </div>
        </div>
      ))}
      <p className="text-[11px] text-sys-dim">{data.notes[0]}</p>
    </div>
  )
}

export function BigCycleLoader({ ticker, only }: { ticker: Ticker; only: string[] }) {
  const [d, setD] = useState<BigCycleFile | null>(null)
  useEffect(() => { fetch(`${BASE_PATH}/data/coverage/bigcycle.json`).then(r => r.json()).then(setD).catch(() => setD(null)) }, [])
  return d ? <BigCyclePanel data={d} ticker={ticker} only={only} /> : null
}
