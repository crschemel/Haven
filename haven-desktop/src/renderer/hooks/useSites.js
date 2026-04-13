import { useApp } from '../context/AppContext'
import { useState, useCallback } from 'react'

export function useSites() {
  const { sites, refreshSites } = useApp()
  const [loading, setLoading] = useState(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      await refreshSites()
    } finally {
      setLoading(false)
    }
  }, [refreshSites])

  return { sites, loading, refresh }
}
