import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { StoriesFile } from '@/lib/coverage/types'
import { CoverageFeed } from '@/components/coverage/CoverageFeed'
import { CompanyBrief } from '@/components/coverage/CompanyBrief'
import { Empty, ExtLink, PageHeader, Section } from '@/components/meridian/ui'

export const metadata: Metadata = {
  title: 'Company Brief: NVIDIA, Apple, Mercedes-Benz',
  description: 'Global news that matters for NVDA, AAPL and MBG.DE, with the closest historical precedents and what history says about the stocks.',
}

export default function CoveragePage() {
  const data = readData<StoriesFile>('coverage/stories.json')
  const watch = data
    ? Object.entries(data.scenarios).flatMap(([id, t]) => t.watch.filter(w => w.source).map(w => ({ ...w, id })))
    : []
  const seen = new Set<string>()
  const unique = watch.filter(w => (seen.has(w.item) ? false : (seen.add(w.item), true)))
  return (
    <div className="mx-auto max-w-[1100px] px-4 pb-16 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Company Brief · NVDA · AAPL · MBG.DE" title="What matters today, and what may come next"
        intro={<>Pick a company. First the situation, then what history says may be reported next. Evidence on demand. {' '}
          <Link href="/news-evolution/backtest" className="text-[#7db6f5] hover:underline">View backtest</Link>{' · '}
          <Link href="/coverage/validation" className="text-[#7db6f5] hover:underline">Stock-reaction validation</Link></>} />
      {!data ? <Empty>Coverage data has not been built yet. Run <code>python -m meridian.publish</code>.</Empty> : (
        <>
          <CompanyBrief feed={<CoverageFeed data={data} />} />
          <Section title="Upcoming catalysts" kicker="Where to look next" id="catalysts">
            <p className="mb-3 max-w-3xl text-[13px] leading-relaxed text-sys-muted">
              Meridian does not hold a verified calendar of future dates, so none are invented. These are the official sources where the next decisions and filings appear.
            </p>
            <ul className="space-y-1.5 text-[13px]">
              {unique.map(w => <li key={w.item}><ExtLink href={w.source!}>{w.item}</ExtLink></li>)}
              <li><Link href="/coverage/nvda" className="text-[#7db6f5] hover:underline">Company pages</Link> list each company&apos;s results calendar as “check investor relations” until dates are verified.</li>
            </ul>
          </Section>
          <details className="mt-8 text-[12px] text-sys-dim">
            <summary className="cursor-pointer">Image credits</summary>
            <p className="mt-2 max-w-3xl leading-relaxed">Pictures illustrate a topic or place and are never photos of the news event itself. All are from Wikimedia Commons under the licence shown.</p>
            <ul className="mt-2 space-y-1">
              {Array.from(new Map(data.stories.filter(s => s.image).map(s => [s.image!.page, s.image!])).values()).map(im => (
                <li key={im.page}>{im.caption}: {im.credit}, <a href={im.page} target="_blank" rel="noopener noreferrer" className="underline hover:text-sys-muted">{im.license}</a></li>
              ))}
            </ul>
          </details>
          <p className="mt-6 text-[12px] text-sys-dim">Data built {data.generated_at.slice(0, 16).replace('T', ' ')} UTC. {data.disclaimer}</p>
        </>
      )}
    </div>
  )
}
