import Link from 'next/link'

export default function NotFound() {
  return (
    <div className="mx-auto max-w-[640px] px-4 py-24 text-center">
      <div className="sys-label mb-2">404</div>
      <h1 className="text-[22px] font-medium text-sys-text">That page doesn&apos;t exist</h1>
      <p className="mt-3 text-[14px] text-sys-muted">The link may be old, or the item has dropped out of the latest data.</p>
      <p className="mt-6 flex flex-wrap justify-center gap-4 text-[14px]">
        {[['/', 'Overview'], ['/france/news', 'News'], ['/history', 'History'], ['/themes', 'Themes']].map(([href, label]) => (
          <Link key={href} href={href} className="text-[#7db6f5] hover:underline">{label}</Link>
        ))}
      </p>
    </div>
  )
}
