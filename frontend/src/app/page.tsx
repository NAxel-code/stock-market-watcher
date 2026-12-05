import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { DEFAULT_LAYER, LAYER_COOKIE, isLayer, layerHref } from '@/lib/markets'

/** `/` opens the last visited layer, or Global on a first visit. */
export default async function RootPage() {
  const saved = (await cookies()).get(LAYER_COOKIE)?.value
  redirect(layerHref(isLayer(saved) ? saved : DEFAULT_LAYER))
}
