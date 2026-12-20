'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { BASE_PATH } from '@/lib/api'
import type { PredictionsFile } from '@/lib/coverage/types'
import { Empty, KV, Pill, Section } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'
import { pct } from '@/components/evolution/NewsEvolution'

function Detail() {
  const id = useSearchParams().get('id')
  const [f, setF] = useState<PredictionsFile | null>(null)
  useEffect(() => { fetch(`${BASE_PATH}/data/coverage/predictions.json`).then(r => r.json()).then(setF).catch(() => setF(null)) }, [])
  if (!f) return <Empty>Loading…</Empty>
  const p = id ? f.predictions[id] : undefined
  if (!p) return <Empty>No forecast with that id. <Link href="/news-evolution" className="text-[#7db6f5] hover:underline">Back to News Evolution</Link></Empty>
  const impact = p.conditional_market_impact
  return (
    <div className="mx-auto max-w-[900px] px-4 pb-16 pt-6 md:px-6 md:pt-10">
      <Link href="/news-evolution" className="text-[12px] text-[#7db6f5] hover:underline">← News Evolution</Link>
      <h1 className="mt-2 text-xl font-medium">{p.target_label}</h1>
      <div className="mt-1 flex flex-wrap gap-2"><Pill tone="info">{p.status.replace(/_/g, ' ')}</Pill><Pill>{p.company}</Pill><Pill>{p.horizon}</Pill><Pill tone="warning">{p.grades.confidence}</Pill></div>
      <Section title="Forecast as created" kicker="Never edited">
        <dl className="space-y-1.5 text-[13px]">
          <KV k="ID" v={<code>{p.prediction_id}</code>} />
          <KV k="Created" v={fmtDateTime(p.created_at)} />
          <KV k="Original probability" v={p.target === 'scenario_set' ? 'see scenario set below' : `${pct(p.probability)}${p.interval_90 ? ` (90% interval ${pct(p.interval_90[0])}–${pct(p.interval_90[1])})` : ''}`} />
          <KV k="Window" v={`${fmtDateTime(p.forecast_start)} to ${fmtDateTime(p.forecast_expiry)}`} />
          <KV k="Target" v={p.target_definition} />
          <KV k="Occurrence of the underlying event" v="Not estimated. Only reporting is forecast." />
          <KV k="Without knowing the trigger" v={p.unconditional_probability != null ? pct(p.unconditional_probability) : 'n/a'} />
          <KV k="Model" v={`${p.model_version} · config ${p.model_config_hash.slice(0, 10)}`} />
          <KV k="Ledger record" v={<code className="text-[11px]">#{p.seq} {p.hash.slice(0, 16)}</code>} />
        </dl>
        {p.distribution && <ul className="mt-3 space-y-1 text-[12px]">{Object.entries(p.distribution).sort((a, b) => b[1] - a[1]).map(([k, v]) => <li key={k}>{k.replace(/_/g, ' ')}: <b>{pct(v)}</b></li>)}</ul>}
      </Section>
      <Section title="Why" kicker="Evidence at creation">
        <p className="text-[13px]">{p.explanation}</p>
        <p className="mt-2 text-[12px] text-sys-muted">Trigger: <a className="text-[#7db6f5] hover:underline" href={p.trigger.url} rel="noopener noreferrer" target="_blank">{p.trigger.title}</a> ({p.trigger.publisher}, published {fmtDateTime(p.trigger.published_at)}).</p>
        <p className="mt-1 text-[12px] text-sys-muted">Reference class: {p.reference_class.basis}, {p.reference_class.raw_triggers} triggers, {p.reference_class.effective_independent} independent{p.reference_class.events_in_window != null ? `, ${p.reference_class.events_in_window} followed in window` : ''}.
          {' '}{p.time_to_event ? `When it followed, the median gap was ${p.time_to_event.median_days} days.` : ''}</p>
        {p.reference_class.trigger_events && <ul className="mt-2 flex flex-wrap gap-2 text-[12px]">{p.reference_class.trigger_events.map(e => <li key={e}><Link className="text-[#7db6f5] hover:underline" href={`/coverage/${p.company === 'MBG.DE' ? 'mbg' : p.company.toLowerCase()}`}>{e}</Link></li>)}</ul>}
        <p className="mt-2 text-[12px] text-sys-dim">{p.grades.calibration}. {p.grades.data_quality}</p>
        {p.invalidators && <ul className="mt-2 list-disc pl-5 text-[12px] text-sys-muted">{p.invalidators.map(i => <li key={i}>{i}</li>)}</ul>}
      </Section>
      {impact && impact.status !== 'insufficient' && (
        <Section title="If it happens: conditional market impact" kicker="Separate model, never multiplied in">
          <p className="text-[12px] text-sys-muted">{impact.separate_from_occurrence}</p>
          <p className="mt-2 text-[13px]">Past one-day reaction relative to benchmark: positive {pct(impact.p_positive)}, negative {pct(impact.p_negative)}, neutral {pct(impact.p_neutral)} (neutral = within ±{impact.neutral_band_pp} pp). Median {impact.abnormal_d1_pct?.median}% (middle half {impact.abnormal_d1_pct?.p25}% to {impact.abnormal_d1_pct?.p75}%), {impact.abnormal_d1_pct?.n_clusters} independent episodes. No price target.</p>
        </Section>)}
      <Section title="Updates and outcome" kicker="Append-only history">
        {p.updates.length === 0 && p.evaluations.length === 0 ? <p className="text-[13px] text-sys-muted">No updates or evaluation yet. Status: pending.</p> : (
          <ul className="space-y-2 text-[13px]">
            {p.updates.map(u => <li key={u.seq} className="rounded-md border border-sys-border p-2.5">Update #{u.seq} · {fmtDateTime(u.created_at)} · probability {pct(u.probability)}<div className="text-[12px] text-sys-muted">{u.reason}</div></li>)}
            {p.evaluations.map(e => <li key={e.seq} className="rounded-md border border-sys-border p-2.5"><b>{e.status.replace(/_/g, ' ')}</b> · {fmtDateTime(e.created_at)}{e.reviewer ? ` · reviewer ${e.reviewer}` : ''}
              <div className="text-[12px] text-sys-muted">{e.notes ?? e.reason}</div>
              {e.coverage && <div className="text-[11px] text-sys-dim">Feed coverage {Math.round(e.coverage.share * 100)}% of window days ({e.coverage.adequate ? 'adequate' : 'not adequate'}){e.extra?.scorable === false ? ' · not scored' : ''}</div>}
              {e.evidence.map((ev, i) => <div key={i} className="text-[12px]">{ev.url ? <a className="text-[#7db6f5] hover:underline" href={ev.url} target="_blank" rel="noopener noreferrer">{ev.title}</a> : ev.title} {ev.publisher ? `· ${ev.publisher}` : ''} {ev.published_at ? `· ${fmtDateTime(ev.published_at)}` : ''}</div>)}</li>)}
          </ul>)}
      </Section>
    </div>
  )
}

export default function Page() { return <Suspense fallback={<Empty>Loading…</Empty>}><Detail /></Suspense> }
