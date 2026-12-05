import { ModelsPage } from '@/components/layers/ModelsPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <ModelsPage layer={layer as Layer} />
}
