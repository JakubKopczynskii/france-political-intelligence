import type { Metadata, Viewport } from 'next'
import localFont from 'next/font/local'
import './globals.css'
import { AppNav } from '@/components/layout/AppNav'
import { Footer } from '@/components/layout/Footer'
import { StaleBanner } from '@/components/meridian/StaleBanner'
import { readData } from '@/lib/meridian/data'
import type { Manifest } from '@/lib/meridian/types'

const geist = localFont({ src: './fonts/GeistVF.woff', variable: '--font-geist-sans', weight: '100 900' })
const geistMono = localFont({ src: './fonts/GeistMonoVF.woff', variable: '--font-geist-mono', weight: '100 900' })

export const metadata: Metadata = {
  title: { default: 'Meridian — global economic intelligence', template: '%s · Meridian' },
  description:
    'Independent global economic intelligence: today’s events, historical echoes, scenarios, market impact and a public, scored prediction record. Research tool, not investment advice.',
}

export const viewport: Viewport = { themeColor: '#090909', width: 'device-width', initialScale: 1 }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const manifest = readData<Manifest>('manifest.json')
  const failed = manifest ? Object.entries(manifest.steps).filter(([, s]) => !s.ok).map(([k]) => k) : []
  return (
    <html lang="en-GB" className={`${geist.variable} ${geistMono.variable}`}>
      <body className="min-h-screen bg-sys-bg text-sys-text">
        <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-sys-surface focus:px-3 focus:py-2">Skip to content</a>
        <AppNav />
        <StaleBanner generatedAt={manifest?.generated_at} staleAfterHours={manifest?.stale_after_hours} failedSteps={failed} />
        <main id="content" className="pb-20 md:pb-0">
          {children}
          <Footer disclaimer={manifest?.disclaimer} generatedAt={manifest?.generated_at} />
        </main>
      </body>
    </html>
  )
}
