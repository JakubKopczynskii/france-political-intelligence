import type { Metadata } from 'next'
import { readData } from '@/lib/meridian/data'
import type { HistoryIndex } from '@/lib/meridian/types'
import { PageHeader, Section } from '@/components/meridian/ui'
import { HistoryList } from '@/components/meridian/HistoryList'

export const metadata: Metadata = { title: 'Historical Echoes' }

export default function HistoryPage() {
  const h = readData<HistoryIndex>('history/index.json')
  return (
    <div className="mx-auto max-w-[1080px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Historical Echoes" title="Economic episodes from antiquity to today"
        intro="Each case is broken into the same sections — causes, responses, market effects, outcomes and the limits of comparison — with the evidence level and sources for every section. Cases are linked to today's themes through shared economic mechanisms, not surface resemblance." />
      <div className="mb-6 rounded-md border border-[#fbb315]/40 bg-[#fbb315]/[0.06] px-4 py-3 text-[13px] leading-relaxed text-[#e9d29a]">
        All case write-ups are currently <strong>drafts prepared with AI assistance</strong> from the cited scholarly sources. The citations have not yet been independently checked. Treat them as a starting point for reading, not as settled history.
      </div>
      {h ? <HistoryList cases={h.cases} mechanisms={h.mechanisms} families={h.families} /> : <p className="text-sys-muted">No data published yet.</p>}
      {h && <Section title="How cases are matched to themes"><p className="max-w-3xl text-[13px] leading-relaxed text-sys-muted">{h.matching_method}</p></Section>}
    </div>
  )
}
