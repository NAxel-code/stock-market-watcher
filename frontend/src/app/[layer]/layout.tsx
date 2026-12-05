import { notFound } from 'next/navigation'
import { LayerTracker } from '@/components/layout/LayerTracker'
import { LAYERS, isLayer } from '@/lib/markets'

export const dynamicParams = false

export function generateStaticParams() {
  return LAYERS.map((layer) => ({ layer }))
}

export default async function LayerLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ layer: string }>
}) {
  const { layer } = await params
  if (!isLayer(layer)) notFound()
  return (
    <>
      <LayerTracker layer={layer} />
      {children}
    </>
  )
}
