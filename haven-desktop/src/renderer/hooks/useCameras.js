import { useMemo } from 'react'
import { useApp } from '../context/AppContext'

export function useCameras(siteId = null) {
  const { cameras, camerasBySite, stats } = useApp()

  const cameraList = useMemo(() => {
    if (!siteId) return Object.values(cameras)
    const ids = camerasBySite[siteId] || []
    return ids.map(id => cameras[id]).filter(Boolean)
  }, [cameras, camerasBySite, siteId])

  // Merge stats into cameras
  const camerasWithStats = useMemo(() => {
    return cameraList.map(cam => ({
      ...cam,
      stats: stats[cam.id] || cam.stats || {},
    }))
  }, [cameraList, stats])

  return { cameras: camerasWithStats }
}
