import type { Metadata } from 'next'
import Link from 'next/link'
import { notFound } from 'next/navigation'
import { readData } from '@/lib/meridian/data'
import type { Forecast, ForecastIndex } from '@/lib/meridian/types'
import { KV, PageHeader, Pill, ProbBar, Section, TableWrap, TierBadge } from '@/components/meridian/ui'
import { fmtDate, fmtDateTime, fmtProb } from '@/lib/meridian/format'

export const dynamicParams = false

export function generateStaticParams() {
  return (readData<ForecastIndex>('forecasts/index.json')?.forecasts ?? []).map(f => ({ id: f.forecast_id }))
}

export function generateMetadata({ params }: { params: { id: string } }): Metadata {
  const f = readData<Forecast>(`forecasts/${params.id}.json`)
  return { title: f ? `${params.id}: ${f.question}` : params.id }
}

function List({ title, items }: { title: string; items?: string[] }) {
  if (!items?.length) return null
  return (
    <div>
      <div className="sys-label mb-1.5">{title}</div>
      <ul className="grid list-disc gap-1 pl-4 text-[13px] leading-relaxed text-sys-muted">{items.map(i => <li key={i}>{i}</li>)}</ul>
    </div>
  )
}

function render(v: unknown): string {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'object') return Object.entries(v).map(([k, x]) => `${k.replace(/_/g, ' ')}: ${x}`).join(' · ')
  return String(v)
}

export default function ForecastPage({ params }: { params: { id: string } }) {
  const f = readData<Forecast>(`forecasts/${params.id}.json`)
  if (!f) notFound()
  const res = f.resolution
  return (
    <div className="mx-auto max-w-[1080px] px-4 pt-6 md:px-6 md:pt-10">
      <Link href="/radar" className="text-[12px] text-sys-dim hover:text-sys-muted">← Probability Radar</Link>
      <PageHeader kicker={`${f.forecast_id} · snapshot ${f.snapshot}`} title={f.question} />

      <div className="mb-8 grid gap-4 md:grid-cols-[minmax(0,1fr)_320px]">
        <div className="rounded-md border border-sys-border bg-sys-surface p-5">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <TierBadge tier={f.tier} /><Pill>{f.horizon}</Pill>
            {f.method_confidence && <Pill tone={f.method_confidence === 'low' ? 'warning' : 'neutral'} title="How far the method itself can be trusted — separate from the probability">Method confidence: {f.method_confidence}</Pill>}
            {f.experimental && <Pill tone="warning">Experimental</Pill>}
          </div>
          <div className="flex items-end gap-6">
            <div><div className="sys-label mb-1">Probability</div><div className="font-mono text-[40px] leading-none">{fmtProb(f.probability)}</div></div>
            {f.baseline && <div><div className="sys-label mb-1">Baseline</div><div className="font-mono text-[22px] leading-none text-sys-muted">{fmtProb(f.baseline.probability)}</div></div>}
          </div>
          <div className="mt-4"><ProbBar p={f.probability} baseline={f.baseline?.probability} /></div>
          {f.baseline && <p className="mt-2 text-[12px] text-sys-dim">Baseline: {f.baseline.name}</p>}
          {f.experimental && f.backtest && (
            <p className="mt-3 rounded border border-[#fbb315]/40 bg-[#fbb315]/[0.06] p-3 text-[12px] leading-relaxed text-[#e9d29a]">
              In an out-of-sample backtest this model scored a Brier score of {render(f.backtest.brier_model)} against {render(f.backtest.brier_baseline)} for the simple base rate
              (lower is better) over {render(f.backtest.n_months)} months. It does not beat the baseline, so treat the number as illustrative. {render(f.backtest.note)}
            </p>
          )}
        </div>
        <div className="rounded-md border border-sys-border p-4">
          <div className="sys-label mb-2">Resolution</div>
          <KV k="Status" v={res ? (res.outcome === 'annulled' ? 'Annulled' : res.outcome === 1 ? 'Resolved YES' : 'Resolved NO') : f.status ?? 'open'} />
          <KV k="Forecast closes" v={fmtDate(f.forecast_close)} />
          <KV k="Resolution deadline" v={fmtDate(f.resolution_deadline)} />
          <KV k="Source" v={<span className="font-sans text-[12px]">{f.resolution_source}</span>} />
          <p className="mt-3 text-[12px] leading-relaxed text-sys-muted">{f.resolution_criteria}</p>
          {res?.note && <p className="mt-2 text-[12px] text-sys-dim">{res.note}</p>}
        </div>
      </div>

      <Section title="Method">
        <p className="max-w-3xl text-[14px] leading-relaxed text-[#d4d4d4]">{f.method}</p>
        {f.inputs && (
          <div className="mt-4 max-w-xl">
            <div className="sys-label mb-1">Inputs</div>
            {Object.entries(f.inputs).map(([k, v]) => <KV key={k} k={k.replace(/_/g, ' ')} v={<span className="break-all text-[12px]">{render(v)}</span>} />)}
          </div>
        )}
        {f.model && <p className="mt-3 font-mono text-[11px] text-sys-dim">model {f.model.id} v{f.model.version}{f.model.commit ? ` · code ${f.model.commit}` : ''}</p>}
      </Section>

      <Section title="Reasoning">
        <div className="grid gap-5 md:grid-cols-2">
          <List title="Main drivers" items={f.drivers} />
          <List title="Assumptions" items={f.assumptions} />
          <List title="Evidence for YES" items={f.evidence_for} />
          <List title="Evidence for NO" items={f.evidence_against} />
          <List title="What would change this forecast" items={f.would_change} />
        </div>
      </Section>

      <Section title="Record history" kicker="Append-only, hash-chained">
        <TableWrap>
          <table className="w-full min-w-[520px] text-left text-[12px]">
            <thead><tr className="border-b border-sys-border text-[11px] text-sys-dim"><th className="py-2 pr-3 font-normal">Snapshot</th><th className="py-2 pr-3 font-normal">Recorded</th><th className="py-2 pr-3 font-normal">Probability</th><th className="py-2 font-normal">Hash</th></tr></thead>
            <tbody className="font-mono">
              {(f.history ?? []).map(h => (
                <tr key={h.snapshot} className="border-b border-[#1a1a1a]"><td className="py-2 pr-3">{h.snapshot}</td><td className="py-2 pr-3">{fmtDateTime(h.created_at)}</td><td className="py-2 pr-3">{fmtProb(h.probability)}</td><td className="py-2 text-sys-dim">{h.hash ? `${h.hash.slice(0, 12)}…` : '—'}</td></tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
        <p className="mt-2 text-[12px] text-sys-dim">Latest hash <span className="font-mono">{f.hash.slice(0, 16)}…</span>. Each snapshot stores the hash of the one before it, so any later edit is detectable. The full registry is in the repository at <span className="font-mono">forecasts/registry.jsonl</span>.</p>
      </Section>
    </div>
  )
}
