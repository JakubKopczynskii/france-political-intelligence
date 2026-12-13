import type { Metadata } from 'next'
import { readData } from '@/lib/meridian/data'
import type { Sources } from '@/lib/meridian/types'
import { ExtLink, PageHeader, Pill, Section, TableWrap } from '@/components/meridian/ui'
import { fmtDateTime } from '@/lib/meridian/format'

export const metadata: Metadata = { title: 'Data sources' }

const REDIS: Record<string, string> = {
  full: 'Values shown',
  headline_link: 'Headline and link only',
  derived_only: 'Changes only, no levels',
}

export default function SourcesPage() {
  const s = readData<Sources>('sources.json')
  if (!s) return <div className="px-4 py-10 text-sys-muted">No data published yet.</div>
  return (
    <div className="mx-auto max-w-[1280px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Data sources" title="Where every number comes from"
        intro="Only free, public sources are used. Nothing behind a paywall is collected. Where terms limit redistribution, only derived figures (changes, indexed paths) are published. Terms marked “to verify” have not yet been confirmed in writing for this use." />

      <Section title={`Source register (${s.register.length})`}>
        <div className="grid gap-3 md:grid-cols-2">
          {s.register.map(r => (
            <div key={r.id} className="min-w-0 rounded-md border border-sys-border bg-sys-surface p-4 text-[13px]">
              <div className="mb-1 flex flex-wrap items-center gap-2">
                <span className="font-medium text-sys-text">{r.provider}</span>
                <Pill tone={r.terms_status === 'checked' ? 'good' : 'warning'}>{r.terms_status === 'checked' ? 'terms checked' : 'terms to verify'}</Pill>
                <Pill>{REDIS[r.redistribution] ?? r.redistribution}</Pill>
              </div>
              <p className="text-sys-muted">{r.data_type}</p>
              <dl className="mt-2 grid gap-1 text-[12px] text-sys-dim">
                <div><dt className="inline text-sys-muted">Licence: </dt><dd className="inline">{r.licence}</dd></div>
                <div><dt className="inline text-sys-muted">Access: </dt><dd className="inline">{r.access} · {r.refresh}</dd></div>
                <div><dt className="inline text-sys-muted">Limitations: </dt><dd className="inline">{r.limitations}</dd></div>
                <div><dt className="inline text-sys-muted">Attribution: </dt><dd className="inline">{r.attribution}</dd></div>
              </dl>
              <div className="mt-2 break-all text-[12px]"><ExtLink href={r.url}>{r.url.replace(/^https:\/\//, '').slice(0, 60)}</ExtLink></div>
            </div>
          ))}
        </div>
      </Section>

      <Section title="Fetch health on the last update">
        <TableWrap>
          <table className="w-full min-w-[640px] text-left text-[12px]">
            <thead><tr className="border-b border-sys-border text-[11px] text-sys-dim"><th className="py-2 pr-3 font-normal">Host</th><th className="py-2 pr-3 font-normal">Requests</th><th className="py-2 pr-3 font-normal">Failures</th><th className="py-2 pr-3 font-normal">Served from cache</th><th className="py-2 pr-3 font-normal">Last success</th><th className="py-2 font-normal">Last error</th></tr></thead>
            <tbody className="font-mono">{s.fetch_log.map(f => (
              <tr key={f.host} className="border-b border-[#1a1a1a] align-top"><td className="py-1.5 pr-3">{f.host}</td><td className="pr-3">{f.requests}</td><td className="pr-3">{f.failures}</td><td className="pr-3">{f.stale_fallbacks}</td><td className="pr-3 text-sys-dim">{fmtDateTime(f.last_success)}</td><td className="text-sys-dim">{f.last_error?.slice(0, 80) ?? '—'}</td></tr>
            ))}</tbody>
          </table>
        </TableWrap>
      </Section>

      <Section title={`Series (${s.series.length})`}>
        <TableWrap>
          <table className="w-full min-w-[560px] text-left text-[12px]">
            <thead><tr className="border-b border-sys-border text-[11px] text-sys-dim"><th className="py-2 pr-3 font-normal">Series</th><th className="py-2 pr-3 font-normal">Source</th><th className="py-2 pr-3 font-normal">Frequency</th><th className="py-2 font-normal">Publication</th></tr></thead>
            <tbody>{s.series.map(x => <tr key={x.id} className="border-b border-[#1a1a1a]"><td className="py-1.5 pr-3 text-sys-muted">{x.label}</td><td className="pr-3 font-mono">{x.source_id}</td><td className="pr-3">{x.frequency}</td><td>{REDIS[x.redistribution] ?? x.redistribution}</td></tr>)}</tbody>
          </table>
        </TableWrap>
      </Section>

      <Section title={`Bibliography (${s.bibliography.length})`}>
        <ol className="grid list-decimal gap-1.5 pl-5 text-[13px] leading-relaxed text-sys-muted">
          {s.bibliography.map(b => <li key={b.id}>{b.url ? <ExtLink href={b.url}>{b.citation}</ExtLink> : b.citation}</li>)}
        </ol>
      </Section>
    </div>
  )
}
