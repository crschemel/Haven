import { ipcMain } from 'electron'
import { requireSession } from './middleware.js'
import { getCameraState, getAllCameraStates, getCamerasBySite } from '../camera-manager.js'

export function registerStatsHandlers(authProvider, cameraManager) {
  ipcMain.handle('stats:camera', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const cameraId = typeof id === 'object' ? id.id : id
      await requireSession(authProvider, token)
      const state = getCameraState(cameraId)
      return state?.stats ?? null
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('stats:site', async (_, siteId, args = {}) => {
    try {
      const token = typeof siteId === 'object' ? siteId.token : args.token
      const id = typeof siteId === 'object' ? siteId.siteId : siteId
      await requireSession(authProvider, token)
      const cameras = getCamerasBySite(id)
      return {
        siteId: id,
        cameraCount: cameras.length,
        online: cameras.filter(c => c.status === 'online').length,
        offline: cameras.filter(c => c.status === 'offline').length,
        cameras: cameras.map(c => ({
          id: c.id,
          name: c.name,
          status: c.status,
          stats: c.stats
        }))
      }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('stats:allSites', async (_, args = {}) => {
    try {
      await requireSession(authProvider, args.token)
      const all = getAllCameraStates()
      return {
        totalCameras: all.length,
        online: all.filter(c => c.status === 'online').length,
        offline: all.filter(c => c.status === 'offline').length,
        cameras: all.map(c => ({
          id: c.id,
          name: c.name,
          siteId: c.siteId,
          status: c.status,
          stats: c.stats
        }))
      }
    } catch (err) {
      return { error: err.message }
    }
  })
}
