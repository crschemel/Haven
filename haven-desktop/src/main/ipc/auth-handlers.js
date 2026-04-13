import { ipcMain } from 'electron'
import { getSessionToken, saveSessionToken, clearSessionToken } from '../store.js'

export function registerAuthHandlers(authProvider) {
  ipcMain.handle('auth:login', async (_, { email, password }) => {
    try {
      const result = await authProvider.login(email, password)
      saveSessionToken(result.token)
      return result
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('auth:logout', async () => {
    try {
      const token = getSessionToken()
      if (token) {
        await authProvider.logout(token)
        clearSessionToken()
      }
      return { ok: true }
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('auth:getSession', async () => {
    try {
      const token = getSessionToken()
      if (!token) return null
      const user = await authProvider.validateSession(token)
      if (!user) {
        clearSessionToken()
        return null
      }
      return user
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('auth:setup', async (_, data) => {
    try {
      const result = await authProvider.setup(data)
      saveSessionToken(result.token)
      return result
    } catch (err) {
      return { error: err.message }
    }
  })

  ipcMain.handle('auth:isSetup', () => {
    try {
      return authProvider.isSetup()
    } catch (err) {
      return { error: err.message }
    }
  })
}
