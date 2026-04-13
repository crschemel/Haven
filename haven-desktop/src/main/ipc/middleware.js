/**
 * IPC middleware helpers for session validation and role checking.
 *
 * Token is passed as part of the IPC args from the renderer.
 * The renderer reads it from electron-store via getSession.
 */

import { getSessionToken } from '../store.js'

/**
 * Validate session token and return the user. Throws on failure.
 * Falls back to the persisted session token if none provided in args.
 */
export async function requireSession(authProvider, token) {
  const t = token || getSessionToken()
  if (!t) throw new Error('Not authenticated')
  const user = await authProvider.validateSession(t)
  if (!user) throw new Error('Session expired')
  return user
}

/**
 * Validate session and require admin role. Throws on failure.
 */
export async function requireAdmin(authProvider, token) {
  const user = await requireSession(authProvider, token)
  if (user.role !== 'admin') throw new Error('Admin access required')
  return user
}
