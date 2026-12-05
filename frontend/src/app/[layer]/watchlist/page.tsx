import { WatchlistPage } from '@/components/layers/WatchlistPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <WatchlistPage layer={layer as Layer} />
}
