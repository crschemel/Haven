import { ipcMain } from 'electron'
import { requireSession } from './middleware.js'
import { serviceAction } from '../camera-manager.js'

export function registerServiceHandlers(authProvider, cameraManager) {
  ipcMain.handle('service:action', async (_, data) => {
    try {
      await requireSession(authProvider, data.token)
      return await serviceAction(data.cameraId, data.action)
    } catch (err) {
      return { error: err.message }
    }
  })
}
