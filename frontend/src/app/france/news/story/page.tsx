'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { api } from '@/lib/api'
import type { Article } from '@/lib/types'
import { StoryView } from '@/components/meridian/StoryView'
import { ExtLink } from '@/components/meridian/ui'
import { fmtDate } from '@/lib/meridian/format'

function ArticleStory() {
  const id = Number(useSearchParams().get('id'))
  const [article, setArticle] = useState<Article | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'missing'>('loading')

  useEffect(() => {
    api.getArticle(id)
      .then(a => { setArticle(a); setState(a ? 'ready' : 'missing'); if (a) document.title = a.title })
      .catch(() => setState('missing'))
  }, [id])

  return (
    <div className="mx-auto max-w-[980px] px-4 pt-6 md:px-6 md:pt-8">
      <Link href="/france/news" className="text-[12px] text-sys-muted hover:text-sys-text">← All news</Link>
      {state === 'loading' && <p className="py-8 text-sys-muted">Loading…</p>}
      {state === 'missing' && <p className="py-8 text-sys-muted">That story could not be found. It may no longer be in the latest snapshot.</p>}
      {article && (
        <>
          <header className="mb-6 mt-3">
            <div className="sys-label mb-2">{article.source_name}{article.published_at ? ` · ${fmtDate(article.published_at)}` : ''}</div>
            <h1 className="text-[22px] font-medium leading-tight text-sys-text md:text-[28px]">{article.title}</h1>
            {article.content_snippet && <p className="mt-3 text-[14px] leading-relaxed text-sys-muted">{article.content_snippet}</p>}
            <p className="mt-3 text-[13px]"><ExtLink href={article.url}>Read the original article</ExtLink></p>
          </header>
          {article.image_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={article.image_url} alt="" className="mb-8 h-56 w-full rounded-md object-cover md:h-72" />
          )}
          <StoryView story={article.story} />
        </>
      )}
    </div>
  )
}

export default function Page() {
  return <Suspense fallback={null}><ArticleStory /></Suspense>
}
