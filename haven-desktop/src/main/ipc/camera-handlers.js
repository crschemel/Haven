import crypto from 'crypto'
import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireSession, requireAdmin } from './middleware.js'
import { testConnection, getProxyStreamUrl } from '../camera-manager.js'

export function registerCameraHandlers(authProvider, cameraManager) {
  ipcMain.handle('cameras:list', async (_, args = {}) => {
    try {
      await requireSession(authProvider, args.token)
      const db = getDb()
      return db.prepare(`
        SELECT c.*, s.name as site_name
        FROM camera c
        LEFT JOIN site s ON c.site_id = s.id
        ORDER BY c.name
      `).all()
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:listBySite', async (_, siteId, args = {}) => {
    try {
      const token = typeof siteId === 'object' ? siteId.token : args.token
      const id = typeof siteId === 'object' ? siteId.siteId : siteId
      await requireSession(authProvider, token)
      const db = getDb()
      return db.prepare('SELECT * FROM camera WHERE site_id = ? ORDER BY name').all(id)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:get', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const cameraId = typeof id === 'object' ? id.id : id
      await requireSession(authProvider, token)
      const db = getDb()
      return db.prepare(`
        SELECT c.*, s.name as site_name
        FROM camera c
        LEFT JOIN site s ON c.site_id = s.id
        WHERE c.id = ?
      `).get(cameraId) || { error: 'Camera not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:create', async (_, data) => {
    try {
      const user = await requireAdmin(authProvider, data.token)
      const db = getDb()
      const id = crypto.randomUUID()

      // Default name: "Haven Camera NN"
      let name = data.name
      if (!name) {
        const count = db.prepare('SELECT COUNT(*) as count FROM camera').get()
        name = `Haven Camera ${String(count.count + 1).padStart(2, '0')}`
      }

      db.prepare(`
        INSERT INTO camera (id, site_id, name, ip, port)
        VALUES (?, ?, ?, ?, ?)
      `).run(id, data.siteId, name, data.ip, data.port || 8765)

      // Start polling the new camera
      const { addCamera } = await import('../camera-manager.js')
      addCamera({ id, name, ip: data.ip, port: data.port || 8765, siteId: data.siteId })

      return db.prepare('SELECT * FROM camera WHERE id = ?').get(id)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:update', async (_, id, data) => {
    try {
      const token = data?.token
      await requireAdmin(authProvider, token)
      const db = getDb()
      const cameraId = typeof id === 'object' ? id.id : id
      const updates = typeof id === 'object' ? id : data

      const fields = []
      const values = []
      if (updates.name !== undefined) { fields.push('name = ?'); values.push(updates.name) }
      if (updates.ip !== undefined) { fields.push('ip = ?'); values.push(updates.ip) }
      if (updates.port !== undefined) { fields.push('port = ?'); values.push(updates.port) }
      if (updates.siteId !== undefined) { fields.push('site_id = ?'); values.push(updates.siteId) }

      if (fields.length > 0) {
        values.push(cameraId)
        db.prepare(`UPDATE camera SET ${fields.join(', ')} WHERE id = ?`).run(...values)
      }

      // If IP or port changed, restart polling
      if (updates.ip !== undefined || updates.port !== undefined) {
        const { removeCamera, addCamera } = await import('../camera-manager.js')
        const row = db.prepare('SELECT * FROM camera WHERE id = ?').get(cameraId)
        if (row) {
          removeCamera(cameraId)
          addCamera({ id: cameraId, name: row.name, ip: row.ip, port: row.port, siteId: row.site_id })
        }
      }

      return db.prepare('SELECT * FROM camera WHERE id = ?').get(cameraId) || { error: 'Camera not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:delete', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const cameraId = typeof id === 'object' ? id.id : id
      await requireAdmin(authProvider, token)
      const db = getDb()

      // Stop polling
      const { removeCamera } = await import('../camera-manager.js')
      removeCamera(cameraId)

      // Delete violations for this camera, then the camera
      db.prepare('DELETE FROM violation WHERE camera_id = ?').run(cameraId)
      db.prepare('DELETE FROM camera WHERE id = ?').run(cameraId)
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:test', async (_, data) => {
    try {
      return await testConnection(data.ip, data.port)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('cameras:getStreamUrl', async (_, id, args = {}) => {
    try {
      const cameraId = typeof id === 'object' ? id.id : id
      return getProxyStreamUrl(cameraId)
    } catch (err) {
      return { error: err.message }
    }
  })
}
