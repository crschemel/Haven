import crypto from 'crypto'
import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireAdmin } from './middleware.js'

export function registerApiKeyHandlers(authProvider) {
  ipcMain.handle('apiKeys:list', async (_, args = {}) => {
    try {
      const user = await requireAdmin(authProvider, args.token)
      const db = getDb()
      // Return keys without the hash — show prefix only
      return db.prepare(
        'SELECT id, org_id, name, key_prefix, permissions, created_at, last_used_at, revoked_at FROM api_key WHERE org_id = ? ORDER BY created_at DESC'
      ).all(user.orgId)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('apiKeys:create', async (_, data) => {
    try {
      const user = await requireAdmin(authProvider, data.token)
      const db = getDb()

      // Generate a random API key
      const rawKey = `hvn_${crypto.randomBytes(24).toString('hex')}`
      const keyHash = crypto.createHash('sha256').update(rawKey).digest('hex')
      const keyPrefix = rawKey.slice(0, 11) + '...'

      const id = crypto.randomUUID()
      const permissions = data.permissions
        ? (typeof data.permissions === 'string' ? data.permissions : JSON.stringify(data.permissions))
        : '["read"]'

      db.prepare(`
        INSERT INTO api_key (id, org_id, name, key_hash, key_prefix, permissions)
        VALUES (?, ?, ?, ?, ?, ?)
      `).run(id, user.orgId, data.name, keyHash, keyPrefix, permissions)

      // Return the full key ONCE — it cannot be retrieved again
      return {
        id,
        name: data.name,
        key: rawKey,
        keyPrefix,
        permissions: JSON.parse(permissions),
        createdAt: new Date().toISOString()
      }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('apiKeys:revoke', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const keyId = typeof id === 'object' ? id.id : id
      await requireAdmin(authProvider, token)
      const db = getDb()
      db.prepare("UPDATE api_key SET revoked_at = datetime('now') WHERE id = ?").run(keyId)
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })
}
