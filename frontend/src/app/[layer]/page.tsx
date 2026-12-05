import { redirect } from 'next/navigation'

export default async function LayerIndex({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  redirect(`/${layer}/overview`)
}
