'use client'

import { useEffect, useState } from 'react'
import { fmtDateTime } from '@/lib/meridian/format'

/** Warns when the published data is older than the update schedule allows. Checked in the visitor's browser. */
export function StaleBanner({ generatedAt, staleAfterHours, failedSteps }: { generatedAt?: string; staleAfterHours?: number; failedSteps?: string[] }) {
  const [hours, setHours] = useState<number | null>(null)
  useEffect(() => {
    if (generatedAt) setHours((Date.now() - new Date(generatedAt).getTime()) / 3_600_000)
  }, [generatedAt])
  if (!generatedAt) {
    return <Banner>No published data found. Run <code className="font-mono">python -m meridian.publish</code> in <code className="font-mono">backend/</code>.</Banner>
  }
  const stale = hours !== null && hours > (staleAfterHours ?? 36)
  if (!stale && !failedSteps?.length) return null
  return (
    <Banner>
      {stale && <>Data last updated {fmtDateTime(generatedAt)} ({Math.round(hours! / 24)} days ago). Figures may be out of date. </>}
      {!!failedSteps?.length && <>Some sections failed to update on the last run: {failedSteps.join(', ')}. They show the previous data or are marked unavailable.</>}
    </Banner>
  )
}

function Banner({ children }: { children: React.ReactNode }) {
  return (
    <div role="status" className="border-b border-[#fbb315]/40 bg-[#fbb315]/[0.07] px-4 py-2 text-center text-[12px] text-[#e9d29a]">
      <span className="mr-1">⚠</span>{children}
    </div>
  )
}
