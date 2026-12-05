import { SectorsPage } from '@/components/layers/SectorsPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <SectorsPage layer={layer as Layer} />
}
