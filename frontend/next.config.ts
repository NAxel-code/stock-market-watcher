import type { NextConfig } from "next";

// SEC8: no other site may frame the app (clickjacking), and pages cannot be re-based or post forms elsewhere.
// Scripts are not restricted yet: Next.js inlines its own, which needs a nonce per request.
const securityHeaders = [
  {
    key: 'Content-Security-Policy',
    value: "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'",
  },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
]

const nextConfig: NextConfig = {
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }]
  },
  async rewrites() {
    return [
      {
        source: '/api/v1/:path*',
        destination: 'http://localhost:8000/api/v1/:path*',
      },
    ]
  },
  async redirects() {
    return [
      {
        source: '/stock/:ticker*',
        destination: '/stocks/:ticker*',
        permanent: true,
      },
      // Pre-layer routes now live under /global/<page>
      { source: '/markets', destination: '/global/overview', permanent: true },
      ...['portfolio', 'watchlist', 'map', 'screener', 'calendar', 'news', 'macro', 'models'].map((page) => ({
        source: `/${page}`,
        destination: `/global/${page}`,
        permanent: true,
      })),
    ]
  },
};

export default nextConfig;
