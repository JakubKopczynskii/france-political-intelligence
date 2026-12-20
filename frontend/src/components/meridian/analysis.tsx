import Link from 'next/link'
import type { Comparison, EventStudy, FactorModel, Impact, Match, Scenario, SpreadEntry } from '@/lib/meridian/types'
import { fmtChange, fmtDate, LEVEL_TEXT, SCENARIO_LABEL, SCENARIO_ORDER } from '@/lib/meridian/format'
import { Card, EvidenceBadge, LevelBadge, Pill, Sparkline, TableWrap } from './ui'

const STEP_TONE = { observed: 'strong', historical: 'info', assumption: 'warning' } as const
const STEP_HELP = {
  observed: 'Observed: already visible in data or official statements',
  historical: 'Historical: happened in a comparable past episode',
  assumption: 'Assumption: a judgement about what might happen',
}

const SIGNPOST_NAMES: Record<string, string> = {
  usdcny: 'USD/CNY', hsi: 'Hang Seng', us_10y: 'US 10-year yield', us_2y: 'US 2-year yield', brent: 'Brent oil',
  eurusd: 'EUR/USD', gbpusd: 'GBP/USD', uk_10y: 'UK 10-year yield', fr_10y: 'French 10-year yield', de_10y: 'German 10-year yield',
}

export function ScenarioCard({ kind, s, seriesLabels }: { kind: string; s: Scenario; seriesLabels?: Record<string, string> }) {
  return (
    <Card className="flex h-full flex-col">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="sys-label">{SCENARIO_LABEL[kind] ?? kind}</span>
        <Pill title="Qualitative likelihood. No number is given because none can be defended for a scenario.">{s.likelihood}</Pill>
        <Pill>{s.horizon}</Pill>
      </div>
      <h3 className="text-[15px] font-medium text-sys-text">{s.name}</h3>
      <ol className="mt-3 grid gap-2">
        {s.chain.map((c, i) => (
          <li key={i} className="flex gap-2 text-[13px] leading-relaxed text-[#d4d4d4]">
            <span className="mt-0.5 font-mono text-[11px] text-sys-dim">{i + 1}</span>
            <span className="flex-1">
              {c.text}{' '}
              <Pill tone={STEP_TONE[c.type]} title={STEP_HELP[c.type]}>{c.type}</Pill>
              {c.ref && <Link href={`/history/${c.ref}`} className="ml-1 font-mono text-[11px] text-[#7db6f5] hover:underline">case →</Link>}
            </span>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-[13px] leading-relaxed text-sys-muted"><span className="text-sys-text">Economy: </span>{s.macro}</p>
      <div className="mt-3 grid gap-2 text-[12px] sm:grid-cols-2">
        {s.sectors_benefit.length > 0 && <div><div className="sys-label mb-1">Tends to benefit</div><p className="text-sys-muted">{s.sectors_benefit.join(' · ')}</p></div>}
        {s.sectors_exposed.length > 0 && <div><div className="sys-label mb-1">Most exposed</div><p className="text-sys-muted">{s.sectors_exposed.join(' · ')}</p></div>}
      </div>
      {s.signposts.length > 0 && <div className="mt-3 text-[12px]"><div className="sys-label mb-1">Signposts to watch</div><ul className="list-disc pl-4 text-sys-muted">{s.signposts.map(x => <li key={x}>{x.replace(/^\S+/, code => seriesLabels?.[code] ?? SIGNPOST_NAMES[code] ?? code.replace(/_/g, ' '))}</li>)}</ul></div>}
      {Object.keys(s.shocks).length > 0 && (
        <div className="mt-auto pt-3 text-[11px] text-sys-dim">
          Illustrative shocks used for the market estimates: {Object.entries(s.shocks).map(([k, v]) => `${seriesLabels?.[k] ?? k} ${v > 0 ? '+' : ''}${v}`).join(', ')}
          <span className="text-sys-dim"> (bp for yields, % otherwise)</span>
        </div>
      )}
    </Card>
  )
}

export function ScenarioGrid({ scenarios, seriesLabels }: { scenarios: Record<string, Scenario>; seriesLabels?: Record<string, string> }) {
  return (
    <div className="grid gap-3 lg:grid-cols-3">
      {SCENARIO_ORDER.filter(k => scenarios[k]).map(k => <ScenarioCard key={k} kind={k} s={scenarios[k]} seriesLabels={seriesLabels} />)}
    </div>
  )
}

function ImpactCell({ i, unit }: { i: Impact | null | undefined; unit: string }) {
  if (!i) return <span className="text-sys-dim">—</span>
  if (i.low === 0 && i.high === 0) return <span className="text-sys-dim">no shock</span>
  return (
    <span title={`90% coefficient range ${fmtChange(i.low, unit)} to ${fmtChange(i.high, unit)}; typical 20-day noise ±${i.typical_noise}${unit === '%' ? '%' : ' ' + unit}`}>
      <span className="text-sys-text">{fmtChange(i.point, unit)}</span>
      <span className="block text-[11px] text-sys-dim">{fmtChange(i.low, unit)} to {fmtChange(i.high, unit)}</span>
    </span>
  )
}

const VERDICT: Record<string, { tone: 'good' | 'warning' | 'neutral'; text: string }> = {
  agree: { tone: 'good', text: 'Methods agree' },
  disagree: { tone: 'warning', text: 'Methods disagree' },
  inconclusive: { tone: 'neutral', text: 'Inconclusive' },
}

export function ImpactTable({ rows, names, comparison }: {
  rows: { asset: string; label: string; unit: string; scenarios: Record<string, Impact | null>; historical_20d: { n: number; median: number } | null; r2: number | null }[]
  names: Record<string, string>
  comparison?: Comparison[]
}) {
  const cmp = Object.fromEntries((comparison ?? []).map(c => [c.asset, c]))
  return (
    <TableWrap>
      <table className="w-full min-w-[640px] text-left text-[13px]">
        <thead>
          <tr className="border-b border-sys-border text-[11px] text-sys-dim">
            <th className="py-2 pr-3 font-normal">Asset</th>
            {SCENARIO_ORDER.map(k => <th key={k} className="py-2 pr-3 font-normal">{SCENARIO_LABEL[k]}<span className="block text-[11px]">{names[k]}</span></th>)}
            <th className="py-2 pr-3 font-normal">Past episodes, 20d<span className="block text-[11px]">median (n)</span></th>
            <th className="py-2 font-normal">Cross-check<span className="block text-[11px]">downside vs past</span></th>
          </tr>
        </thead>
        <tbody className="font-mono">
          {rows.map(r => (
            <tr key={r.asset} className="border-b border-[#1a1a1a] align-top">
              <td className="py-2.5 pr-3 font-sans text-sys-muted">{r.label}<span className="block text-[11px] text-sys-dim"><abbr title="R²: share of past price moves the model explains, from 0 (none) to 1 (all)">R²</abbr> {r.r2 ?? '—'}</span></td>
              {SCENARIO_ORDER.map(k => <td key={k} className="py-2.5 pr-3"><ImpactCell i={r.scenarios[k]} unit={r.unit} /></td>)}
              <td className="py-2.5 pr-3">{r.historical_20d ? <>{fmtChange(r.historical_20d.median, r.unit)} <span className="text-sys-dim">({r.historical_20d.n})</span></> : '—'}</td>
              <td className="py-2.5 font-sans">{cmp[r.asset] ? <Pill tone={VERDICT[cmp[r.asset].verdict].tone}>{VERDICT[cmp[r.asset].verdict].text}</Pill> : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  )
}

export function MatchCard({ m, showCase = true, showTheme = false, themeTitle }: { m: Match; showCase?: boolean; showTheme?: boolean; themeTitle?: string }) {
  const title = showTheme ? (themeTitle ?? m.theme) : (m.case_card?.title ?? m.case)
  const href = showTheme ? `/themes/${m.theme}` : `/history/${m.case}`
  return (
    <Card href={href}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <LevelBadge level={m.level} />
        <span className="font-mono text-[11px] text-sys-dim">score {m.score}</span>
        {m.evidence && <EvidenceBadge level={m.evidence} />}
        {showCase && m.case_card && <span className="ml-auto text-[11px] text-sys-dim">{m.case_card.period.display}</span>}
      </div>
      <h3 className="text-[15px] font-medium text-sys-text">{title}</h3>
      <p className="mt-1 text-[12px] text-sys-dim">{LEVEL_TEXT[m.level]}</p>
      <div className="mt-3 grid gap-3 text-[12px] md:grid-cols-2">
        <div>
          <div className="sys-label mb-1">Shared mechanisms</div>
          <ul className="grid gap-0.5 text-sys-muted">{m.shared_mechanisms.map(s => <li key={s.id}>{s.label} <span className="text-sys-dim">({s.theme_role}/{s.case_role})</span></li>)}</ul>
        </div>
        <div>
          <div className="sys-label mb-1">Important differences</div>
          {m.critical_differences.length === 0 && m.different_attributes.length === 0 && <p className="text-sys-dim">None recorded among the compared attributes.</p>}
          <ul className="grid gap-1 text-sys-muted">
            {m.critical_differences.map(d => <li key={d.attribute}><span className="text-[#fbc94f]">⚠ {d.label}:</span> {d.theme} today vs {d.case} then. {d.reason}</li>)}
            {m.different_attributes.filter(d => !m.critical_differences.some(c => c.attribute === d.attribute)).map(d => <li key={d.attribute}>{d.label}: {d.theme} vs {d.case}</li>)}
          </ul>
        </div>
      </div>
    </Card>
  )
}

export function SpreadTile({ s }: { s: SpreadEntry }) {
  if (!s.available) return <div className="rounded-md border border-dashed border-sys-border p-3 text-[12px] text-sys-dim">{s.label}: unavailable on the last update.</div>
  return (
    <div className="rounded-md border border-sys-border bg-sys-surface p-3">
      <div className="text-[12px] text-sys-muted">{s.label}</div>
      <div className="mt-2 flex items-end justify-between gap-3">
        <div>
          <div className="font-mono text-[18px] leading-none">{s.value_bp?.toFixed(0)} bp</div>
          <div className="mt-1.5 font-mono text-[11px] text-sys-dim">Higher than {s.percentile_5y}% of the last 5 years</div>
        </div>
        <Sparkline points={(s.history ?? []).slice(-120)} label={s.label} width={90} height={28} />
      </div>
      <div className="mt-1.5 font-mono text-[11px] text-sys-dim">{fmtDate(s.last_date)}</div>
      {s.why && <p className="mt-2 text-[12px] leading-relaxed text-sys-dim">{s.why}</p>}
    </div>
  )
}

export function EventStudyTable({ es }: { es: EventStudy }) {
  return (
    <div>
      <p className="mb-3 text-[13px] text-sys-muted">{es.label}. {es.note}</p>
      <TableWrap>
        <table className="w-full min-w-[560px] text-left text-[12px]">
          <thead>
            <tr className="border-b border-sys-border text-[11px] text-sys-dim">
              <th className="py-2 pr-3 font-normal">Episode</th>
              {es.assets.map(a => <th key={a.asset} className="py-2 pr-3 font-normal">{a.label}<span className="block text-[11px]">20 trading days</span></th>)}
            </tr>
          </thead>
          <tbody className="font-mono">
            {es.episodes.map((ep, i) => (
              <tr key={ep.date} className="border-b border-[#1a1a1a]">
                <td className="py-2 pr-3 font-sans text-sys-muted">{ep.label}<span className="block text-[11px] text-sys-dim">{fmtDate(ep.date)}</span></td>
                {es.assets.map(a => {
                  const e = a.episodes[i]
                  return <td key={a.asset} className="py-2 pr-3">{e && typeof e['20d'] === 'number' ? fmtChange(e['20d'] as number, a.unit) : <span className="text-sys-dim">n/a</span>}</td>
                })}
              </tr>
            ))}
            <tr>
              <td className="py-2 pr-3 font-sans text-sys-text">Median (n)</td>
              {es.assets.map(a => <td key={a.asset} className="py-2 pr-3 text-sys-text">{a.summary['20d'] ? <>{fmtChange(a.summary['20d'].median, a.unit)} ({a.summary['20d'].n})</> : '—'}</td>)}
            </tr>
          </tbody>
        </table>
      </TableWrap>
      <p className="mt-2 text-[11px] leading-relaxed text-sys-dim">{es.method}</p>
    </div>
  )
}

export function FactorTable({ fm }: { fm: FactorModel }) {
  if (!fm.available) return <p className="text-[13px] text-sys-dim">Factor model unavailable: {fm.error}</p>
  return (
    <div>
      <TableWrap>
        <table className="w-full min-w-[560px] text-left text-[12px]">
          <thead>
            <tr className="border-b border-sys-border text-[11px] text-sys-dim">
              <th className="py-2 pr-3 font-normal">Asset (n, R²)</th>
              {fm.factors.map(f => <th key={f.id} className="py-2 pr-3 font-normal">{f.label}<span className="block text-[11px]">per 1 {f.unit === 'bp' ? 'bp' : '%'} move</span></th>)}
            </tr>
          </thead>
          <tbody className="font-mono">
            {fm.assets.map(a => (
              <tr key={a.asset} className="border-b border-[#1a1a1a]">
                <td className="py-2 pr-3 font-sans text-sys-muted">{a.label}<span className="block text-[11px] text-sys-dim">n={a.n ?? '—'}, R²={a.r2 ?? '—'}</span></td>
                {fm.factors.map(f => {
                  const c = a.coefficients?.find(x => x.factor === f.id)
                  return <td key={f.id} className="py-2 pr-3">{c ? <span title={`standard error ${c.se}`}>{c.beta} <span className="text-sys-dim">(t {c.t})</span></span> : '—'}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </TableWrap>
      <p className="mt-2 text-[11px] leading-relaxed text-sys-dim">{fm.method}</p>
    </div>
  )
}
