import { MapPage } from '@/components/layers/MapPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <MapPage layer={layer as Layer} />
}
