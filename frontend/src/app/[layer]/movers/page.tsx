import { MoversPage } from '@/components/layers/MoversPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <MoversPage layer={layer as Layer} />
}
