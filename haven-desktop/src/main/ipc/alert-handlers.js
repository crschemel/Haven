import crypto from 'crypto'
import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireSession, requireAdmin } from './middleware.js'
import { getChannel } from '../alerts/channel-registry.js'

export function registerAlertHandlers(authProvider) {
  ipcMain.handle('alertRules:list', async (_, args = {}) => {
    try {
      await requireSession(authProvider, args.token)
      const db = getDb()
      return db.prepare('SELECT * FROM alert_rule ORDER BY created_at DESC').all()
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('alertRules:listBySite', async (_, siteId, args = {}) => {
    try {
      const token = typeof siteId === 'object' ? siteId.token : args.token
      const id = typeof siteId === 'object' ? siteId.siteId : siteId
      await requireSession(authProvider, token)
      const db = getDb()
      return db.prepare('SELECT * FROM alert_rule WHERE site_id = ? ORDER BY created_at DESC').all(id)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('alertRules:create', async (_, data) => {
    try {
      await requireAdmin(authProvider, data.token)
      const db = getDb()
      const id = crypto.randomUUID()

      db.prepare(`
        INSERT INTO alert_rule (id, site_id, name, enabled, channel, config, ppe_classes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
      `).run(
        id,
        data.siteId,
        data.name,
        data.enabled !== undefined ? (data.enabled ? 1 : 0) : 1,
        data.channel,
        typeof data.config === 'string' ? data.config : JSON.stringify(data.config || {}),
        data.ppeClasses ? (typeof data.ppeClasses === 'string' ? data.ppeClasses : JSON.stringify(data.ppeClasses)) : null
      )

      return db.prepare('SELECT * FROM alert_rule WHERE id = ?').get(id)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('alertRules:update', async (_, id, data) => {
    try {
      const token = data?.token
      await requireAdmin(authProvider, token)
      const db = getDb()
      const ruleId = typeof id === 'object' ? id.id : id
      const updates = typeof id === 'object' ? id : data

      const fields = []
      const values = []
      if (updates.name !== undefined) { fields.push('name = ?'); values.push(updates.name) }
      if (updates.enabled !== undefined) { fields.push('enabled = ?'); values.push(updates.enabled ? 1 : 0) }
      if (updates.channel !== undefined) { fields.push('channel = ?'); values.push(updates.channel) }
      if (updates.config !== undefined) {
        fields.push('config = ?')
        values.push(typeof updates.config === 'string' ? updates.config : JSON.stringify(updates.config))
      }
      if (updates.ppeClasses !== undefined) {
        fields.push('ppe_classes = ?')
        values.push(typeof updates.ppeClasses === 'string' ? updates.ppeClasses : JSON.stringify(updates.ppeClasses))
      }

      if (fields.length > 0) {
        values.push(ruleId)
        db.prepare(`UPDATE alert_rule SET ${fields.join(', ')} WHERE id = ?`).run(...values)
      }

      return db.prepare('SELECT * FROM alert_rule WHERE id = ?').get(ruleId) || { error: 'Rule not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('alertRules:delete', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const ruleId = typeof id === 'object' ? id.id : id
      await requireAdmin(authProvider, token)
      const db = getDb()
      db.prepare('DELETE FROM alert_rule WHERE id = ?').run(ruleId)
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('alertRules:test', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const ruleId = typeof id === 'object' ? id.id : id
      await requireSession(authProvider, token)
      const db = getDb()
      const rule = db.prepare('SELECT * FROM alert_rule WHERE id = ?').get(ruleId)
      if (!rule) return { error: 'Rule not found' }

      const channel = getChannel(rule.channel)
      if (!channel) return { error: `Unknown channel: ${rule.channel}` }

      const config = JSON.parse(rule.config)
      const result = await channel.testConnection(config)
      return result
    } catch (err) {
      return { error: err.message }
    }
  })
}
