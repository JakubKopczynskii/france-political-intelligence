import type { Metadata } from 'next'
import { PageHeader } from '@/components/meridian/ui'
import { BacktestView } from '@/components/evolution/Backtest'

export const metadata: Metadata = {
  title: 'Backtest: how well does Meridian predict the next news?',
  description: 'The news-sequence model tested on history, with baselines, calibration and an honest account of sample size, plus the separate stock-reaction backtest.',
}

export default function Page() {
  return (
    <div className="mx-auto max-w-[1000px] px-4 pb-16 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Backtest" title="How well would this have worked on history?"
        intro="Two different tests live here. One asks what kind of news followed similar news. The other asks what the share price did. Neither is proof that the system works going forward." />
      <BacktestView />
    </div>
  )
}
