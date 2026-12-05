'use client'

import { useEffect } from 'react'
import { LAYER_COOKIE, type Layer } from '@/lib/markets'
import { useUIStore } from '@/stores/useUIStore'

/** Remembers the last visited layer (store for the client, cookie for the `/` redirect). */
export function LayerTracker({ layer }: { layer: Layer }) {
  const setLastLayer = useUIStore((s) => s.setLastLayer)
  useEffect(() => {
    setLastLayer(layer)
    document.cookie = `${LAYER_COOKIE}=${layer}; path=/; max-age=31536000; samesite=lax`
  }, [layer, setLastLayer])
  return null
}
