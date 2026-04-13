import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireSession } from './middleware.js'

export function registerViolationHandlers(authProvider) {
  ipcMain.handle('violations:list', async (_, opts = {}) => {
    try {
      const user = await requireSession(authProvider, opts.token)
      const db = getDb()

      let sql = 'SELECT v.*, c.name as camera_name, s.name as site_name FROM violation v'
      sql += ' LEFT JOIN camera c ON v.camera_id = c.id'
      sql += ' LEFT JOIN site s ON v.site_id = s.id'

      const conditions = []
      const params = []

      if (opts.siteId) {
        conditions.push('v.site_id = ?')
        params.push(opts.siteId)
      }
      if (opts.cameraId) {
        conditions.push('v.camera_id = ?')
        params.push(opts.cameraId)
      }
      if (opts.since) {
        conditions.push('v.timestamp > ?')
        params.push(opts.since)
      }

      if (conditions.length > 0) {
        sql += ' WHERE ' + conditions.join(' AND ')
      }

      sql += ' ORDER BY v.timestamp DESC'
      const limit = opts.limit || 200
      sql += ' LIMIT ?'
      params.push(limit)

      return db.prepare(sql).all(...params)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('violations:acknowledge', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const violationId = typeof id === 'object' ? id.id : id
      const user = await requireSession(authProvider, token)
      const db = getDb()

      db.prepare(
        'UPDATE violation SET acknowledged = 1, acknowledged_by = ? WHERE id = ?'
      ).run(user.id, violationId)

      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })
}
