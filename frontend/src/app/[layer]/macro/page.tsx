import { MacroPage } from '@/components/layers/MacroPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <MacroPage layer={layer as Layer} />
}
