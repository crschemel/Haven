import { ipcMain } from 'electron'
import { getDb } from '../database.js'
import { requireAdmin } from './middleware.js'

export function registerUserHandlers(authProvider) {
  ipcMain.handle('users:list', async (_, args = {}) => {
    try {
      const user = await requireAdmin(authProvider, args.token)
      const db = getDb()
      return db.prepare(
        'SELECT id, org_id, email, display_name, role, created_at, last_login_at FROM user WHERE org_id = ? ORDER BY display_name'
      ).all(user.orgId)
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('users:create', async (_, data) => {
    try {
      const admin = await requireAdmin(authProvider, data.token)
      const newUser = await authProvider.createUser({
        orgId: admin.orgId,
        email: data.email,
        displayName: data.displayName,
        password: data.password,
        role: data.role || 'operator'
      })
      return newUser
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('users:update', async (_, id, data) => {
    try {
      const token = data?.token
      const admin = await requireAdmin(authProvider, token)
      const userId = typeof id === 'object' ? id.id : id
      const updates = typeof id === 'object' ? id : data

      // Cannot change own role
      if (userId === admin.id && updates.role !== undefined && updates.role !== admin.role) {
        return { error: 'Cannot change your own role' }
      }

      const db = getDb()
      const fields = []
      const values = []
      if (updates.displayName !== undefined) { fields.push('display_name = ?'); values.push(updates.displayName) }
      if (updates.email !== undefined) { fields.push('email = ?'); values.push(updates.email) }
      if (updates.role !== undefined) { fields.push('role = ?'); values.push(updates.role) }

      // If password is being updated, hash it
      if (updates.password) {
        const bcrypt = await import('bcryptjs')
        fields.push('password_hash = ?')
        values.push(bcrypt.hashSync(updates.password, 10))
      }

      if (fields.length > 0) {
        values.push(userId)
        db.prepare(`UPDATE user SET ${fields.join(', ')} WHERE id = ?`).run(...values)
      }

      const updated = db.prepare(
        'SELECT id, org_id, email, display_name, role, created_at, last_login_at FROM user WHERE id = ?'
      ).get(userId)
      return updated || { error: 'User not found' }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('users:delete', async (_, id, args = {}) => {
    try {
      const token = typeof id === 'object' ? id.token : args.token
      const userId = typeof id === 'object' ? id.id : id
      const admin = await requireAdmin(authProvider, token)

      // Cannot delete self
      if (userId === admin.id) {
        return { error: 'Cannot delete your own account' }
      }

      const db = getDb()
      // Delete user sessions first
      db.prepare('DELETE FROM session WHERE user_id = ?').run(userId)
      db.prepare('DELETE FROM user WHERE id = ?').run(userId)
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })
}
