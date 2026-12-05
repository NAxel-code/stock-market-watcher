import { NewsPage } from '@/components/layers/NewsPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <NewsPage layer={layer as Layer} />
}
