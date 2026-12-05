import { PortfolioPage } from '@/components/layers/PortfolioPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <PortfolioPage layer={layer as Layer} />
}
