import crypto from 'crypto'
import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireSession, requireAdmin } from './middleware.js'

export function registerSiteHandlers(authProvider) {
  ipcMain.handle('sites:list', async (_, args = {}) => {
    try {
      const user = await requireSession(authProvider, args.token)
      const db = getDb()
      return db.prepare('SELECT * FROM site WHERE org_id = ? ORDER BY name').all(user.orgId)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('sites:get', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const siteId = typeof id === 'object' ? id.id : id
      await requireSession(authProvider, token)
      const db = getDb()
      return db.prepare('SELECT * FROM site WHERE id = ?').get(siteId) || { error: 'Site not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('sites:create', async (_, data) => {
    try {
      const user = await requireAdmin(authProvider, data.token)
      const db = getDb()
      const id = crypto.randomUUID()
      db.prepare('INSERT INTO site (id, org_id, name, address) VALUES (?, ?, ?, ?)')
        .run(id, user.orgId, data.name, data.address || null)
      return db.prepare('SELECT * FROM site WHERE id = ?').get(id)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('sites:update', async (_, id, data) => {
    try {
      const token = data?.token
      await requireAdmin(authProvider, token)
      const db = getDb()
      const siteId = typeof id === 'object' ? id.id : id
      const updates = typeof id === 'object' ? id : data
      if (updates.name !== undefined) {
        db.prepare('UPDATE site SET name = ? WHERE id = ?').run(updates.name, siteId)
      }
      if (updates.address !== undefined) {
        db.prepare('UPDATE site SET address = ? WHERE id = ?').run(updates.address, siteId)
      }
      return db.prepare('SELECT * FROM site WHERE id = ?').get(siteId) || { error: 'Site not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('sites:delete', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const siteId = typeof id === 'object' ? id.id : id
      await requireAdmin(authProvider, token)
      const db = getDb()

      // Check no cameras assigned
      const cameraCount = db.prepare('SELECT COUNT(*) as count FROM camera WHERE site_id = ?').get(siteId)
      if (cameraCount.count > 0) {
        return { error: 'Cannot delete site with cameras assigned. Remove cameras first.' }
      }

      db.prepare('DELETE FROM alert_rule WHERE site_id = ?').run(siteId)
      db.prepare('DELETE FROM site WHERE id = ?').run(siteId)
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })
}
