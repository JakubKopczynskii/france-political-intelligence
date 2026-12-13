import Link from 'next/link'

export function Footer({ disclaimer, generatedAt }: { disclaimer?: string; generatedAt?: string }) {
  return (
    <footer className="mt-12 border-t border-sys-border">
      <div className="mx-auto max-w-[1280px] px-4 py-8 md:px-6 text-[12px] leading-relaxed text-sys-dim">
        <p className="max-w-3xl">{disclaimer ?? 'Research and educational tool. Not investment advice.'}</p>
        <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1">
          <Link href="/methodology" className="hover:text-sys-muted">Methodology</Link>
          <Link href="/sources" className="hover:text-sys-muted">Data sources &amp; licences</Link>
          <Link href="/tracker" className="hover:text-sys-muted">Track record</Link>
          <Link href="/france" className="hover:text-sys-muted">France 2027 module</Link>
          {generatedAt && <span>Data built {generatedAt.slice(0, 16).replace('T', ' ')} UTC</span>}
        </p>
      </div>
    </footer>
  )
}
