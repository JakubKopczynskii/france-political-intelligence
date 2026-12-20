'use client'

import { useEffect, useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import Link from 'next/link'
import { api } from '@/lib/api'
import type { Article, HealthResponse, Portfolio, Scenario } from '@/lib/types'
import { Header } from '@/components/layout/Header'

function Spinner() {
  return (
    <div
      className="sys-spin"
      style={{
        width: 14,
        height: 14,
        borderRadius: '50%',
        border: '1px solid #262626',
        borderTopColor: '#929292',
      }}
    />
  )
}

function StatRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div
      className="flex items-center justify-between py-3"
      style={{ borderBottom: '1px solid #262626' }}
    >
      <span className="font-mono text-[11px] tracking-widest uppercase" style={{ color: '#8c8c8c' }}>
        {label}
      </span>
      <span className="font-mono text-[13px] font-medium" style={{ color: '#F5F5F5' }}>
        {value}
      </span>
    </div>
  )
}

export default function OverviewPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [latest, setLatest] = useState<Article[]>([])
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    Promise.all([
      api.health().catch(() => null),
      api.getScenarios().catch(() => [] as Scenario[]),
      api.getNews({ limit: 200 }).catch(() => [] as Article[]),
      api.getDemoPortfolio().catch(() => null),
    ])
      .then(([h, s, e, p]) => {
        setHealth(h)
        setScenarios(s)
        // Real articles only, newest first, most relevant ones.
        setLatest(e.filter(a => !a.is_synthetic && ((a.story?.themes.length ?? 0) > 0 || (a.story?.other_themes.length ?? 0) > 0))
          .sort((x, y) => (y.published_at ?? '').localeCompare(x.published_at ?? '')).slice(0, 6))
        setPortfolio(p)
        setError(null)
      })
      .catch((err: unknown) => setError(String(err)))
      .finally(() => setLoading(false))
  }, [])

  const connected = health !== null
  const probSum = scenarios.reduce((acc, s) => acc + s.probability, 0)

  const sectorData = portfolio?.holdings.reduce<Record<string, number>>(
    (acc, h) => {
      const sec = h.sector ?? (h.symbol === 'CASH' ? 'Cash' : 'Unclassified')
      acc[sec] = (acc[sec] ?? 0) + h.weight
      return acc
    },
    {}
  ) ?? {}

  const sectorChart = Object.entries(sectorData)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 7)
    .map(([sector, weight]) => ({ sector, weight: Math.round(weight * 100) }))

  return (
    <div className="flex flex-col h-full">
      <Header
        title="Overview"
        lastRefresh={health?.last_refresh}
        isConnected={connected}
        showDemoLabel={health?.demo_mode ?? true}
      />

      <div className="flex-1 p-6 overflow-auto">
        {error && (
          <div
            className="mb-6 px-4 py-3 font-mono text-[11px]"
            style={{ color: '#FF3B30', border: '1px solid #2a1a1a', borderRadius: '2px' }}
          >
            BACKEND ERROR — {error}
          </div>
        )}

        {loading ? (
          <div className="flex items-center gap-2 py-8" style={{ color: '#8c8c8c' }}>
            <Spinner />
            <span className="font-mono text-[11px] tracking-widest uppercase">SCANNING</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Left column */}
            <div className="lg:col-span-1">
              <div className="font-mono text-[11px] tracking-widest uppercase mb-3" style={{ color: '#8c8c8c' }}>
                SYSTEM STATUS
              </div>
              <div>
                <StatRow label="ARTICLES" value={health?.article_count ?? 0} />
                <StatRow label="EVENTS" value={health?.event_count ?? 0} />
                <StatRow label="SCENARIOS" value={scenarios.length} />
                <StatRow
                  label="PORTFOLIO"
                  value={portfolio ? `€${(portfolio.total_value / 1000).toFixed(0)}k` : '—'}
                />
                <StatRow label="HOLDINGS" value={portfolio?.holdings.length ?? 0} />
              </div>

              {scenarios.length > 0 && Math.abs(probSum - 1) > 0.01 && (
                <div
                  className="mt-4 px-3 py-2 font-mono text-[11px]"
                  style={{ color: '#FF3B30', border: '1px solid #2a1a1a' }}
                >
                  PROB SUM = {(probSum * 100).toFixed(1)}% — MUST BE 100%
                </div>
              )}

              <div className="mt-8">
                <div className="font-mono text-[11px] tracking-widest uppercase mb-3" style={{ color: '#8c8c8c' }}>
                  POLITICAL SCENARIOS
                </div>
                {scenarios.map((s) => (
                  <div
                    key={s.id}
                    className="py-3 flex items-baseline justify-between"
                    style={{ borderBottom: '1px solid #262626' }}
                  >
                    <span className="text-[12px]" style={{ color: '#929292' }}>
                      {s.display_name}
                    </span>
                    <span className="font-mono text-[13px] font-medium" style={{ color: '#F5F5F5' }}>
                      {(s.probability * 100).toFixed(0)}%
                    </span>
                  </div>
                ))}
                {scenarios.length > 0 && (
                  <div className="pt-2">
                    <span className="font-mono text-[11px]" style={{ color: '#808080' }}>
                      ILLUSTRATIVE ANALYST INPUT
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Right columns */}
            <div className="lg:col-span-2 flex flex-col gap-8">
              {/* Sector exposure */}
              <div>
                <div className="font-mono text-[11px] tracking-widest uppercase mb-4" style={{ color: '#8c8c8c' }}>
                  PORTFOLIO SECTOR EXPOSURE
                </div>
                {sectorChart.length === 0 ? (
                  <div className="font-mono text-[11px] py-4" style={{ color: '#808080' }}>
                    NO PORTFOLIO LOADED
                  </div>
                ) : (
                  <div style={{ height: 210 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={sectorChart} layout="vertical" margin={{ left: 0, right: 8 }}>
                        <XAxis
                          type="number"
                          tick={{ fill: '#8c8c8c', fontSize: 11, fontFamily: 'Geist Mono' }}
                          unit="%"
                          axisLine={false}
                          tickLine={false}
                        />
                        <YAxis
                          type="category"
                          dataKey="sector"
                          interval={0}
                          tick={{ fill: '#929292', fontSize: 11, fontFamily: 'Geist Mono' }}
                          width={110}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          contentStyle={{
                            background: '#101010',
                            border: '1px solid #262626',
                            borderRadius: 2,
                            fontSize: 11,
                            fontFamily: 'Geist Mono',
                            color: '#F5F5F5',
                          }}
                          cursor={{ fill: '#151515' }}
                          formatter={(v: unknown) => [`${v as number}%`, 'WEIGHT']}
                        />
                        <Bar dataKey="weight" radius={0} maxBarSize={8}>
                          {sectorChart.map((_, i) => (
                            <Cell
                              key={i}
                              fill={i === 0 ? '#F5F5F5' : '#262626'}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              {/* Latest news */}
              <div>
                <div className="font-mono text-[11px] tracking-widest uppercase mb-3" style={{ color: '#8c8c8c' }}>
                  LATEST RELEVANT NEWS
                </div>
                {latest.length === 0 ? (
                  <div className="font-mono text-[11px] py-4" style={{ color: '#8c8c8c' }}>No news yet — refresh the feeds.</div>
                ) : latest.map((a) => (
                  <Link key={a.id} href={`/france/news/story?id=${a.id}`} className="block py-3 hover:underline" style={{ borderBottom: '1px solid #262626' }}>
                    <div className="text-[13px]" style={{ color: '#F5F5F5' }}>{a.title}</div>
                    <div className="mt-1 font-mono text-[11px]" style={{ color: '#8c8c8c' }}>{a.source_name}</div>
                  </Link>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
