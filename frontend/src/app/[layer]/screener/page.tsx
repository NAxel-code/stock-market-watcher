import { ScreenerPage } from '@/components/layers/ScreenerPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <ScreenerPage layer={layer as Layer} />
}
