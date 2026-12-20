import type { CoverImage } from '@/lib/coverage/types'

/** An open-licence illustration. It illustrates the topic or place, never the event itself, and says so. */
export function Picture({ image, className = '', priority = false }: { image: CoverImage | null; className?: string; priority?: boolean }) {
  if (!image) return null
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={image.url} alt={image.caption} loading={priority ? 'eager' : 'lazy'} decoding="async"
      className={`bg-sys-elevated object-cover ${className}`} />
  )
}

export function Credit({ image }: { image: CoverImage | null }) {
  if (!image) return null
  return (
    <figcaption className="mt-1.5 text-[11px] leading-snug text-sys-dim">
      Illustration: {image.caption}. {image.credit}, {' '}
      <a href={image.page} target="_blank" rel="noopener noreferrer" className="underline hover:text-sys-muted">{image.license}</a>.
    </figcaption>
  )
}
