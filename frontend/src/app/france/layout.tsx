import type { Metadata } from 'next'
import { FranceNav } from '@/components/layout/FranceNav'

export const metadata: Metadata = { title: 'France 2027' }

export default function FranceLayout({ children }: { children: React.ReactNode }) {
  return (
    <div>
      <FranceNav />
      {/* The original module was designed for desktop; on small screens it scrolls sideways instead of breaking. */}
      <div className="overflow-x-auto">
        <div className="min-h-[60vh] min-w-0">{children}</div>
      </div>
    </div>
  )
}
