import type { NextConfig } from "next";

const nextConfig: NextConfig = {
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
