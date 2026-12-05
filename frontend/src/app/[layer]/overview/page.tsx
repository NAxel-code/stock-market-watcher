import { OverviewPage } from '@/components/layers/OverviewPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <OverviewPage layer={layer as Layer} />
}
