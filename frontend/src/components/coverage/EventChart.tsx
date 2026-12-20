'use client'

import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Observation } from '@/lib/coverage/types'
import { BENCH_LABEL, CHART_HORIZONS } from './format'

/** Observed history only: both lines start at 100 on the close before the event day. Never a forecast. */
export function EventChart({ obs, primary }: { obs: Observation; primary: string }) {
  const [h, setH] = useState(1)
  const beta = obs.market_models[primary]?.beta
  const maxK = CHART_HORIZONS[h].k
  const rows = obs.path
    .filter(p => p.k <= maxK + 2)
    .map(p => {
      const b = typeof p[primary] === 'number' ? (p[primary] as number) : null
      return {
        k: p.k, date: p.date, stock: p.stock, bench: b,
        adjusted: b !== null && beta !== undefined ? Number((100 + (p.stock - 100) - beta * (b - 100)).toFixed(2)) : null,
      }
    })
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5" role="group" aria-label="Chart horizon">
        {CHART_HORIZONS.map((c, i) => (
          <button key={c.label} onClick={() => setH(i)} aria-pressed={h === i}
            className={`rounded-sm border px-2 py-1 font-mono text-[11px] uppercase tracking-wider ${h === i ? 'border-[#5a5a5a] text-sys-text' : 'border-sys-border text-sys-muted hover:text-sys-text'}`}>
            {c.label}
          </button>
        ))}
      </div>
      <div className="h-[220px] w-full" role="img" aria-label={`Indexed price path for ${obs.ticker} around ${obs.event_day}, 100 at the base close`}>
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ top: 6, right: 8, bottom: 0, left: -12 }}>
            <CartesianGrid stroke="#1d1d1d" vertical={false} />
            <XAxis dataKey="k" tick={{ fill: '#8c8c8c', fontSize: 11 }} tickLine={false} axisLine={{ stroke: '#262626' }} type="number" domain={['dataMin', 'dataMax']}
              label={{ value: 'trading days from event day', position: 'insideBottom', offset: -2, fill: '#808080', fontSize: 10 }} />
            <YAxis tick={{ fill: '#8c8c8c', fontSize: 11 }} tickLine={false} axisLine={false} domain={['auto', 'auto']} />
            <Tooltip contentStyle={{ background: '#101010', border: '1px solid #262626', fontSize: 12 }} labelFormatter={(k) => `Day ${k}`} />
            <ReferenceLine x={0} stroke="#fbb315" strokeDasharray="3 3" />
            <ReferenceLine y={100} stroke="#3a3a3a" />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Line type="monotone" dataKey="stock" name={obs.ticker} stroke="#f5f5f5" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="bench" name={BENCH_LABEL[primary] ?? primary} stroke="#338ced" strokeWidth={1.5} dot={false} strokeDasharray="4 3" isAnimationActive={false} />
            <Line type="monotone" dataKey="adjusted" name="Benchmark-adjusted" stroke="#5fd66f" strokeWidth={1.5} dot={false} strokeDasharray="1 3" isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-[11px] text-sys-dim">
        Observed history, 100 = close before the event day. Dotted green = stock − β × benchmark (β {beta !== undefined ? beta.toFixed(2) : 'n/a'}, estimated before the event). Yellow line = event day.
      </p>
    </div>
  )
}
