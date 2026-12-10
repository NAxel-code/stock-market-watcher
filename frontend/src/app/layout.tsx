import type { Metadata } from 'next'
import { GeistSans } from 'geist/font/sans'
import { GeistMono } from 'geist/font/mono'
import './globals.css'
import { Providers } from '@/components/providers'
import { Navbar } from '@/components/layout/Navbar'
import { Geist } from "next/font/google";
import { cn } from "@/lib/utils";

const geist = Geist({subsets:['latin'],variable:'--font-sans'});

export const metadata: Metadata = {
  title: 'TetraHedge — Real-Time Equity & Quant Intelligence Terminal',
  description: 'Stock watcher for US, Singapore (SGX) and Indonesian (IDX) equities: per-market news, screener, calendar, macro and portfolio analytics.',
  icons: {
    icon: [
      { url: '/favicon.svg', type: 'image/svg+xml' },
      { url: '/icon.svg', type: 'image/svg+xml' },
    ],
    shortcut: '/favicon.svg',
    apple: '/icon.svg',
  },
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={cn("font-sans", geist.variable)}>
      <body className={`${GeistSans.variable} ${GeistMono.variable} font-sans antialiased bg-[#09090b] text-[#f4f4f5] selection:bg-zinc-700 selection:text-white`}>
        <Providers>
          <div className="min-h-screen flex flex-col">
            <Navbar />
            <main className="flex-1 container mx-auto px-3 sm:px-4 pt-4 sm:pt-6 pb-20 sm:pb-8 max-w-7xl">
              {children}
            </main>
          </div>
        </Providers>
      </body>
    </html>
  )
}
