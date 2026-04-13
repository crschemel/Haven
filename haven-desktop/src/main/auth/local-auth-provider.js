/**
 * LocalAuthProvider — SQLite-backed authentication.
 *
 * Passwords are hashed with bcryptjs (pure JS, no native dep).
 * Session tokens are 32 random bytes (hex), stored in the session table.
 */

import crypto from 'crypto'
import bcrypt from 'bcryptjs'
import { getDb } from '../database.js'
import { AuthProvider } from './auth-provider.js'

const SESSION_DURATION_DAYS = 30

export class LocalAuthProvider extends AuthProvider {
  /**
   * Log in with email and password.
   * Returns { user, token } on success, throws on failure.
   */
  async login(email, password) {
    const db = getDb()
    const row = db.prepare('SELECT * FROM user WHERE email = ?').get(email)
    if (!row) throw new Error('Invalid email or password')

    const valid = bcrypt.compareSync(password, row.password_hash)
    if (!valid) throw new Error('Invalid email or password')

    // Update last_login_at
    db.prepare('UPDATE user SET last_login_at = datetime(\'now\') WHERE id = ?').run(row.id)

    const token = _createSession(db, row.id)
    return {
      user: _safeUser(row),
      token
    }
  }

  /**
   * Validate a session token. Returns user object or null.
   */
  async validateSession(token) {
    if (!token) return null
    const db = getDb()
    const session = db.prepare(
      'SELECT * FROM session WHERE id = ? AND expires_at > datetime(\'now\')'
    ).get(token)
    if (!session) return null

    const user = db.prepare('SELECT * FROM user WHERE id = ?').get(session.user_id)
    if (!user) return null

    return _safeUser(user)
  }

  /**
   * Delete a session (logout).
   */
  async logout(token) {
    if (!token) return
    const db = getDb()
    db.prepare('DELETE FROM session WHERE id = ?').run(token)
  }

  /**
   * Create a new user. Returns the user object (without password hash).
   */
  async createUser({ orgId, email, displayName, password, role }) {
    const db = getDb()
    const id = crypto.randomUUID()
    const passwordHash = bcrypt.hashSync(password, 10)

    db.prepare(`
      INSERT INTO user (id, org_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run(id, orgId, email, displayName, passwordHash, role)

    return {
      id,
      orgId,
      email,
      displayName,
      role,
      createdAt: new Date().toISOString()
    }
  }

  /**
   * First-time setup: create org + admin user + session.
   */
  async setup({ orgName, adminEmail, adminName, adminPassword }) {
    const db = getDb()
    const orgId = crypto.randomUUID()
    const userId = crypto.randomUUID()
    const passwordHash = bcrypt.hashSync(adminPassword, 10)

    const run = db.transaction(() => {
      db.prepare('INSERT INTO org (id, name) VALUES (?, ?)').run(orgId, orgName)
      db.prepare(`
        INSERT INTO user (id, org_id, email, display_name, password_hash, role)
        VALUES (?, ?, ?, ?, ?, 'admin')
      `).run(userId, orgId, adminEmail, adminName, passwordHash)
    })
    run()

    const token = _createSession(db, userId)
    return {
      user: {
        id: userId,
        orgId,
        email: adminEmail,
        displayName: adminName,
        role: 'admin',
        createdAt: new Date().toISOString()
      },
      token
    }
  }

  /**
   * Check if the system has been set up (at least one org exists).
   */
  isSetup() {
    const db = getDb()
    const row = db.prepare('SELECT COUNT(*) as count FROM org').get()
    return row.count > 0
  }
}

// ---------------------------------------------------------------- Helpers

function _createSession(db, userId) {
  const token = crypto.randomBytes(32).toString('hex')
  const expiresAt = new Date(Date.now() + SESSION_DURATION_DAYS * 24 * 60 * 60 * 1000).toISOString()
  db.prepare(
    'INSERT INTO session (id, user_id, expires_at) VALUES (?, ?, ?)'
  ).run(token, userId, expiresAt)
  return token
}

function _safeUser(row) {
  return {
    id: row.id,
    orgId: row.org_id,
    email: row.email,
    displayName: row.display_name,
    role: row.role,
    createdAt: row.created_at,
    lastLoginAt: row.last_login_at
  }
}
