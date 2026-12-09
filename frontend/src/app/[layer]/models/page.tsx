import { redirect } from 'next/navigation'
import { ModelsPage } from '@/components/layers/ModelsPage'

// P9: Models is about the whole Group, so it lives on Global only; a market tab's copy sends you there.
export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  if (layer !== 'global') redirect('/global/models')
  return <ModelsPage layer="global" />
}
