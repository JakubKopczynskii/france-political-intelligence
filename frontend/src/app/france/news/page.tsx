'use client'

import Link from 'next/link'
import { useEffect, useState, useCallback } from 'react'
import { RefreshCw, ExternalLink } from 'lucide-react'
import { api } from '@/lib/api'
import type { Article } from '@/lib/types'
import { Header } from '@/components/layout/Header'
import { InfoTypeLabel } from '@/components/ui/InfoTypeLabel'

const PAGE = 25
const TOPICS = ['All', 'politics', 'fiscal', 'ecb', 'energy', 'defence', 'trade', 'macro', 'companies']

function Spinner() {
  return (
    <div
      className="sys-spin"
      style={{
        width: 12,
        height: 12,
        borderRadius: '50%',
        border: '1px solid #262626',
        borderTopColor: '#929292',
        display: 'inline-block',
      }}
    />
  )
}

export default function NewsPage() {
  const [articles, setArticles] = useState<Article[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [topic, setTopic] = useState('All')
  const [search, setSearch] = useState('')
  const [shown, setShown] = useState(PAGE)
  const [connected, setConnected] = useState(true)

  const load = useCallback((topicFilter: string) => {
    setLoading(true)
    const t = topicFilter !== 'All' ? topicFilter : undefined
    api
      .getNews({ topic: t, limit: 200 })
      .then((data) => {
        setArticles(data)
        setConnected(true)
        setError(null)
      })
      .catch((e: unknown) => {
        setError(String(e))
        setConnected(false)
      })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => { load('All') }, [load])

  const handleTopic = (t: string) => {
    setTopic(t)
    setShown(PAGE)
    load(t)
  }

  const handleRefresh = async () => {
    setRefreshing(true)
    try {
      await api.refreshFeeds()
      load(topic)
    } catch (e: unknown) {
      setError(String(e))
    } finally {
      setRefreshing(false)
    }
  }

  // Synthetic demo items are test data, not news.
  const filtered = articles.filter((a) =>
    !a.is_synthetic && (search ? a.title.toLowerCase().includes(search.toLowerCase()) : true)
  ).sort((x, y) => (y.published_at ?? '').localeCompare(x.published_at ?? ''))

  return (
    <div className="flex flex-col h-full">
      <Header title="News Intelligence" isConnected={connected} />

      <div className="flex-1 p-6 overflow-auto">
        {error && (
          <div className="mb-4 font-mono text-[11px] px-3 py-2" style={{ color: '#FF3B30', border: '1px solid #2a1a1a' }}>
            {error}
          </div>
        )}

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-3 mb-6">
          <div className="flex flex-wrap gap-1">
            {TOPICS.map((t) => (
              <button
                key={t}
                onClick={() => handleTopic(t)}
                className="font-mono text-[11px] tracking-wide uppercase px-2 py-1 transition-colors"
                style={{
                  color: topic === t ? '#F5F5F5' : '#8c8c8c',
                  border: `1px solid ${topic === t ? '#8c8c8c' : '#262626'}`,
                  borderRadius: '2px',
                  background: 'transparent',
                }}
              >
                {t}
              </button>
            ))}
          </div>
          <input
            type="text"
            placeholder="SEARCH HEADLINES"
            aria-label="Search headlines"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setShown(PAGE) }}
            className="flex-1 min-w-48 font-mono text-[11px] px-3 py-1.5 outline-none"
            style={{
              background: '#101010',
              border: '1px solid #262626',
              borderRadius: '2px',
              color: '#F5F5F5',
            }}
          />
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 font-mono text-[11px] tracking-wide uppercase px-3 py-1.5 transition-opacity disabled:opacity-40"
            style={{
              color: '#F5F5F5',
              border: '1px solid #262626',
              borderRadius: '2px',
              background: 'transparent',
            }}
          >
            <RefreshCw size={10} className={refreshing ? 'sys-spin' : ''} />
            SCAN FEEDS
          </button>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 py-8" style={{ color: '#8c8c8c' }}>
            <Spinner />
            <span className="font-mono text-[11px] tracking-widest uppercase">SCANNING</span>
          </div>
        ) : filtered.length === 0 ? (
          <div className="font-mono text-[11px] py-8" style={{ color: '#808080' }}>
            {articles.length ? `No headlines match “${search}”` : 'No articles yet — scan feeds to load them'}
          </div>
        ) : (
          <div className="space-y-0">
            {filtered.slice(0, shown).map((a) => {
              const impLabel = a.importance_label ?? 'LOW'
              const impColor = impLabel === 'HIGH' ? '#FF9500' : impLabel === 'MEDIUM' ? '#929292' : '#808080'
              return (
                <div
                  key={a.id}
                  className="relative flex gap-3"
                  style={{ borderBottom: '1px solid #1a1a1a', paddingTop: 12, paddingBottom: 12 }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = '#101010')}
                  onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
                >
                  {/* Article thumbnail */}
                  <div
                    style={{
                      width: 72,
                      height: 54,
                      flexShrink: 0,
                      background: '#0d0d0d',
                      border: '1px solid #1a1a1a',
                      overflow: 'hidden',
                    }}
                  >
                    {a.image_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={a.image_url}
                        alt=""
                        style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                        loading="lazy"
                        onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
                      />
                    ) : (
                      <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                        <span style={{ fontFamily: 'monospace', fontSize: 11, color: '#808080' }}>NO IMG</span>
                      </div>
                    )}
                  </div>

                  {/* Article content */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span
                        className="font-mono text-[11px] tracking-widest uppercase px-1.5 py-0.5"
                        style={{ color: impColor, border: `1px solid ${impColor}22` }}
                      >
                        {impLabel}
                      </span>
                      <span className="font-mono text-[11px]" style={{ color: '#808080' }}>
                        {a.published_at ? new Date(a.published_at).toLocaleDateString('fr-FR') : '—'}
                      </span>
                      <span className="font-mono text-[11px]" style={{ color: '#808080' }}>·</span>
                      <span className="font-mono text-[11px]" style={{ color: '#8c8c8c' }}>{a.source_name}</span>
                    </div>
                    <div className="text-[13px] line-clamp-2 mb-1.5" style={{ color: '#F5F5F5', lineHeight: 1.4 }}>
                      {/* The ::after stretches this link over the whole row. */}
                      <Link href={`/france/news/story?id=${a.id}`} className="after:absolute after:inset-0">{a.title}</Link>
                    </div>
                    {a.ai?.summary && (
                      <div className="text-[11px] mb-1.5 line-clamp-1" style={{ color: '#929292' }}>
                        <span className="font-mono text-[11px] mr-1.5" style={{ color: '#8c8c8c' }}>AI</span>
                        {a.ai.summary}
                      </div>
                    )}
                    <div className="flex gap-1 flex-wrap items-center">
                      {a.topic_tags?.slice(0, 3).map((tag) => (
                        <span key={tag} className="font-mono text-[11px] tracking-wide uppercase px-1 py-0.5" style={{ color: '#8c8c8c', border: '1px solid #1a1a1a' }}>
                          {tag}
                        </span>
                      ))}
                      <InfoTypeLabel type={a.information_type} />
                    </div>
                  </div>

                  <a
                    href={a.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label={`Open original article: ${a.title}`}
                    style={{ color: '#808080', flexShrink: 0, alignSelf: 'center', position: 'relative', zIndex: 1, padding: 8 }}
                  >
                    <ExternalLink size={12} />
                  </a>
                </div>
              )
            })}
          </div>
        )}
        {!loading && filtered.length > shown && (
          <button onClick={() => setShown(shown + PAGE)} className="mt-4 w-full rounded border border-sys-border py-2 text-[13px] text-sys-muted hover:text-sys-text">
            Show more ({filtered.length - shown} left)
          </button>
        )}
        <p className="mt-4 text-[12px] text-sys-muted">International coverage and official releases are on <Link href="/intelligence" className="text-[#7db6f5] hover:underline">Today&apos;s Intelligence</Link>.</p>
      </div>

    </div>
  )
}
