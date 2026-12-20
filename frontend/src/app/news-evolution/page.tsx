import type { Metadata } from 'next'
import { PageHeader } from '@/components/meridian/ui'
import { NewsEvolutionView } from '@/components/evolution/NewsEvolution'

export const metadata: Metadata = {
  title: 'News Evolution: what happens next for NVIDIA, Apple, Mercedes-Benz',
  description: 'Current situation, classified news impact, probability of follow-up developments, and a permanent public track record of every forecast.',
}

export default function Page() {
  return (
    <div className="mx-auto max-w-[1100px] px-4 pb-16 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="News Evolution · NVDA · AAPL · MBG.DE" title="How the news develops, and how often we were right"
        intro="Where each company stands now, what history says tends to be reported next, and a permanent record of every forecast. Probabilities describe the chance a development is reported, from historical frequency. They are experimental, not validated, and not investment advice." />
      <NewsEvolutionView />
    </div>
  )
}
