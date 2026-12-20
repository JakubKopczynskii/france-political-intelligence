import type { Observation } from '@/lib/coverage/types'
import { TableWrap } from '@/components/meridian/ui'
import { BENCH_LABEL, WINDOW_KEYS, WINDOW_LABEL, fp, tone } from './format'

/** Stock, benchmark, excess and abnormal return per window. Dashes mean the data does not cover the window. */
export function ReturnTable({ obs, primary, sector }: { obs: Observation; primary: string; sector?: string }) {
  const rows = WINDOW_KEYS.filter(k => obs.windows[k])
  return (
    <TableWrap>
      <table className="w-full min-w-[560px] border-collapse text-[12px]">
        <caption className="sr-only">Returns around {obs.event_day} for {obs.ticker}</caption>
        <thead>
          <tr className="text-left font-mono text-[11px] uppercase tracking-wider text-sys-muted">
            <th scope="col" className="py-1.5 pr-3 font-normal">Window</th>
            <th scope="col" className="px-2 text-right font-normal">{obs.ticker}</th>
            <th scope="col" className="px-2 text-right font-normal">{BENCH_LABEL[primary] ?? primary}</th>
            <th scope="col" className="px-2 text-right font-normal">Excess</th>
            <th scope="col" className="px-2 text-right font-normal" title="Stock − β × benchmark, β estimated before the event">Abnormal</th>
            {sector && <th scope="col" className="px-2 text-right font-normal">vs {BENCH_LABEL[sector] ?? sector}</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map(k => {
            const w = obs.windows[k]!
            return (
              <tr key={k} className="border-t border-[#1a1a1a]">
                <th scope="row" className="py-1.5 pr-3 text-left font-normal text-sys-muted">{WINDOW_LABEL[k]}</th>
                <td className={`px-2 text-right font-mono ${tone(w.stock)}`}>{fp(w.stock)}</td>
                <td className={`px-2 text-right font-mono ${tone(w.benchmarks[primary])}`}>{fp(w.benchmarks[primary])}</td>
                <td className={`px-2 text-right font-mono ${tone(w.excess[primary])}`}>{fp(w.excess[primary])}</td>
                <td className={`px-2 text-right font-mono ${tone(w.abnormal[primary])}`}>{fp(w.abnormal[primary])}</td>
                {sector && <td className={`px-2 text-right font-mono ${tone(w.excess[sector])}`}>{fp(w.excess[sector])}</td>}
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-sys-dim">
        Volatility {obs.volatility.pre_60d_annualised ?? '—'}% before, {obs.volatility.post_60d_annualised ?? '—'}% after (annualised, 60 days).
        {obs.drawdown.max_drawdown !== undefined && <> Worst point in the next 90 days: {fp(obs.drawdown.max_drawdown)}{obs.drawdown.recovered === false ? ', not recovered within the data' : obs.drawdown.recovery_days ? `, regained the pre-event close ${obs.drawdown.recovery_days} days after the low` : ''}. Best point: {fp(obs.drawdown.max_runup)}.</>}
      </p>
    </TableWrap>
  )
}
