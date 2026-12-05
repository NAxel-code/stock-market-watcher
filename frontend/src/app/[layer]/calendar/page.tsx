import { CalendarPage } from '@/components/layers/CalendarPage'
import type { Layer } from '@/lib/markets'

export default async function Page({ params }: { params: Promise<{ layer: string }> }) {
  const { layer } = await params
  return <CalendarPage layer={layer as Layer} />
}
