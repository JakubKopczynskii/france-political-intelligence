'use client'

import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useEffect } from 'react'

/** Client-side redirect that also works on a static host (no server redirects on GitHub Pages). */
export function Redirect({ to }: { to: string }) {
  const router = useRouter()
  useEffect(() => {
    router.replace(`${to}${window.location.search}${window.location.hash}`)
  }, [router, to])
  return (
    <div className="mx-auto max-w-[1280px] px-4 py-16 text-[14px] text-sys-muted md:px-6">
      This page has moved to <Link href={to} className="text-sys-text underline">{to}</Link>.
    </div>
  )
}
