/** @type {import('next').NextConfig} */
// Two build modes:
//   default (local):  the France module talks to the FastAPI backend on localhost:8000
//   static (public):  NEXT_PUBLIC_DATA_MODE=static -> plain HTML/JSON export for GitHub Pages (no server, no costs)
const isStatic = process.env.NEXT_PUBLIC_DATA_MODE === 'static'
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || ''

const nextConfig = isStatic
  ? {
      transpilePackages: ['recharts'],
      output: 'export',
      basePath,
      trailingSlash: true,
      images: { unoptimized: true },
    }
  : {
      transpilePackages: ['recharts'],
      async rewrites() {
        return [
          {
            source: '/api/:path*',
            destination: `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/:path*`,
          },
        ]
      },
    }

export default nextConfig
