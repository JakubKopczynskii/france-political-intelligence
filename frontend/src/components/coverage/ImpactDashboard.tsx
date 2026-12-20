'use client'

import { useState } from 'react'
import type { Direction, DirectionImpact, Impact, Ticker } from '@/lib/coverage/types'
import { Pill, TableWrap, TierBadge } from '@/components/meridian/ui'
import { COMPANY_NAME, HORIZON_ORDER, fp, tone } from './format'

const SHOWN = ['d1', 'd5', 'c30', 'c90', 'c180', 'c365']

function Rows({ d, all }: { d: DirectionImpact; all: boolean }) {
  const keys = all ? HORIZON_ORDER : SHOWN
  return (
    <TableWrap>
      <table className="w-full min-w-[720px] border-collapse text-[12px]">
        <thead>
          <tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted">
            <th scope="col" className="py-1.5 pr-3 font-normal">Horizon</th>
            <th scope="col" className="px-2 font-normal">Tier</th>
            <th scope="col" className="px-2 font-normal">Earlier comparable events (abnormal)</th>
            <th scope="col" className="px-2 text-right font-normal">Estimate: abnormal / benchmark / total</th>
            <th scope="col" className="px-2 text-right font-normal" title="Block bootstrap, normal behaviour, not about this news">Normal range, stock (5th–95th)</th>
          </tr>
        </thead>
        <tbody>
          {keys.map(k => {
            const h = d.horizons[k]
            const used = d.basis === 'own' ? h.own : h.pooled
            const desc = h.own ?? h.pooled
            return (
              <tr key={k} className="border-t border-[#1a1a1a] align-top">
                <th scope="row" className="py-2 pr-3 text-left font-normal text-sys-text">{h.label}</th>
                <td className="px-2 py-2"><TierBadge tier={h.tier} /></td>
                <td className="px-2 py-2 text-sys-muted">
                  {h.tier === 'C' ? <span className="text-sys-dim">Not used at this horizon</span>
                    : desc ? <>n = {desc.n}: median <span className={`font-mono ${tone(desc.median)}`}>{fp(desc.median)}</span>, range {fp(desc.min)} to {fp(desc.max)}{h.own ? ' (this company)' : ' (all three companies)'}</>
                    : <span className="text-sys-dim">No earlier event with this window</span>}
                  {used && h.tier === 'D' && <div className="text-[11px] text-sys-dim">Too few independent events to forecast: shown as history only.</div>}
                </td>
                <td className="px-2 py-2 text-right font-mono">
                  {h.expected ? <>
                    <span className={tone(h.expected.abnormal_pct)}>{fp(h.expected.abnormal_pct)}</span> / {fp(h.expected.benchmark_pct)} / <span className={tone(h.expected.total_pct)}>{fp(h.expected.total_pct)}</span>
                    {h.bayes && <div className="font-sans text-[11px] text-sys-dim">posterior ±{h.bayes.base_case.posterior_sd.toFixed(1)}; with a 0.5× / 2× prior: {fp(h.bayes.sensitivity[0].posterior_mean)} / {fp(h.bayes.sensitivity[1].posterior_mean)}</div>}
                  </> : <span className="font-sans text-sys-dim">No event-specific number</span>}
                </td>
                <td className="px-2 py-2 text-right font-mono text-sys-muted">
                  {fp(h.baseline.stock.p5)} to {fp(h.baseline.stock.p95)}
                  <div className="font-sans text-[11px] text-sys-dim">chance of a rise {Math.round(h.baseline.stock.prob_positive * 100)}%</div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </TableWrap>
  )
}

export function ImpactDashboard({ ticker, impact, hint }: { ticker: Ticker; impact: Impact; hint?: string }) {
  const [dir, setDir] = useState<Direction>(hint === 'favourable' ? 'favourable' : 'adverse')
  const [all, setAll] = useState(false)
  const d = impact[dir]
  return (
    <div className="rounded-md border border-sys-border bg-sys-surface p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[15px] font-medium text-sys-text">{COMPANY_NAME[ticker]} <span className="font-mono text-[12px] text-sys-muted">{ticker}</span></h3>
        <div className="flex items-center gap-1.5" role="group" aria-label="If the news is">
          <span className="text-[12px] text-sys-muted">If the news turns out</span>
          {(['adverse', 'favourable'] as Direction[]).map(x => (
            <button key={x} onClick={() => setDir(x)} aria-pressed={dir === x}
              className={`rounded-sm border px-2 py-1 font-mono text-[11px] uppercase tracking-wider ${dir === x ? 'border-[#5a5a5a] text-sys-text' : 'border-sys-border text-sys-muted hover:text-sys-text'}`}>
              {x === 'adverse' ? 'bad for the company' : 'good for the company'}
            </button>
          ))}
        </div>
      </div>
      <p className="mb-3 text-[12px] leading-relaxed text-sys-muted">
        The headline does not say which way the news cuts, so both are shown. This class has {d.events_own} independent earlier episode(s) for {ticker}{d.raw_observations ? ` (${d.raw_observations.own} observations)` : ''} and {d.events_pooled} across the companies{d.raw_observations ? ` (${d.raw_observations.pooled} observations)` : ''}{d.poolable_channels && d.poolable_channels.length === 0 ? ', but this mechanism is not pooled across companies' : ''};
        a numerical estimate needs at least 8 independent episodes. <Pill tone={d.tier === 'B' ? 'info' : 'warning'}>{d.tier === 'B' ? `Tier B (${d.basis})` : 'Tier D · history only'}</Pill>
      </p>
      <Rows d={d} all={all} />
      <button onClick={() => setAll(!all)} className="mt-2 text-[12px] text-[#7db6f5] hover:underline">{all ? 'Show fewer horizons' : 'Show all 12 horizons'}</button>
      <p className="mt-2 text-[11px] leading-relaxed text-sys-dim">
        Abnormal = stock − β × benchmark. “Normal range” is how the stock usually moves over that horizon (Tier C); it says nothing about this news.
        Horizons beyond 90 days have no event-specific estimate by design. Not investment advice.
      </p>
    </div>
  )
}
