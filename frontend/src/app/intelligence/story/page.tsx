'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { BASE_PATH } from '@/lib/api'
import type { Intelligence, Story } from '@/lib/meridian/types'
import { StoryView } from '@/components/meridian/StoryView'
import { ExtLink } from '@/components/meridian/ui'
import { fmtDate } from '@/lib/meridian/format'

function OfficialStory() {
  const id = useSearchParams().get('id')
  const [item, setItem] = useState<Story | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'missing'>('loading')

  useEffect(() => {
    fetch(`${BASE_PATH}/data/intelligence.json`)
      .then(r => r.json())
      .then((d: Intelligence) => {
        const found = d.stories.find(s => s.id === id) ?? null
        setItem(found)
        setState(found ? 'ready' : 'missing')
        if (found) document.title = found.title
      })
      .catch(() => setState('missing'))
  }, [id])

  return (
    <div className="mx-auto max-w-[980px] px-4 pt-6 md:px-6 md:pt-8">
      <Link href="/intelligence" className="text-[12px] text-sys-muted hover:text-sys-text">← Today&apos;s intelligence</Link>
      {state === 'loading' && <p className="py-8 text-sys-muted">Loading…</p>}
      {state === 'missing' && <p className="py-8 text-sys-muted">That item is no longer in the last 14 days of releases.</p>}
      {item && (
        <>
          <header className="mb-8 mt-3">
            <div className="sys-label mb-2">{item.publisher} · {fmtDate(item.published_at)}</div>
            <h1 className="text-[22px] font-medium leading-tight text-sys-text md:text-[28px]">{item.title}</h1>
            <p className="mt-3 text-[13px]"><ExtLink href={item.url}>Read the official release</ExtLink></p>
          </header>
          <StoryView story={item.story} />
        </>
      )}
    </div>
  )
}

export default function Page() {
  return <Suspense fallback={null}><OfficialStory /></Suspense>
}
